"""Leaf model v2 (docs/leaf-model.md section 8). Training only: needs torch + torchvision.

  python -m app.ml.train_leaf_v2 train    3 seeds, resumable after every epoch; then `finish`
  python -m app.ml.train_leaf_v2 finish   choose seed and threshold on VALIDATION only; export models/leaf_v2.onnx
  python -m app.ml.train_leaf_v2 final    one-time test: internal, held-out field photos, non-rice; v1 on the
                                          same photos; predictions by photo source; the fixed decision rule

Run `python -m app.ml.leaf_data_v2` first. Same model, settings and seeds as v1; v1 files are never touched.
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
import time
from collections import Counter
from datetime import date

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader

from app.ml import leaf_data_v2 as d2
from app.ml import leaf_model as lm
from app.ml import train_leaf as t1
from app.ml.train_leaf import BATCH, EPOCHS, KEEP, LR, SEEDS, build, probs_of, serving_arrays

CKPT = t1.ld.LEAF_ROOT / "checkpoints_v2"
MODEL_ONNX = lm.MODELS / "leaf_v2.onnx"
MODEL_JSON = lm.MODELS / "leaf_v2.json"
TRAIN_REPORT = lm.MODELS / "leaf_train_v2.json"
EVAL_REPORT = lm.MODELS / "leaf_eval_v2.json"
CLASSES = d2.CLASSES
NOT_RICE = CLASSES.index(d2.NOT_RICE)
SHARED = t1.SHARED
NO_FIELD_PHOTOS = ["Sheath Blight", "Leaf Blast", "Leaf scald", "Rice Hispa", "Narrow Brown Leaf Spot"]
V1 = {"internal_macro_f1": 0.851}  # docs/leaf-model.md section 6; field and blight are re-measured below


def decide(m: dict, v1: dict) -> str:
    """The decision table fixed in docs/leaf-model.md section 8, before training."""
    if m["memory_mb"] > 400:
        return "keep"
    if (m["internal_macro_f1"] >= 0.85 and m["field_macro_f1"] >= 0.70 and m["blight_recall"] >= 0.70
            and m["caught_objects"] >= 0.80 and m["caught_leaves"] >= 0.80):
        return "ship"
    if (m["field_macro_f1"] > v1["field_macro_f1"] and m["blight_recall"] > v1["blight_recall"]
            and m["internal_macro_f1"] >= round(v1["internal_macro_f1"] - 0.05, 4)):
        return "replace"
    return "keep"


def caught(p: np.ndarray, thr: float, not_rice: int) -> np.ndarray:
    """'Not sure' (top probability below the threshold) or answered 'not a rice leaf'."""
    return (p.max(1) < thr) | (p.argmax(1) == not_rice)


def nonrice_max(p: np.ndarray, not_rice: int) -> np.ndarray:
    """Threshold input for non-rice photos: already caught when the answer is 'not a rice leaf'."""
    return np.where(p.argmax(1) == not_rice, 0.0, p.max(1))


def rows(split: str) -> list[dict]:
    with d2.MANIFEST.open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["split"] == split]


def run_epoch(net, dl, opt, sched, loss_fn) -> None:
    net.train()
    for x, y in dl:
        opt.zero_grad()
        loss_fn(net(x), y).backward()
        opt.step()
        sched.step()


def train_one(seed: int, n_classes: int, tr_ds, va_ds) -> dict:
    """One seed; state saved after every epoch, so an interrupted run continues where it stopped."""
    done, state_file = CKPT / f"seed{seed}.json", CKPT / f"seed{seed}_state.pt"
    if done.exists() and (CKPT / f"seed{seed}.pt").exists():
        return json.loads(done.read_text())
    CKPT.mkdir(parents=True, exist_ok=True)
    t1.seed_all(seed)
    labels = np.array([int(tr_ds[i][1]) for i in range(len(tr_ds))]) if not hasattr(tr_ds, "labels") else tr_ds.labels
    counts = np.bincount(labels, minlength=n_classes)
    weights = torch.tensor(len(labels) / (n_classes * np.maximum(counts, 1)), dtype=torch.float32)
    g = torch.Generator().manual_seed(seed)
    dl_tr = DataLoader(tr_ds, BATCH, shuffle=True, generator=g)
    dl_va = DataLoader(va_ds, 64)
    net = build(n_classes)
    opt = torch.optim.AdamW(net.parameters(), lr=LR, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, EPOCHS * len(dl_tr))
    loss_fn = nn.CrossEntropyLoss(weight=weights)
    best_f1, best_state, best_ep, history = -1.0, None, -1, []
    if state_file.exists():  # resume
        s = torch.load(state_file, weights_only=False)
        net.load_state_dict(s["net"])
        opt.load_state_dict(s["opt"])
        sched.load_state_dict(s["sched"])
        g.set_state(s["gen"])
        torch.set_rng_state(s["rng"])
        best_f1, best_state, best_ep, history = s["best_f1"], s["best_state"], s["best_ep"], s["history"]
    for ep in range(len(history), EPOCHS):
        t0 = time.time()
        run_epoch(net, dl_tr, opt, sched, loss_fn)
        net.eval()
        yt, yp = [], []
        with torch.no_grad():
            for x, y in dl_va:
                yp += net(x).argmax(1).tolist()
                yt += y.tolist()
        f1 = lm.metrics(yt, yp, n_classes)["macro_f1"]
        history.append({"epoch": ep + 1, "val_macro_f1": round(f1, 4), "seconds": round(time.time() - t0, 1)})
        print(f"seed {seed} epoch {ep + 1}: val macro F1 {f1:.4f} ({time.time() - t0:.0f}s)", flush=True)
        if f1 > best_f1:
            best_f1, best_state, best_ep = f1, {k: v.clone() for k, v in net.state_dict().items()}, ep + 1
        torch.save({"net": net.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(),
                    "gen": g.get_state(), "rng": torch.get_rng_state(), "best_f1": best_f1,
                    "best_state": best_state, "best_ep": best_ep, "history": history}, state_file)
    torch.save(best_state, CKPT / f"seed{seed}.pt")
    out = {"seed": seed, "best_epoch": best_ep, "history": history}
    done.write_text(json.dumps(out))
    state_file.unlink()
    return out


class Cached(t1.Cached):
    def __init__(self, rs, tf):
        super().__init__(rs, CLASSES, tf)
        self.labels = np.array([self.idx[r["label"]] for r in rs])


def train() -> dict:
    torch.set_num_threads(16)
    tr, va = rows("train"), rows("val")
    for s in SEEDS:
        train_one(s, len(CLASSES), Cached(tr, t1.TRAIN_TF), Cached(va, t1.EVAL_TF))
    return finish()


def load_net(seed: int) -> nn.Module:
    net = build(len(CLASSES), pretrained=False)
    net.load_state_dict(torch.load(CKPT / f"seed{seed}.pt", weights_only=True))
    return net


def finish() -> dict:
    """Seed and threshold chosen on validation only (non-rice: threshold-group categories); ONNX export."""
    torch.set_num_threads(16)
    va = rows("val")
    rice = [r for r in va if r["label"] != d2.NOT_RICE]
    non = [r for r in va if r["label"] == d2.NOT_RICE]
    xva, xnon = serving_arrays(rice), serving_arrays(non)
    yva = np.array([CLASSES.index(r["label"]) for r in va])
    yrice = np.array([CLASSES.index(r["label"]) for r in rice])
    runs = [json.loads((CKPT / f"seed{s}.json").read_text()) for s in SEEDS]
    for run in runs:
        net = load_net(run["seed"])
        p_all = np.concatenate([probs_of(net, xva), probs_of(net, xnon)])
        y_all = np.concatenate([yrice, np.full(len(non), NOT_RICE)])
        run["val"] = lm.metrics(y_all, p_all.argmax(1).tolist(), len(CLASSES))
    chosen = max(runs, key=lambda r: r["val"]["macro_f1"])
    net = load_net(chosen["seed"])
    p, pn = probs_of(net, xva), probs_of(net, xnon)
    threshold, info = lm.choose_threshold(p.max(1), p.argmax(1) == yrice, nonrice_max(pn, NOT_RICE), keep=KEEP)
    info.update({"nonrice_photos": len(non), "val_caught_nonrice": round(float(caught(pn, threshold, NOT_RICE).mean()), 4)})
    parity = t1.export_onnx(net, xva, MODEL_ONNX)
    f1s = [r["val"]["macro_f1"] for r in runs]
    report = {
        "version": "leaf_train_v2", "created": date.today().isoformat(),
        "architecture": "MobileNetV3-Large, ImageNet weights (torchvision IMAGENET1K_V2), fully fine-tuned",
        "settings": {"epochs": EPOCHS, "batch": BATCH, "lr": LR, "optimiser": "AdamW + cosine",
                     "loss": "cross-entropy with balanced class weights", "seeds": list(SEEDS),
                     "epoch_choice": "best validation macro F1 (10 classes)", "resumable": "after every epoch"},
        "classes": CLASSES, "train_photos": len(rows("train")), "val_photos": len(yva),
        "runs": runs, "val_macro_f1_mean": round(statistics.mean(f1s), 4),
        "val_macro_f1_sd": round(statistics.stdev(f1s), 4), "chosen_seed": chosen["seed"],
        "threshold": round(threshold, 4), "threshold_rule": t1.THRESHOLD_RULE + "; v2: an answer 'not a rice "
        "leaf' counts as caught", "threshold_choice": info, "onnx_vs_torch_max_prob_diff": parity,
        "train_minutes": round(sum(h["seconds"] for r in runs for h in r["history"]) / 60, 1),
    }
    TRAIN_REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    meta = json.loads(lm.MODEL_JSON.read_text(encoding="utf-8"))
    meta.update({"version": "leaf_v2", "created": report["created"], "classes": CLASSES,
                 "threshold": report["threshold"], "threshold_rule": report["threshold_rule"],
                 "training_data": "Original Images + 60 % of RiceLeafBD + Caltech-101 and PlantDoc (non-rice); "
                                  "see models/leaf_data_v2.json",
                 "scope": "Rice leaves. Other plants and objects are answered 'not a rice leaf' or 'not sure' "
                          "when the model notices; it does not always.",
                 "status": "undecided", "status_reason": "final test not run yet"})
    MODEL_JSON.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return report


def final(memory_mb: float, again: bool = False) -> dict:
    """The one-time final test. memory_mb: peak API memory measured with v2 loaded (docs section 6 method)."""
    import onnxruntime as ort

    if EVAL_REPORT.exists() and not again:
        sys.exit("leaf_eval_v2.json exists: the test sets are used once. Pass --again only to re-run unchanged.")
    meta = json.loads(MODEL_JSON.read_text(encoding="utf-8"))
    thr, k = meta["threshold"], len(CLASSES)
    te = rows("test")
    x = serving_arrays(te)
    y = np.array([CLASSES.index(r["label"]) for r in te])
    src = np.array([r["source"] for r in te])

    per_seed = []
    v1_idx = [CLASSES.index(c) for c in d2.V1_CLASSES]
    internal_rows = src == "original"
    for s in SEEDS:
        m = lm.metrics(y[internal_rows], probs_of(load_net(s), x[internal_rows]).argmax(1).tolist(), k)
        per_seed.append({"seed": s, "internal_macro_f1": round(lm.shared_class_f1(m["confusion"], v1_idx), 4)})

    sess = ort.InferenceSession(str(MODEL_ONNX), providers=["CPUExecutionProvider"])
    p = lm.softmax(sess.run(None, {"image": x})[0])
    v1_sess, v1_meta = lm.load()
    v1_classes, v1_thr = v1_meta["classes"], v1_meta["threshold"]

    def score(pr, labels, cls, rows_mask):
        """Macro F1 over the shared classes and blight recall on held-out field photos; full output counted."""
        yy = np.array([cls.index(lb) for lb in labels[rows_mask]])
        m = lm.metrics(yy, pr[rows_mask].argmax(1).tolist(), len(cls))
        idx = [cls.index(c) for c in SHARED]
        return {"macro_f1": round(lm.shared_class_f1(m["confusion"], idx), 4),
                "recall": {c: m["recall"][i] for c, i in zip(SHARED, idx)},
                "not_sure_rate": round(float((pr[rows_mask].max(1) < (thr if len(cls) == k else v1_thr)).mean()), 4)}

    labels = np.array([r["label"] for r in te])
    field_shared = (src == "riceleafbd") & np.isin(labels, SHARED)
    v2_field = score(p, labels, CLASSES, field_shared)
    xf = x[field_shared]
    p1 = lm.softmax(v1_sess.run(None, {"image": xf})[0])
    p1_full = np.zeros((len(te), len(v1_classes)))
    p1_full[field_shared] = p1
    v1_field = score(p1_full, labels, v1_classes, field_shared)

    m_int = lm.metrics(y[internal_rows], p[internal_rows].argmax(1).tolist(), k)
    internal_f1 = round(lm.shared_class_f1(m_int["confusion"], v1_idx), 4)
    tung = (src == "riceleafbd") & (labels == d2.TUNGRO)
    tungro_recall = round(float((p[tung].argmax(1) == CLASSES.index(d2.TUNGRO)).mean()), 4)

    out_nonrice = {}
    for source, name in (("caltech101", "objects"), ("plantdoc", "leaves")):
        mask = src == source
        pv1 = lm.softmax(v1_sess.run(None, {"image": x[mask]})[0])
        out_nonrice[name] = {"photos": int(mask.sum()),
                             "v2_caught": round(float(caught(p[mask], thr, NOT_RICE).mean()), 4),
                             "v1_caught": round(float((pv1.max(1) < v1_thr).mean()), 4),
                             "v2_answers": dict(Counter(CLASSES[i] for i in p[mask].argmax(1)).most_common())}

    by_source = {}  # shortcut check: what each photo source is called
    for source in ("original", "riceleafbd"):
        mask = src == source
        by_source[source] = {"photos": int(mask.sum()),
                             "answers": dict(Counter(CLASSES[i] for i in p[mask].argmax(1)).most_common())}
    field_any = src == "riceleafbd"
    by_source["riceleafbd"]["called_a_class_with_no_field_photos"] = round(float(
        np.isin(p[field_any].argmax(1), [CLASSES.index(c) for c in NO_FIELD_PHOTOS]).mean()), 4)
    by_source["original"]["called_tungro_a_field_only_class"] = round(float(
        (p[internal_rows].argmax(1) == CLASSES.index(d2.TUNGRO)).mean()), 4)

    marks = {"internal_macro_f1": internal_f1, "field_macro_f1": v2_field["macro_f1"],
             "blight_recall": v2_field["recall"]["Bacterial Leaf Blight"],
             "caught_objects": out_nonrice["objects"]["v2_caught"], "caught_leaves": out_nonrice["leaves"]["v2_caught"],
             "memory_mb": memory_mb}
    v1_marks = {**V1, "field_macro_f1": v1_field["macro_f1"], "blight_recall": v1_field["recall"]["Bacterial Leaf Blight"]}
    decision = decide(marks, v1_marks)
    report = {
        "version": "leaf_eval_v2", "created": date.today().isoformat(), "threshold": thr,
        "marks": marks, "v1_on_same_photos": v1_marks, "decision": decision,
        "internal_by_seed": per_seed,
        "internal_macro_f1_seed_mean": round(statistics.mean(r["internal_macro_f1"] for r in per_seed), 4),
        "internal_macro_f1_seed_sd": round(statistics.stdev(r["internal_macro_f1"] for r in per_seed), 4),
        "held_out_field": {"photos": int(field_shared.sum()), "v2": v2_field, "v1": v1_field,
                           "tungro_photos": int(tung.sum()), "v2_tungro_recall": tungro_recall},
        "non_rice": out_nonrice, "by_source": by_source,
        "field_performance_unknown_for": NO_FIELD_PHOTOS,
    }
    EVAL_REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "train":
        print(json.dumps({k: v for k, v in train().items() if k != "runs"}, indent=2))
    elif cmd == "finish":
        print(json.dumps({k: v for k, v in finish().items() if k != "runs"}, indent=2))
    elif cmd == "final" and len(sys.argv) > 2:
        print(json.dumps(final(float(sys.argv[2]), again="--again" in sys.argv), indent=2))
    else:
        sys.exit(__doc__)
