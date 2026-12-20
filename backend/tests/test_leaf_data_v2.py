"""Leaf v2 data rules (docs/leaf-model.md section 8): field split, disjoint non-rice categories, leak check."""
import random
from collections import Counter
from pathlib import Path

import pytest

from app.ml import leaf_data_v2 as v2


def test_split_rule_constants_fixed():
    assert v2.FIELD_FRACS == (0.60, 0.15, 0.25)
    assert v2.SPLIT_SEED == 20261221
    assert v2.FIELD_LABELS["Tungro Virus"] == v2.TUNGRO
    assert len(v2.CLASSES) == 10 and v2.TUNGRO in v2.CLASSES and v2.NOT_RICE in v2.CLASSES


def test_field_split_by_group_about_60_15_25():
    # 400 well-separated photos per class, plus one near-copy pair that must stay together
    rng = random.Random(0)  # random 64-bit hashes are almost never within 4 bits of each other
    recs = [{"path": f"{c}{i}", "label": c, "sha": f"{c}{i}", "phash": rng.getrandbits(64),
             "source": "riceleafbd"} for c in "AB" for i in range(400)]
    h = rng.getrandbits(64)
    recs += [{"path": "pair1", "label": "A", "sha": "p1", "phash": h, "source": "riceleafbd"},
             {"path": "pair2", "label": "A", "sha": "p2", "phash": h ^ 0b101, "source": "riceleafbd"}]
    kept, parts = v2.field_split(recs)
    share = Counter(parts.values())
    n = len(kept)
    assert abs(share["train"] / n - 0.60) < 0.03
    assert abs(share["val"] / n - 0.15) < 0.03
    assert abs(share["test"] / n - 0.25) < 0.03
    assert parts["pair1"] == parts["pair2"]
    assert v2.field_split(recs)[1] == parts  # fixed seed


def test_category_of_merges_faces():
    assert v2.category_of(Path("x/101_ObjectCategories/Faces_easy/a.jpg")) == "caltech/Faces"
    assert v2.category_of(Path("x/101_ObjectCategories/Faces/a.jpg")) == "caltech/Faces"
    assert v2.category_of(Path("x/plantdoc_images/train/Corn leaf blight/a.jpg")) == "leaves/corn"
    assert v2.category_of(Path("x/plantdoc_images/test/Corn rust leaf/b.jpg")) == "leaves/corn"


def test_category_groups_disjoint_and_complete():
    cats = [f"caltech/c{i}" for i in range(101)] + [f"leaves/s{i}" for i in range(12)]
    g = v2.category_groups(cats)
    assert set(g) == set(cats)
    for kind in ("caltech", "leaves"):
        assert set(p for c, p in g.items() if c.startswith(kind)) == {"train", "val", "test"}
    assert Counter(p for c, p in g.items() if c.startswith("leaves")) == {"train": 6, "val": 3, "test": 3}
    assert v2.category_groups(list(reversed(cats))) == g  # order does not matter


def test_nonrice_pick_respects_groups_and_caps():
    files = [Path(f"r/101_ObjectCategories/c{i}/{j}.jpg") for i in range(40) for j in range(30)]
    files += [Path(f"r/plantdoc_images/train/S{i} leaf/{j}.jpg") for i in range(12) for j in range(50)]
    picked = v2.nonrice_pick(files, v2.NONRICE_N)
    split_of_cat = {}
    for _, _, cat, part in picked:
        assert split_of_cat.setdefault(cat, part) == part
    n = Counter((kind, part) for _, kind, _, part in picked)
    assert n[("objects", "train")] == v2.NONRICE_N[("objects", "train")]
    assert n[("leaves", "test")] == 150  # 3 test species x 50 photos
    assert v2.nonrice_pick(files, v2.NONRICE_N) == picked


def row(path, sha, group, split, category=""):
    return {"path": path, "sha": sha, "group": group, "split": split, "category": category}


def test_leak_check_passes_clean_rows():
    v2.check_no_leaks([row("a", "s1", "g1", "train"), row("b", "s2", "g2", "test"),
                       row("c", "s3", "caltech/x", "val", "caltech/x")])


@pytest.mark.parametrize("rows", [
    [row("a", "s1", "g1", "train"), row("b", "s1", "g2", "test")],  # same file in two splits
    [row("a", "s1", "g1", "train"), row("b", "s2", "g1", "val")],  # near-copy group split apart
    [row("a", "s1", "c", "train", "leaves/mango"), row("b", "s2", "d", "test", "leaves/mango")],  # species in two
])
def test_leak_check_fails_on_leaks(rows):
    with pytest.raises(ValueError):
        v2.check_no_leaks(rows)
