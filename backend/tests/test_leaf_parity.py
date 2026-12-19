"""Serving preprocessing == training preprocessing, and PyTorch == the API (needs torch: dev/training only)."""
import io

import numpy as np
import pytest

torch = pytest.importorskip("torch")
T = pytest.importorskip("torchvision.transforms")
from PIL import Image  # noqa: E402

from app.ml import leaf_data as ld  # noqa: E402
from app.ml import leaf_model as lm  # noqa: E402

EVAL_TF = T.Compose([T.Resize(lm.RESIZE), T.CenterCrop(lm.CROP), T.ToTensor(), T.Normalize(lm.MEAN.tolist(), lm.STD.tolist())])


def photo(size, exif=None) -> bytes:
    rng = np.random.default_rng(size[0])
    im = Image.fromarray(rng.integers(0, 255, (size[1], size[0], 3), dtype=np.uint8))
    buf = io.BytesIO()
    kw = {}
    if exif:
        e = Image.Exif()
        e[0x0112] = exif
        kw["exif"] = e.tobytes()
    im.save(buf, "JPEG", quality=90, **kw)
    return buf.getvalue()


def training_tensor(data: bytes, tmp_path) -> np.ndarray:
    """What training saw: the cached photo written by leaf_data, then torchvision's eval transform."""
    cached = tmp_path / "c.jpg"
    with Image.open(io.BytesIO(data)) as im:
        ld.write_cache(im, cached)
    with Image.open(cached) as im:
        return EVAL_TF(im.convert("RGB")).numpy()[None]


@pytest.mark.parametrize("size,exif", [((640, 480), None), ((480, 640), None), ((1001, 777), 6), ((300, 300), 3)])
def test_api_preprocessing_matches_training_exactly(size, exif, tmp_path):
    data = photo(size, exif)
    assert np.allclose(lm.preprocess(data), training_tensor(data, tmp_path), atol=1e-6)


def test_pytorch_and_api_give_the_same_probabilities(tmp_path, client, monkeypatch):
    ort = pytest.importorskip("onnxruntime")
    torch.manual_seed(0)
    net = torch.nn.Sequential(torch.nn.Conv2d(3, 4, 5, stride=4), torch.nn.ReLU(), torch.nn.AdaptiveAvgPool2d(1),
                              torch.nn.Flatten(), torch.nn.Linear(4, 3)).eval()
    path = tmp_path / "tiny.onnx"
    torch.onnx.export(net, (torch.zeros(1, 3, 224, 224),), str(path), input_names=["image"], output_names=["logits"],
                      opset_version=17, dynamo=False)
    classes = ["Bacterial Leaf Blight", "Brown Spot", "Healthy Rice Leaf"]
    meta = {"version": "tiny", "classes": classes, "threshold": 0.0, "status": "experimental"}
    sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    monkeypatch.setattr(lm, "load", lambda: (sess, meta))
    data = photo((800, 600), exif=6)
    with torch.no_grad():
        p_torch = torch.softmax(net(torch.from_numpy(training_tensor(data, tmp_path))), 1).numpy()[0]
    body = client.post("/health/leaf", files={"photo": ("p.jpg", data, "image/jpeg")}).json()
    p_api = {t["class"]: t["probability"] for t in body["top3"]}
    for c, p in zip(classes, p_torch):
        assert abs(p_api[c] - p) < 1e-3
