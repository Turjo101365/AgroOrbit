"""Scoring our own officer-labelled leaf photos: per-class results, "not sure" rate, GPS check, no training."""
import io

import pytest
from PIL import Image

from app.ml import eval_own_photos as ev
from app.ml import leaf_data as ld

CLASSES = ["Bacterial Leaf Blight", "Brown Spot", "Healthy Rice Leaf"]


def photo(path, gps=False, color=(40, 140, 60)):
    img = Image.new("RGB", (64, 64), color)
    exif = Image.Exif()
    if gps:
        exif[0x8825] = {1: "N", 2: (24.0, 0.0, 0.0)}  # GPS IFD
    img.save(path, "JPEG", exif=exif)


def fake_predict(answers):
    """Answer by the photo's red channel, so each file gets a fixed prediction."""
    def predict(blob):
        red = Image.open(io.BytesIO(blob)).getpixel((0, 0))[0]
        label = answers[red]
        return {"label": label, "not_sure": label == "not sure", "top3": []}
    return predict


@pytest.fixture
def folder(tmp_path):
    d = tmp_path / "own"
    d.mkdir()
    photo(d / "a.jpg", color=(10, 0, 0))
    photo(d / "b.jpg", color=(20, 0, 0))
    photo(d / "c.jpg", color=(30, 0, 0), gps=True)
    photo(d / "d.jpg", color=(40, 0, 0))
    (tmp_path / "labels.csv").write_text(
        "filename,label\na.jpg,Bacterial Leaf Blight\nb.jpg,Bacterial Leaf Blight\nc.jpg,Brown Spot\n"
        "d.jpg,Healthy Rice Leaf\nmissing.jpg,Brown Spot\n", encoding="utf-8")
    return d


def test_per_class_results_and_not_sure_rate(folder):
    labels = ev.read_labels(folder.parent / "labels.csv", CLASSES)
    answers = {10: "Bacterial Leaf Blight", 20: "not sure", 30: "Brown Spot", 40: "Brown Spot"}
    r = ev.evaluate(folder, labels, fake_predict(answers))
    blb, bs, healthy = (r["per_class"][c] for c in CLASSES)
    assert (blb["n"], blb["correct"], blb["not_sure"]) == (2, 1, 1) and blb["recall"] == 0.5
    assert bs["recall"] == 1.0 and bs["precision"] == 0.5  # d.jpg (healthy) was also called brown spot
    assert healthy["recall"] == 0.0
    assert r["n"] == 4 and r["not_sure_rate"] == 0.25 and r["accuracy"] == 0.5
    assert r["missing"] == ["missing.jpg"]
    assert r["gps"] == ["c.jpg"]  # must be stripped before anyone shares or commits it


def test_unknown_label_is_refused(tmp_path):
    (tmp_path / "l.csv").write_text("filename,label\na.jpg,Rice Blast?\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Rice Blast"):
        ev.read_labels(tmp_path / "l.csv", CLASSES)


def test_refuses_a_folder_inside_the_training_data(tmp_path):
    with pytest.raises(ValueError, match="training"):
        ev.evaluate(ld.LEAF_ROOT / "own", {}, fake_predict({}))


def test_photos_never_reach_training_code():
    import inspect
    src = inspect.getsource(ev)
    assert "train" not in src.replace("training", "")  # no training import or call
