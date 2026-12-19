"""Clean and split the rice leaf photos (Phase 8, steps 1-2).

Training photos: "Original Images" (doi:10.17632/hx6f852hw4.2, CC BY 4.0).
External test: RiceLeafBD (doi:10.17632/kx9rx8p2mz.1, CC BY 4.0), never trained on.

Rules (docs/AGROORBIT_ML_PLAN.md, Phase 8):
- exact copies with the same label: keep one;
- copies or near-copies with different labels: remove them all;
- anything that also appears (exactly or nearly) in the external set: remove from training;
- near-copies stay in one split; split before any augmentation.

Run: python -m app.ml.leaf_data  (writes data/raw/leaf/manifest.csv, a resized cache,
and models/leaf_data_v1.json with counts only).
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from app.ml import leaf_model as lm

BACKEND = Path(__file__).resolve().parents[2]
LEAF_ROOT = BACKEND / "data" / "raw" / "leaf"
CACHE = LEAF_ROOT / "cache"
MANIFEST = LEAF_ROOT / "manifest.csv"
REPORT = BACKEND / "models" / "leaf_data_v1.json"
MAX_DIST = 4  # perceptual-hash bits (of 64) within which two photos count as near-copies
CACHE_SIDE = lm.CACHE_SIDE  # shorter side of cached photos; training crops 224 from these
FRACS = (0.70, 0.15, 0.15)
SPLIT_SEED = 20261219

# RiceLeafBD folder -> training class name; Tungro has no training class.
EXTERNAL_LABELS = {
    "Bacterial Leaf Blight": "Bacterial Leaf Blight",
    "Brown Spot": "Brown Spot",
    "Healthy Leaf": "Healthy Rice Leaf",
    "Tungro Virus": "Tungro Virus (not a training class)",
}


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def near_groups(hashes: list[int], max_dist: int) -> list[int]:
    """Group ids joining every pair within max_dist bits, transitively (union-find)."""
    parent = list(range(len(hashes)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(hashes)):
        for j in range(i + 1, len(hashes)):
            if hamming(hashes[i], hashes[j]) <= max_dist:
                parent[root(j)] = root(i)
    return [root(i) for i in range(len(hashes))]


def clean(recs: list[dict], external: list[dict], max_dist: int = 0) -> tuple[list[dict], dict]:
    """Apply the cleaning rules. Kept records gain a "group" key (near-copy group)."""
    ext_sha = {e["sha"] for e in external}
    ext_hash = [e["phash"] for e in external]
    shared = {
        r["path"]
        for r in recs
        if r["sha"] in ext_sha or any(hamming(r["phash"], h) <= max_dist for h in ext_hash)
    }
    rest = [r for r in recs if r["path"] not in shared]

    groups = near_groups([r["phash"] for r in rest], max_dist)
    members: dict[int, list[dict]] = defaultdict(list)
    for g, r in zip(groups, rest):
        members[g].append(r)

    kept, conflicting, exact_dups = [], 0, 0
    for g, rs in members.items():
        if len({r["label"] for r in rs}) > 1:
            conflicting += len(rs)
            continue
        seen = set()
        for r in rs:
            if r["sha"] in seen:
                exact_dups += 1
                continue
            seen.add(r["sha"])
            kept.append({**r, "group": f"g{g}"})
    kept.sort(key=lambda r: r["path"])
    report = {
        "input_photos": len(recs),
        "shared_with_external_removed": len(shared),
        "exact_duplicates_removed": exact_dups,
        "conflicting_removed": conflicting,
        "kept": len(kept),
        "near_copy_groups_with_2_or_more": sum(1 for rs in members.values() if len(rs) > 1),
    }
    return kept, report


def split(recs: list[dict], fracs: tuple[float, float, float] = FRACS, seed: int = SPLIT_SEED) -> dict[str, str]:
    """Group-level split, stratified by label: path -> train / val / test."""
    by_label: dict[str, list[str]] = defaultdict(list)
    for g in sorted({(r["label"], r["group"]) for r in recs}):
        by_label[g[0]].append(g[1])
    part_of_group = {}
    rng = random.Random(seed)
    for label in sorted(by_label):
        gs = by_label[label]
        rng.shuffle(gs)
        n = len(gs)
        n_val = max(1, round(n * fracs[1]))
        n_test = max(1, round(n * fracs[2]))
        for i, g in enumerate(gs):
            part_of_group[g] = "val" if i < n_val else "test" if i < n_val + n_test else "train"
    return {r["path"]: part_of_group[r["group"]] for r in recs}


def write_cache(im, path: Path) -> None:
    """Cache one freshly opened photo exactly as scan() does (used by the training/serving parity test)."""
    lm.shrink(lm.upright(im)).save(path, quality=lm.CACHE_QUALITY)


def nonrice_split(files: list[Path], n: int, seed: int) -> tuple[list[Path], list[Path]]:
    """Two non-rice photo sets from DIFFERENT categories: one to choose the threshold, one for the final test."""
    cats = sorted({p.parent.name for p in files})
    random.Random(seed).shuffle(cats)
    half = set(cats[: len(cats) // 2])
    pick = [sorted(p for p in files if (p.parent.name in half) == first) for first in (True, False)]
    return tuple(random.Random(seed).sample(ps, min(n, len(ps))) for ps in pick)


def scan(root: Path, source: str, labels: dict[str, str] | None = None) -> list[dict]:
    """Hash every photo under root/<class>/; also writes the resized cache."""
    import imagehash
    from PIL import Image

    CACHE.mkdir(parents=True, exist_ok=True)
    out = []
    for p in sorted(root.rglob("*")):
        if p.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue
        folder = p.parent.name
        label = labels.get(folder, folder) if labels else folder
        data = p.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        with Image.open(p) as im:
            im = lm.upright(im)
            ph = int(str(imagehash.phash(im)), 16)
            cached = CACHE / f"{sha}.jpg"
            if not cached.exists():
                lm.shrink(im).save(cached, quality=lm.CACHE_QUALITY)
        out.append({"path": str(p.relative_to(LEAF_ROOT)).replace("\\", "/"), "label": label,
                    "sha": sha, "phash": ph, "source": source})
    return out


def main() -> dict:
    train_recs = scan(LEAF_ROOT / "original", "original")
    ext_recs = scan(LEAF_ROOT / "riceleafbd", "riceleafbd", EXTERNAL_LABELS)
    kept, report = clean(train_recs, ext_recs, max_dist=MAX_DIST)
    parts = split(kept)

    # External set: its own exact copies are dropped (keep one); conflicting copies dropped.
    ext_kept, ext_report = clean(ext_recs, [], max_dist=0)

    with MANIFEST.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["path", "label", "sha", "group", "split", "source"])
        for r in kept:
            w.writerow([r["path"], r["label"], r["sha"], r["group"], parts[r["path"]], "original"])
        for r in ext_kept:
            w.writerow([r["path"], r["label"], r["sha"], r["group"], "external", "riceleafbd"])

    counts = {s: dict(sorted(Counter(r["label"] for r in kept if parts[r["path"]] == s).items()))
              for s in ("train", "val", "test")}
    summary = {
        "version": "leaf_data_v1",
        "created": date.today().isoformat(),
        "sources": {
            "training": "Original Images, doi:10.17632/hx6f852hw4.2, CC BY 4.0",
            "external_test": "RiceLeafBD, doi:10.17632/kx9rx8p2mz.1, CC BY 4.0",
        },
        "rules": {"near_copy_max_phash_bits": MAX_DIST, "split_fracs": FRACS, "split_seed": SPLIT_SEED,
                  "split_unit": "near-copy group, stratified by class"},
        "raw_class_counts": dict(sorted(Counter(r["label"] for r in train_recs).items())),
        "cleaning": report,
        "clean_class_counts": dict(sorted(Counter(r["label"] for r in kept).items())),
        "split_counts": counts,
        "split_sizes": {s: sum(c.values()) for s, c in counts.items()},
        "external_raw_counts": dict(sorted(Counter(r["label"] for r in ext_recs).items())),
        "external_cleaning": ext_report,
        "external_clean_counts": dict(sorted(Counter(r["label"] for r in ext_kept).items())),
    }
    REPORT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
