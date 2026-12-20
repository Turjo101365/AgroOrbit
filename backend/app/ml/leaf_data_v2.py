"""Leaf v2 data (docs/leaf-model.md section 8). Training only.

  python -m app.ml.leaf_data_v2    writes data/raw/leaf/manifest_v2.csv and models/leaf_data_v2.json

Original Images keep exactly their v1 split (so the 241 internal test photos are the same). RiceLeafBD is
cleaned and split by near-copy group, stratified, ~60/15/25. Non-rice photos come from Caltech-101 objects and
other plants' leaves (PlantDoc), with categories (species) in three disjoint groups (train / threshold choice / final test).
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import Counter
from datetime import date
from pathlib import Path

from app.ml import leaf_data as ld
from app.ml import leaf_model as lm

MANIFEST = ld.LEAF_ROOT / "manifest_v2.csv"
REPORT = ld.BACKEND / "models" / "leaf_data_v2.json"
FIELD_FRACS = (0.60, 0.15, 0.25)
SPLIT_SEED = 20261221
CATEGORY_FRACS = (0.50, 0.25, 0.25)  # train / threshold (val) / final test, by category
TUNGRO = "Tungro Virus"
NOT_RICE = "Not a Rice Leaf"
V1_CLASSES = ["Bacterial Leaf Blight", "Brown Spot", "Healthy Rice Leaf", "Leaf Blast", "Leaf scald",
              "Narrow Brown Leaf Spot", "Rice Hispa", "Sheath Blight"]
CLASSES = sorted(V1_CLASSES + [TUNGRO, NOT_RICE])
FIELD_LABELS = {**ld.EXTERNAL_LABELS, "Tungro Virus": TUNGRO}
NONRICE_N = {("objects", "train"): 300, ("objects", "val"): 150, ("objects", "test"): 150,
             ("leaves", "train"): 300, ("leaves", "val"): 150, ("leaves", "test"): 150}
CALTECH = ld.LEAF_ROOT / "nonrice"
LEAVES = ld.LEAF_ROOT / "plantdoc_images"
SOURCES = {
    "original": "Original Images, doi:10.17632/hx6f852hw4.2, CC BY 4.0",
    "riceleafbd": "RiceLeafBD, doi:10.17632/kx9rx8p2mz.1, CC BY 4.0",
    "caltech101": "Caltech-101, data.caltech.edu/records/mzrjq-6wc02, CC BY 4.0",
    "plantdoc": "PlantDoc, github.com/pratikkayal/PlantDoc-Dataset commit 5467f60, CC BY 4.0 (photos collected "
                "from the web by its authors)",
}


def field_split(recs: list[dict]) -> tuple[list[dict], dict[str, str]]:
    """Clean RiceLeafBD (exact copies kept once, conflicting near-copies dropped) and split by near-copy group."""
    kept, _ = ld.clean(recs, [], max_dist=ld.MAX_DIST)
    return kept, ld.split(kept, FIELD_FRACS, SPLIT_SEED)


def category_of(path: Path) -> str:
    parts = path.parts
    if "101_ObjectCategories" in parts:
        cat = parts[parts.index("101_ObjectCategories") + 1]
        return "caltech/" + ("Faces" if cat == "Faces_easy" else cat)  # Faces_easy = the same photos, cropped
    folder = parts[parts.index("plantdoc_images") + 2]  # plantdoc_images/<train|test>/<folder>/
    return "leaves/" + folder.split()[0].lower()  # species: "Corn leaf blight" -> corn


def category_groups(cats: list[str]) -> dict[str, str]:
    """Each category goes to exactly one of train / val / test, separately for objects and leaves."""
    out = {}
    for kind in sorted({c.split("/")[0] for c in cats}):
        cs = sorted(c for c in set(cats) if c.startswith(kind + "/"))
        random.Random(SPLIT_SEED).shuffle(cs)
        n_val, n_test = (max(1, round(len(cs) * f)) for f in CATEGORY_FRACS[1:])
        for i, c in enumerate(cs):
            out[c] = "val" if i < n_val else "test" if i < n_val + n_test else "train"
    return out


def nonrice_pick(files: list[Path], n: dict) -> list[tuple[Path, str, str, str]]:
    """(path, kind, category, split): a fixed random sample per kind and split, from disjoint categories."""
    cat = {f: category_of(f) for f in files}
    groups = category_groups(list(cat.values()))
    out = []
    for (kind, part), k in sorted(n.items()):
        prefix = "caltech/" if kind == "objects" else "leaves/"
        pool = sorted(f for f in files if cat[f].startswith(prefix) and groups[cat[f]] == part)
        out += [(f, kind, cat[f], part) for f in random.Random(SPLIT_SEED).sample(pool, min(k, len(pool)))]
    return out


def check_no_leaks(rows: list[dict]) -> None:
    """Fail if a file, a near-copy group or a non-rice category appears in more than one split."""
    for key in ("sha", "group", "category"):
        seen: dict[str, str] = {}
        for r in rows:
            v = r.get(key)
            if v and seen.setdefault(v, r["split"]) != r["split"]:
                raise ValueError(f"{key} {v} is in both {seen[v]} and {r['split']}")


def cache_file(p: Path) -> str:
    """Cache one non-rice photo like leaf_data.scan does; returns its sha256."""
    from PIL import Image

    data = p.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    cached = ld.CACHE / f"{sha}.jpg"
    if not cached.exists():
        with Image.open(p) as im:
            lm.shrink(lm.upright(im)).convert("RGB").save(cached, quality=lm.CACHE_QUALITY)
    return sha


def main() -> dict:
    with ld.MANIFEST.open(encoding="utf-8") as f:
        original = [r for r in csv.DictReader(f) if r["source"] == "original"]
    field_raw = ld.scan(ld.LEAF_ROOT / "riceleafbd", "riceleafbd", FIELD_LABELS)
    field, parts = field_split(field_raw)
    files = sorted(p for p in CALTECH.rglob("*.jpg") if "101_ObjectCategories" in p.parts)
    files += sorted(p for p in LEAVES.rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    nonrice = nonrice_pick(files, NONRICE_N)

    rows = [{**{k: r[k] for k in ("path", "label", "sha", "split", "source")}, "group": "o" + r["group"],
             "category": ""} for r in original]
    rows += [{"path": r["path"], "label": r["label"], "sha": r["sha"], "group": "f" + r["group"],
              "split": parts[r["path"]], "source": "riceleafbd", "category": ""} for r in field]
    for p, kind, cat, part in nonrice:
        rows.append({"path": str(p.relative_to(ld.LEAF_ROOT)).replace("\\", "/"), "label": NOT_RICE,
                     "sha": cache_file(p), "group": cat, "split": part,
                     "source": "caltech101" if kind == "objects" else "plantdoc", "category": cat})
    check_no_leaks(rows)
    assert {r["label"] for r in rows} == set(CLASSES)

    cols = ["path", "label", "sha", "group", "split", "source", "category"]
    with MANIFEST.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols)
        w.writeheader()
        w.writerows(rows)
    groups = category_groups([category_of(f) for f in files])
    summary = {
        "version": "leaf_data_v2", "created": date.today().isoformat(), "sources": SOURCES,
        "rules": {"field_split_fracs": FIELD_FRACS, "split_seed": SPLIT_SEED, "near_copy_max_phash_bits": ld.MAX_DIST,
                  "split_unit": "near-copy group, stratified by class (field); category (non-rice)",
                  "nonrice_category_fracs": CATEGORY_FRACS,
                  "nonrice_sample": {f"{k}/{p}": n for (k, p), n in NONRICE_N.items()},
                  "original_images": "v1 split unchanged (models/leaf_data_v1.json)"},
        "field_raw_counts": dict(sorted(Counter(r["label"] for r in field_raw).items())),
        "field_removed_by_cleaning": len(field_raw) - len(field),
        "counts": {s: dict(sorted(Counter(f"{r['source']}: {r['label']}" for r in rows if r["split"] == s).items()))
                   for s in ("train", "val", "test")},
        "nonrice_categories": {s: sorted(c for c, g in groups.items() if g == s) for s in ("train", "val", "test")},
    }
    REPORT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps({k: v for k, v in main().items() if k != "nonrice_categories"}, indent=2))
