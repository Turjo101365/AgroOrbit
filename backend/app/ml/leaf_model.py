"""Rice leaf photo classifier: preprocessing, decision rule and metrics (Phase 8).

NumPy + Pillow only, so the API can serve it with onnxruntime and no torch.
Training (app.ml.train_leaf) and serving use the same preprocess() and decide().
"""
from __future__ import annotations

import io
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

MODELS = Path(__file__).resolve().parents[2] / "models"
MODEL_JSON = MODELS / "leaf_v2.json"  # v1 files stay in models/ for rollback
MODEL_ONNX = MODELS / "leaf_v2.onnx"
RESIZE, CROP = 256, 224
MEAN = np.array([0.485, 0.456, 0.406], np.float32)  # ImageNet, as the pretrained weights expect
STD = np.array([0.229, 0.224, 0.225], np.float32)
CACHE_SIDE, CACHE_QUALITY = 288, 92  # how leaf_data wrote the photos training read
# Refuse extreme pixel dimensions even in a small file: decompression bombs and strips no leaf photo has.
# JPEGs decode already shrunk (draft), so they may be larger; PNG/WebP decode in full on a 512 MB server.
MAX_PIXELS = {"JPEG": 40_000_000, "MPO": 40_000_000, "PNG": 16_000_000, "WEBP": 16_000_000}
MAX_SIDE, MIN_SIDE, MAX_ASPECT = 12_000, 64, 6.0


def check_size(width: int, height: int, fmt: str = "JPEG") -> None:
    if fmt not in MAX_PIXELS:  # trust the bytes, not the client's content type (MPO: some phone JPEGs)
        raise ValueError("not a JPEG, PNG or WebP image")
    if width * height > MAX_PIXELS[fmt] or max(width, height) > MAX_SIDE:
        raise ValueError("image has too many pixels")
    if min(width, height) < MIN_SIDE:
        raise ValueError("image is too small")
    if max(width, height) / min(width, height) > MAX_ASPECT:
        raise ValueError("image is too long and thin")


def upright(im):
    """Freshly opened image -> RGB, turned as the phone's EXIF says (JPEG draft decode, as leaf_data did)."""
    from PIL import ImageOps

    im.draft("RGB", (CACHE_SIDE * 2, CACHE_SIDE * 2))
    return ImageOps.exif_transpose(im).convert("RGB")


def shrink(im):
    """Bicubic to shorter side 288: the training cache size. leaf_data and preprocess both call this."""
    from PIL import Image

    scale = CACHE_SIDE / min(im.size)
    return im.resize((round(im.width * scale), round(im.height * scale)), Image.BICUBIC)


def preprocess(data: bytes) -> np.ndarray:
    """Image bytes -> (1, 3, 224, 224) float32, the same steps as training. Raises ValueError for bad input.

    Training read photos cached by leaf_data (shrink(upright(im)), saved as JPEG q92), then torchvision's
    Resize(256) + CenterCrop(224) + ToTensor + Normalize. This repeats each step without torch.
    """
    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as im:
            check_size(*im.size, im.format)  # header only, before decoding
            small = shrink(upright(im))
    except ValueError:
        raise
    except Exception as e:  # Pillow raises many types for bad input
        raise ValueError("not a readable image") from e
    buf = io.BytesIO()
    small.save(buf, "JPEG", quality=CACHE_QUALITY)  # training saw the JPEG-encoded cache file
    with Image.open(buf) as im:
        im = im.convert("RGB")
    w, h = im.size  # torchvision Resize(int): shorter side = RESIZE, longer = int(RESIZE * long / short)
    if w <= h:
        size = (RESIZE, int(RESIZE * h / w))
    else:
        size = (int(RESIZE * w / h), RESIZE)
    im = im.resize(size, Image.BILINEAR)
    top, left = int(round((im.height - CROP) / 2.0)), int(round((im.width - CROP) / 2.0))  # torchvision CenterCrop
    im = im.crop((left, top, left + CROP, top + CROP))
    x = (np.asarray(im, np.float32) / 255.0 - MEAN) / STD
    return x.transpose(2, 0, 1)[None].copy()


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=-1, keepdims=True)


def decide(probs: np.ndarray, classes: list[str], threshold: float) -> dict:
    order = np.argsort(-probs)[:3]
    top3 = [{"class": classes[i], "probability": round(float(probs[i]), 4)} for i in order]
    not_sure = bool(probs[order[0]] < threshold)
    return {"label": "not sure" if not_sure else classes[order[0]], "not_sure": not_sure, "top3": top3}


def pick_threshold(maxprob: np.ndarray, correct: np.ndarray, keep: float = 0.95) -> float:
    """Lowest max-probability that still keeps at least `keep` of the correct predictions.

    Applied to VALIDATION predictions only; photos below it are answered "not sure".
    """
    p = np.sort(np.asarray(maxprob)[np.asarray(correct, bool)])
    if p.size == 0:
        return 1.0
    return float(p[int(np.floor((1 - keep) * p.size))])


def choose_threshold(val_max, correct, nonrice_max, keep: float = 0.95, catch: float = 0.80,
                     min_keep: float = 0.80) -> tuple[float, dict]:
    """Threshold from VALIDATION rice photos and the threshold-only non-rice photos (fixed in docs/leaf-model.md).

    Take the lowest threshold that answers "not sure" for `catch` of the non-rice photos, as long as it still
    keeps `min_keep` of the correct rice answers; never go below the keep-95 % rice threshold. Otherwise use the
    rice threshold alone and record that the non-rice target was not met on validation.
    """
    val_max, correct, nonrice = np.asarray(val_max), np.asarray(correct, bool), np.asarray(nonrice_max)
    t_rice = pick_threshold(val_max, correct, keep)
    t_non = next((float(v) for v in np.unique(np.append(nonrice, 1.0 + 1e-9)) if (nonrice < v).mean() >= catch), 1.0)
    t = max(t_rice, t_non)
    kept = float((val_max[correct] >= t).mean()) if correct.any() else 0.0
    if kept >= min_keep:
        rule, met = ("non-rice catch" if t_non > t_rice else f"keep {keep:.0%} of correct rice"), True
    else:
        t, rule, met = t_rice, f"keep {keep:.0%} of correct rice", False
    return t, {"rule_used": rule, "nonrice_target_met": met, "rice_threshold": round(t_rice, 4),
               "nonrice_threshold": round(t_non, 4),
               "val_correct_kept": round(float((val_max[correct] >= t).mean()), 4) if correct.any() else 0.0,
               "val_nonrice_caught": round(float((nonrice < t).mean()), 4) if nonrice.size else None}


def shared_class_f1(confusion, idx: list[int]) -> float:
    """Macro F1 over the shared classes of a full confusion matrix: predicting any other class is wrong."""
    cm = np.asarray(confusion)
    f1 = []
    for i in idx:
        tp, pred, sup = cm[i, i], cm[:, i].sum(), cm[i].sum()
        pr, rc = (tp / pred if pred else 0.0), (tp / sup if sup else 0.0)
        f1.append(2 * pr * rc / (pr + rc) if pr + rc else 0.0)
    return float(np.mean(f1))


def metrics(y_true, y_pred, n_classes: int) -> dict:
    cm = np.zeros((n_classes, n_classes), int)
    for t, p in zip(y_true, y_pred):
        cm[t, p] += 1
    tp = np.diag(cm).astype(float)
    support, predicted = cm.sum(1), cm.sum(0)
    recall = np.divide(tp, support, out=np.zeros(n_classes), where=support > 0)
    precision = np.divide(tp, predicted, out=np.zeros(n_classes), where=predicted > 0)
    f1 = np.divide(2 * precision * recall, precision + recall, out=np.zeros(n_classes), where=precision + recall > 0)
    return {
        "accuracy": float(tp.sum() / max(1, cm.sum())),
        "macro_f1": float(f1.mean()),
        "recall": [round(float(r), 4) for r in recall],
        "confusion": cm.tolist(),
    }


@lru_cache(maxsize=1)
def load() -> tuple:
    """(onnxruntime session, metadata). Raises FileNotFoundError if the model is not shipped."""
    import onnxruntime as ort

    meta = json.loads(MODEL_JSON.read_text(encoding="utf-8"))
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1  # small free-tier instance
    try:
        sess = ort.InferenceSession(str(MODEL_ONNX), opts, providers=["CPUExecutionProvider"])
    except Exception as e:  # onnxruntime's own NoSuchFile / InvalidProtobuf, so callers answer 503
        raise FileNotFoundError(f"leaf model could not be loaded: {MODEL_ONNX.name}") from e
    return sess, meta


def predict(data: bytes) -> dict:
    sess, meta = load()
    x = preprocess(data)
    probs = softmax(sess.run(None, {sess.get_inputs()[0].name: x})[0])[0]
    return decide(probs, meta["classes"], meta["threshold"])
