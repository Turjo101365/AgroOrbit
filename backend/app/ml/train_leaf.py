"""Train and evaluate the rice leaf classifier (Phase 8). Training only: needs torch + torchvision.

  python -m app.ml.train_leaf train   3 seeds + baselines; model and "not sure" threshold chosen
                                      on VALIDATION only; exports models/leaf_v1.onnx + leaf_v1.json
  python -m app.ml.train_leaf finish  redo the seed/threshold choice and ONNX export from saved checkpoints
                                      (threshold uses the threshold-half of the non-rice photos)
  python -m app.ml.train_leaf final   one-time evaluation on the internal test set, RiceLeafBD
                                      (3 shared classes), Tungro photos and non-rice photos

Run `python -m app.ml.leaf_data` first. Test data is never read by `train`.
"""
from __future__ import annotations

import csv
import json
import random
import statistics
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import models as tvm
from torchvision import transforms as T

from app.ml import leaf_data as ld
from app.ml import leaf_model as lm

SEEDS = (0, 1, 2)
EPOCHS = 12
BATCH = 32
LR = 3e-4
KEEP = 0.95  # keep 95 % of correct validation predictions (fixed before training)
THRESHOLD_RULE = ("lowest top probability that answers 'not sure' for 80% of the threshold-only non-rice photos, "
                  "if it keeps at least 80% of correct validation answers and is not below the keep-95% rice "
                  "threshold; otherwise the keep-95% rice threshold (see docs/leaf-model.md)")
CKPT = ld.LEAF_ROOT / "checkpoints"
NONRICE = ld.LEAF_ROOT / "nonrice"
NONRICE_N, NONRICE_SEED = 300, 7
TRAIN_REPORT = lm.MODELS / "leaf_train_v1.json"
EVAL_REPORT = lm.MODELS / "leaf_eval_v1.json"
SHARED = ["Bacterial Leaf Blight", "Brown Spot", "Healthy Rice Leaf"]
TUNGRO = "Tungro Virus (not a training class)"


def rows(split: str) -> list[dict]:
    with ld.MANIFEST.open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["split"] == split]


class Cached(Dataset):
    def __init__(self, rs, classes, tf):
        self.rs, self.idx, self.tf = rs, {c: i for i, c in enumerate(classes)}, tf

    def __len__(self):
        return len(self.rs)

    def __getitem__(self, i):
        from PIL import Image

        r = self.rs[i]
        with Image.open(ld.CACHE / f"{r['sha']}.jpg") as im:
            return self.tf(im.convert("RGB")), self.idx[r["label"]]


TRAIN_TF = T.Compose([
    T.RandomResizedCrop(lm.CROP, scale=(0.5, 1.0)),
    T.RandomHorizontalFlip(), T.RandomVerticalFlip(), T.RandomRotation(20),
    T.ColorJitter(0.2, 0.2, 0.2, 0.02),
    T.ToTensor(), T.Normalize(lm.MEAN.tolist(), lm.STD.tolist()),
])
EVAL_TF = T.Compose([T.Resize(lm.RESIZE), T.CenterCrop(lm.CROP), T.ToTensor(),
                     T.Normalize(lm.MEAN.tolist(), lm.STD.tolist())])


def build(n_classes: int, pretrained: bool = True) -> nn.Module:
    w = tvm.MobileNet_V3_Large_Weights.IMAGENET1K_V2 if pretrained else None
    net = tvm.mobilenet_v3_large(weights=w)
    net.classifier[3] = nn.Linear(net.classifier[3].in_features, n_classes)
    return net


def seed_all(s: int) -> None:
    random.seed(s)
    np.random.seed(s)
    torch.manual_seed(s)


def probs_of(net: nn.Module, arrays: np.ndarray) -> np.ndarray:
    net.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(arrays), 64):
            out.append(torch.softmax(net(torch.from_numpy(arrays[i:i + 64])), 1).numpy())
    return np.concatenate(out)


def serving_arrays(rs: list[dict]) -> np.ndarray:
    """The exact serving preprocessing, applied to the ORIGINAL photo files."""
    return np.concatenate([lm.preprocess((ld.LEAF_ROOT / r["path"]).read_bytes()) for r in rs])


def train_one(seed: int, classes: list[str], tr: list[dict], va: list[dict]) -> dict:
    done = CKPT / f"seed{seed}.json"
    if done.exists() and (CKPT / f"seed{seed}.pt").exists():  # resume: a finished seed is not retrained
        return json.loads(done.read_text())
    seed_all(seed)
    counts = np.bincount([classes.index(r["label"]) for r in tr], minlength=len(classes))
    weights = torch.tensor(len(tr) / (len(classes) * counts), dtype=torch.float32)  # balanced class weights
    g = torch.Generator().manual_seed(seed)
    dl_tr = DataLoader(Cached(tr, classes, TRAIN_TF), BATCH, shuffle=True, generator=g)
    dl_va = DataLoader(Cached(va, classes, EVAL_TF), 64)
    net = build(len(classes))
    opt = torch.optim.AdamW(net.parameters(), lr=LR, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, EPOCHS * len(dl_tr))
    loss_fn = nn.CrossEntropyLoss(weight=weights)
    best, history = (-1.0, None, -1), []
    for ep in range(EPOCHS):
        t0 = time.time()
        net.train()
        for x, y in dl_tr:
            opt.zero_grad()
            loss_fn(net(x), y).backward()
            opt.step()
            sched.step()
        net.eval()
        yt, yp = [], []
        with torch.no_grad():
            for x, y in dl_va:
                yp += net(x).argmax(1).tolist()
                yt += y.tolist()
        f1 = lm.metrics(yt, yp, len(classes))["macro_f1"]
        history.append({"epoch": ep + 1, "val_macro_f1": round(f1, 4), "seconds": round(time.time() - t0, 1)})
        print(f"seed {seed} epoch {ep + 1}: val macro F1 {f1:.4f} ({time.time() - t0:.0f}s)", flush=True)
        if f1 > best[0]:
            best = (f1, {k: v.clone() for k, v in net.state_dict().items()}, ep + 1)
    CKPT.mkdir(parents=True, exist_ok=True)
    torch.save(best[1], CKPT / f"seed{seed}.pt")
    out = {"seed": seed, "best_epoch": best[2], "history": history}
    done.write_text(json.dumps(out))
    return out


def hsv_features(rs: list[dict]) -> np.ndarray:
    from PIL import Image

    feats = []
    for r in rs:
        with Image.open(ld.CACHE / f"{r['sha']}.jpg") as im:
            im = T.CenterCrop(lm.CROP)(T.Resize(lm.RESIZE)(im.convert("RGB"))).convert("HSV")
            h, _ = np.histogramdd(np.asarray(im).reshape(-1, 3), bins=(8, 8, 8), range=((0, 256),) * 3)
            feats.append(h.ravel() / h.sum())
    return np.array(feats)


def baselines(classes, tr, va, te=None, ext=None) -> dict:
    from sklearn.linear_model import LogisticRegression

    ytr = [classes.index(r["label"]) for r in tr]
    yva = [classes.index(r["label"]) for r in va]
    major = int(np.bincount(ytr).argmax())
    out = {"majority_class": {"class": classes[major], "val": lm.metrics(yva, [major] * len(yva), len(classes))}}
    xtr, xva = hsv_features(tr), hsv_features(va)
    best = None
    for c in (0.1, 1.0, 10.0, 100.0):  # chosen on validation
        m = LogisticRegression(C=c, class_weight="balanced", max_iter=3000).fit(xtr, ytr)
        f1 = lm.metrics(yva, m.predict(xva).tolist(), len(classes))["macro_f1"]
        if best is None or f1 > best[0]:
            best = (f1, c, m)
    out["colour_histogram_logreg"] = {"C": best[1], "val": lm.metrics(yva, best[2].predict(xva).tolist(), len(classes))}
    if te is not None:
        yte = [classes.index(r["label"]) for r in te]
        out["majority_class"]["test"] = lm.metrics(yte, [major] * len(yte), len(classes))
        out["colour_histogram_logreg"]["test"] = lm.metrics(yte, best[2].predict(hsv_features(te)).tolist(), len(classes))
    if ext is not None:  # RiceLeafBD shared classes, scored on the full 8-class output like the model
        yex = [classes.index(r["label"]) for r in ext]
        idx = [classes.index(c) for c in SHARED]
        for name, pred in (("majority_class", [major] * len(yex)),
                           ("colour_histogram_logreg", best[2].predict(hsv_features(ext)).tolist())):
            m = lm.metrics(yex, pred, len(classes))
            out[name]["riceleafbd"] = {"accuracy": m["accuracy"],
                                       "macro_f1_3_shared_classes": round(lm.shared_class_f1(m["confusion"], idx), 4)}
    return out


def export_onnx(net: nn.Module, arrays: np.ndarray, path: Path = lm.MODEL_ONNX) -> float:
    import onnxruntime as ort

    net.eval()
    torch.onnx.export(net, (torch.from_numpy(arrays[:1]),), str(path), input_names=["image"],
                      output_names=["logits"], dynamic_axes={"image": {0: "n"}, "logits": {0: "n"}},
                      opset_version=17, dynamo=False)
    sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    p_onnx = lm.softmax(sess.run(None, {"image": arrays})[0])
    return float(np.abs(p_onnx - probs_of(net, arrays)).max())


def nonrice_sets() -> tuple[list[Path], list[Path]]:
    """(threshold set, final test set): Caltech-101 photos from disjoint categories."""
    files = sorted(p for p in NONRICE.rglob("*.jpg") if "101_ObjectCategories" in p.parts)
    return ld.nonrice_split(files, NONRICE_N, NONRICE_SEED)


def file_arrays(files: list[Path]) -> tuple[np.ndarray, int]:
    """Serving preprocessing of photo files; photos the API would refuse are skipped and counted."""
    xs, refused = [], 0
    for f in files:
        try:
            xs.append(lm.preprocess(f.read_bytes()))
        except ValueError:
            refused += 1
    return (np.concatenate(xs) if xs else np.zeros((0, 3, lm.CROP, lm.CROP), np.float32)), refused


def train() -> dict:
    torch.set_num_threads(16)
    tr, va = rows("train"), rows("val")
    classes = sorted({r["label"] for r in tr})
    for s in SEEDS:
        train_one(s, classes, tr, va)
    return finish()


def finish() -> dict:
    """Choose the seed and threshold on validation data only, export ONNX, write the reports."""
    torch.set_num_threads(16)
    tr, va = rows("train"), rows("val")
    classes = sorted({r["label"] for r in tr})
    runs = [json.loads((CKPT / f"seed{s}.json").read_text()) for s in SEEDS]
    xva = serving_arrays(va)
    yva = np.array([classes.index(r["label"]) for r in va])
    for run in runs:
        net = build(len(classes), pretrained=False)
        net.load_state_dict(torch.load(CKPT / f"seed{run['seed']}.pt", weights_only=True))
        p = probs_of(net, xva)
        run["val"] = lm.metrics(yva, p.argmax(1).tolist(), len(classes))
        run["_probs"] = p
    chosen = max(runs, key=lambda r: r["val"]["macro_f1"])  # model chosen on validation
    p = chosen.pop("_probs")
    for r in runs:
        r.pop("_probs", None)
    net = build(len(classes), pretrained=False)
    net.load_state_dict(torch.load(CKPT / f"seed{chosen['seed']}.pt", weights_only=True))
    non_thr, _ = nonrice_sets()
    xn, refused = file_arrays(non_thr)
    threshold, thr_info = lm.choose_threshold(p.max(1), p.argmax(1) == yva, probs_of(net, xn).max(1), keep=KEEP)
    thr_info.update({"nonrice_photos": len(non_thr), "nonrice_refused_by_size_check": refused})
    accepted = p.max(1) >= threshold
    parity = export_onnx(net, xva)
    f1s = [r["val"]["macro_f1"] for r in runs]
    report = {
        "version": "leaf_train_v1",
        "created": date.today().isoformat(),
        "architecture": "MobileNetV3-Large, ImageNet weights (torchvision IMAGENET1K_V2), fully fine-tuned",
        "settings": {"epochs": EPOCHS, "batch": BATCH, "lr": LR, "optimiser": "AdamW + cosine",
                     "loss": "cross-entropy with balanced class weights", "seeds": list(SEEDS),
                     "epoch_choice": "best validation macro F1"},
        "classes": classes,
        "runs": runs,
        "val_macro_f1_mean": round(statistics.mean(f1s), 4),
        "val_macro_f1_sd": round(statistics.stdev(f1s), 4),
        "chosen_seed": chosen["seed"],
        "threshold": round(threshold, 4),
        "threshold_rule": THRESHOLD_RULE,
        "threshold_choice": thr_info,
        "val_not_sure_rate": round(float(1 - accepted.mean()), 4),
        "val_accuracy_when_sure": round(float((p.argmax(1) == yva)[accepted].mean()), 4),
        "onnx_vs_torch_max_prob_diff": parity,
        "baselines": baselines(classes, tr, va),
        "train_minutes": round(sum(h["seconds"] for r in runs for h in r["history"]) / 60, 1),
    }
    TRAIN_REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    meta = {
        "version": "leaf_v1", "created": report["created"], "classes": classes,
        "threshold": report["threshold"], "threshold_rule": report["threshold_rule"],
        "input": {"resize_shorter_side": lm.RESIZE, "center_crop": lm.CROP, "mean": lm.MEAN.tolist(),
                  "std": lm.STD.tolist()},
        "architecture": report["architecture"],
        "training_data": "Original Images, doi:10.17632/hx6f852hw4.2, CC BY 4.0 (see models/leaf_data_v1.json)",
        "scope": "Rice leaves only. Photos of other plants or objects still get a disease name unless "
                 "the answer is 'not sure'.",
    }
    lm.MODEL_JSON.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return report


def final(again: bool = False) -> dict:
    if EVAL_REPORT.exists() and not again:
        sys.exit("leaf_eval_v1.json exists: the test sets are used once. Pass --again only to re-run unchanged.")
    meta = json.loads(lm.MODEL_JSON.read_text(encoding="utf-8"))
    classes, thr = meta["classes"], meta["threshold"]
    k = len(classes)
    te, ext = rows("test"), rows("external")
    xte = serving_arrays(te)
    yte = np.array([classes.index(r["label"]) for r in te])

    per_seed = []
    for s in SEEDS:
        net = build(k, pretrained=False)
        net.load_state_dict(torch.load(CKPT / f"seed{s}.pt", weights_only=True))
        per_seed.append({"seed": s, "test": lm.metrics(yte, probs_of(net, xte).argmax(1).tolist(), k)})
    f1s = [r["test"]["macro_f1"] for r in per_seed]

    sess, _ = lm.load()

    def run(x):
        return lm.softmax(sess.run(None, {"image": x})[0])

    def answered(pr, y):
        """Accuracy three ways: ignoring the threshold, counting 'not sure' as wrong, and on sure answers only."""
        sure, right = pr.max(1) >= thr, pr.argmax(1) == y
        return {"not_sure_rate": round(float(1 - sure.mean()), 4),
                "accuracy_ignoring_not_sure": round(float(right.mean()), 4),
                "accuracy_not_sure_counted_wrong": round(float((sure & right).mean()), 4),
                "accuracy_when_sure": round(float(right[sure].mean()), 4) if sure.any() else None}

    p = run(xte)
    internal = {**lm.metrics(yte, p.argmax(1).tolist(), k), **answered(p, yte)}

    shared = [r for r in ext if r["label"] in SHARED]
    pe = run(serving_arrays(shared))
    ye = np.array([classes.index(r["label"]) for r in shared])
    m_all = lm.metrics(ye, pe.argmax(1).tolist(), k)  # full 8-class output: another disease counts as wrong
    idx = [classes.index(c) for c in SHARED]
    cm = np.array(m_all["confusion"])
    external = {
        "photos": len(shared),
        "scoring": "8-class output; predicting any non-shared class counts as wrong",
        "macro_f1_3_shared_classes": round(lm.shared_class_f1(cm, idx), 4),
        "recall": {c: m_all["recall"][i] for c, i in zip(SHARED, idx)},
        "predicted_as": {c: {classes[j]: int(cm[i, j]) for j in range(k) if cm[i, j]} for c, i in zip(SHARED, idx)},
        **answered(pe, ye),
    }

    tung = [r for r in ext if r["label"] == TUNGRO]
    pt = run(serving_arrays(tung))
    tungro = {"photos": len(tung), "not_sure_rate": round(float((pt.max(1) < thr).mean()), 4),
              "named_as": dict(zip(*np.unique([classes[i] for i in pt.argmax(1)], return_counts=True)))}
    tungro["named_as"] = {str(a): int(b) for a, b in tungro["named_as"].items()}

    _, files = nonrice_sets()  # the test half: categories never used to choose the threshold
    xn, refused = file_arrays(files)
    pn = run(xn) if len(xn) else np.zeros((0, k))
    nonrice = {"photos": len(files), "refused_by_size_check": refused,
               "source": "Caltech-101 (CC BY 4.0), test-half categories, random sample, seed 7",
               "not_sure_rate": round(float((pn.max(1) < thr).mean()), 4) if len(pn) else None,
               "named_as": {str(a): int(b) for a, b in zip(*np.unique([classes[i] for i in pn.argmax(1)],
                                                                      return_counts=True))}}

    base = baselines(classes, rows("train"), rows("val"), te, shared)
    marks = {  # the fixed shipping rule in docs/leaf-model.md; memory is checked separately
        "internal_macro_f1": round(internal["macro_f1"], 4),
        "lowest_class_recall": min(internal["recall"]),
        "riceleafbd_macro_f1": external["macro_f1_3_shared_classes"],
        "nonrice_caught": nonrice["not_sure_rate"],
        "beats_baseline_internal": internal["macro_f1"] > max(b["test"]["macro_f1"] for b in base.values()),
        "beats_baseline_riceleafbd": external["macro_f1_3_shared_classes"] > max(
            b["riceleafbd"]["macro_f1_3_shared_classes"] for b in base.values()),
    }
    marks["ship_marks_met"] = (marks["internal_macro_f1"] >= 0.85 and marks["lowest_class_recall"] >= 0.70
                               and marks["riceleafbd_macro_f1"] >= 0.70 and (marks["nonrice_caught"] or 0) >= 0.80)
    marks["experimental_marks_met"] = (marks["beats_baseline_internal"] and marks["beats_baseline_riceleafbd"]
                                       and marks["riceleafbd_macro_f1"] >= 0.50)
    report = {
        "version": "leaf_eval_v1", "created": date.today().isoformat(), "threshold": thr,
        "internal_test_by_seed": per_seed,
        "internal_test_macro_f1_mean": round(statistics.mean(f1s), 4),
        "internal_test_macro_f1_sd": round(statistics.stdev(f1s), 4),
        "internal_test_shipped_model": internal,
        "baselines_test": {n: {"internal": b["test"], "riceleafbd": b["riceleafbd"]} for n, b in base.items()},
        "shipping_marks": marks,
        "riceleafbd_3_shared_classes": external,
        "riceleafbd_tungro_unknown_disease": tungro,
        "non_rice_photos": nonrice,
    }
    EVAL_REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "train":
        print(json.dumps({k: v for k, v in train().items() if k != "runs"}, indent=2))
    elif cmd == "finish":  # re-run seed/threshold choice and export from saved checkpoints
        print(json.dumps({k: v for k, v in finish().items() if k != "runs"}, indent=2))
    elif cmd == "final":
        print(json.dumps(final(again="--again" in sys.argv), indent=2))
    else:
        sys.exit(__doc__)
