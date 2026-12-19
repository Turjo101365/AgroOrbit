"""Leaf model helpers shared by evaluation and serving (Phase 8). NumPy only."""
import io

import numpy as np
import pytest

from app.ml import leaf_model as lm


def test_metrics_per_class_recall_macro_f1_and_confusion():
    y_true = [0, 0, 1, 1, 2, 2]
    y_pred = [0, 1, 1, 1, 2, 0]
    m = lm.metrics(y_true, y_pred, n_classes=3)
    assert m["confusion"] == [[1, 1, 0], [0, 2, 0], [1, 0, 1]]
    assert m["recall"] == [0.5, 1.0, 0.5]
    # precision: c0 1/2, c1 2/3, c2 1/1; f1: 0.5, 0.8, 0.6667
    assert m["macro_f1"] == pytest.approx((0.5 + 0.8 + 2 / 3) / 3)
    assert m["accuracy"] == pytest.approx(4 / 6)


def test_metrics_class_never_predicted_has_zero_f1_not_nan():
    m = lm.metrics([0, 1], [0, 0], n_classes=2)
    assert m["recall"] == [1.0, 0.0]
    assert not np.isnan(m["macro_f1"])


def test_threshold_keeps_given_share_of_correct_validation_predictions():
    maxprob = np.array([0.99, 0.95, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.35, 0.3, 0.2])
    correct = np.array([1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0], bool)
    t = lm.pick_threshold(maxprob, correct, keep=0.9)
    kept_correct = (maxprob[correct] >= t).mean()
    assert kept_correct >= 0.9
    assert t > 0.2  # not trivially zero


def test_decide_returns_top3_and_not_sure_below_threshold():
    classes = ["a", "b", "c", "d"]
    sure = lm.decide(np.array([0.7, 0.2, 0.06, 0.04]), classes, threshold=0.5)
    assert [x["class"] for x in sure["top3"]] == ["a", "b", "c"]
    assert sure["not_sure"] is False and sure["label"] == "a"
    unsure = lm.decide(np.array([0.4, 0.35, 0.15, 0.1]), classes, threshold=0.5)
    assert unsure["not_sure"] is True and unsure["label"] == "not sure"
    assert len(unsure["top3"]) == 3


def test_softmax_rows_sum_to_one():
    p = lm.softmax(np.array([[1.0, 2.0, 3.0], [1000.0, 0.0, 0.0]]))
    assert np.allclose(p.sum(1), 1) and np.isfinite(p).all()


def test_preprocess_shape_and_normalisation():
    PIL = pytest.importorskip("PIL.Image")
    buf = io.BytesIO()
    PIL.new("RGB", (400, 300), (124, 116, 104)).save(buf, "PNG")  # ~ ImageNet mean colour
    x = lm.preprocess(buf.getvalue())
    assert x.shape == (1, 3, 224, 224) and x.dtype == np.float32
    assert np.abs(x).max() < 0.05


def test_preprocess_rejects_non_image():
    pytest.importorskip("PIL.Image")
    with pytest.raises(ValueError):
        lm.preprocess(b"not an image")


def _jpeg(size, colour=(40, 140, 60), exif_orientation=None) -> bytes:
    from PIL import Image
    im = Image.new("RGB", size, colour)
    im.paste((200, 30, 30), (0, 0, size[0] // 3, size[1] // 3))  # mark a corner so rotation shows
    buf = io.BytesIO()
    if exif_orientation:
        exif = Image.Exif()
        exif[0x0112] = exif_orientation
        im.save(buf, "JPEG", exif=exif.tobytes())
    else:
        im.save(buf, "JPEG")
    return buf.getvalue()


def test_threshold_uses_nonrice_validation_photos_when_rice_keep_allows():
    val_max = np.linspace(0.6, 1.0, 100)  # a threshold near 0.66 still keeps ~85 % of rice
    correct = np.ones(100, bool)
    nonrice = np.linspace(0.1, 0.8, 50)  # 80 % of these are below ~0.66
    t, info = lm.choose_threshold(val_max, correct, nonrice)
    assert (nonrice < t).mean() >= 0.8
    assert (val_max[correct] >= t).mean() >= 0.8
    assert info["rule_used"] == "non-rice catch"


def test_threshold_falls_back_when_nonrice_target_costs_too_many_rice_answers():
    val_max = np.linspace(0.5, 0.7, 100)
    correct = np.ones(100, bool)
    nonrice = np.full(50, 0.69)  # catching 80 % would drop nearly all correct rice answers
    t, info = lm.choose_threshold(val_max, correct, nonrice)
    assert t == lm.pick_threshold(val_max, correct, keep=0.95)
    assert info["rule_used"] == "keep 95% of correct rice" and info["nonrice_target_met"] is False


@pytest.mark.parametrize("size", [(20000, 40), (40, 20000), (30, 30), (9000, 9000)])
def test_preprocess_rejects_extreme_pixel_dimensions(size):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("L", size).save(buf, "PNG")  # tiny file, extreme dimensions
    assert len(buf.getvalue()) < 10 * 1024 * 1024
    with pytest.raises(ValueError):
        lm.preprocess(buf.getvalue())


def test_preprocess_applies_phone_exif_rotation():
    upright = lm.preprocess(_jpeg((300, 500)))
    from PIL import Image
    # Same picture stored sideways with orientation 6 ("rotate 90 CW to view"): must give the upright result
    im = Image.open(io.BytesIO(_jpeg((300, 500)))).transpose(Image.Transpose.ROTATE_90)
    buf = io.BytesIO()
    exif = Image.Exif()
    exif[0x0112] = 6
    im.save(buf, "JPEG", exif=exif.tobytes())
    rotated = lm.preprocess(buf.getvalue())
    assert np.abs(upright - rotated).mean() < 0.05


def test_shared_class_f1_counts_other_diseases_as_wrong():
    # classes 0..3; shared = 0 and 1; true 0 predicted as 2 (another disease) is a miss for class 0
    cm = np.array([[1, 0, 1, 0], [0, 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
    f1 = lm.shared_class_f1(cm, [0, 1])
    assert f1 == pytest.approx(((2 * 1 * 0.5) / 1.5 + 1.0) / 2)
