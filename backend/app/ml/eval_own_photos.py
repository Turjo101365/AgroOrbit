"""Score the served leaf model on our own photos, labelled by an agriculture officer. Test only.

    cd backend
    .venv\\Scripts\\python -m app.ml.eval_own_photos --photos data/raw/own_photos --labels data/raw/own_photos/labels.csv

labels.csv has the columns filename,label. Labels must be the model's class names exactly
(see models/leaf_v2.json), e.g. "Brown Spot" or "Not a Rice Leaf".

Rules (docs/leaf-model.md section 9):
- These photos are never used to fit the model or pick its threshold; this script only scores.
- Keep them under data/raw/ (git-ignored). Never commit photos that show people or carry GPS location.
  The report lists every photo with GPS data so it can be stripped before sharing.
"""
import argparse
import csv
import json
from pathlib import Path

from PIL import Image

from app.ml import leaf_data, leaf_model

PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
GPS_IFD = 0x8825


def read_labels(path: Path, classes: list[str]) -> dict[str, str]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        labels = {row["filename"].strip(): row["label"].strip() for row in csv.DictReader(f)}
    unknown = sorted(set(labels.values()) - set(classes))
    if unknown:
        raise ValueError(f"Labels not among the model's classes: {unknown}")
    return labels


def has_gps(path: Path) -> bool:
    try:
        with Image.open(path) as img:
            return bool(img.getexif().get_ifd(GPS_IFD))
    except OSError:
        return False


def evaluate(folder: Path, labels: dict[str, str], predict=leaf_model.predict) -> dict:
    folder = Path(folder).resolve()
    if folder.is_relative_to(leaf_data.LEAF_ROOT.resolve()):
        raise ValueError(f"{folder} is inside the training data folder; keep our own photos elsewhere")
    per = {c: {"n": 0, "correct": 0, "not_sure": 0, "predicted": 0} for c in sorted(set(labels.values()))}
    missing, wrong = [], []
    for name, truth in sorted(labels.items()):
        path = folder / name
        if not path.is_file():
            missing.append(name)
            continue
        out = predict(path.read_bytes())
        per[truth]["n"] += 1
        per[truth]["correct"] += out["label"] == truth
        per[truth]["not_sure"] += out["not_sure"]
        if out["label"] in per:
            per[out["label"]]["predicted"] += 1
        if out["label"] != truth:
            wrong.append({"file": name, "label": truth, "answer": out["label"]})
    for s in per.values():
        s["recall"] = s["correct"] / s["n"] if s["n"] else None
        s["precision"] = s["correct"] / s["predicted"] if s["predicted"] else None
        p, r = s["precision"] or 0.0, s["recall"] or 0.0
        s["f1"] = 2 * p * r / (p + r) if p + r else 0.0
        s["not_sure_rate"] = s["not_sure"] / s["n"] if s["n"] else None
    n = sum(s["n"] for s in per.values())
    scored = [s for s in per.values() if s["n"]]
    photos = sorted(p.name for p in folder.iterdir() if p.suffix.lower() in PHOTO_TYPES) if folder.is_dir() else []
    return {
        "n": n,
        "accuracy": sum(s["correct"] for s in scored) / n if n else None,
        "macro_f1": sum(s["f1"] for s in scored) / len(scored) if scored else None,
        "not_sure_rate": sum(s["not_sure"] for s in scored) / n if n else None,
        "per_class": per,
        "missing": missing,
        "unlabelled": sorted(set(photos) - set(labels)),
        "gps": [p for p in photos if has_gps(folder / p)],
        "wrong": wrong,
    }


def _pct(v):
    return "-" if v is None else f"{v:.0%}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--photos", type=Path, required=True)
    ap.add_argument("--labels", type=Path, required=True)
    ap.add_argument("--out", type=Path, help="optional JSON report path")
    a = ap.parse_args()
    _, meta = leaf_model.load()
    r = evaluate(a.photos, read_labels(a.labels, meta["classes"]))
    print(f"Model {meta['version']}: {r['n']} photos, accuracy {_pct(r['accuracy'])}, "
          f"macro F1 {r['macro_f1'] or 0:.3f}, not sure {_pct(r['not_sure_rate'])}")
    print(f"{'class':28} {'n':>4} {'recall':>7} {'precision':>9} {'not sure':>9}")
    for c, s in r["per_class"].items():
        print(f"{c:28} {s['n']:>4} {_pct(s['recall']):>7} {_pct(s['precision']):>9} {_pct(s['not_sure_rate']):>9}")
    for key, msg in (("missing", "Listed in the CSV but not found"), ("unlabelled", "Not in the CSV, not scored"),
                     ("gps", "Carry GPS location: strip it before sharing; never commit")):
        if r[key]:
            print(f"{msg}: {', '.join(r[key])}")
    if a.out:
        a.out.write_text(json.dumps({"model": meta["version"], **r}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
