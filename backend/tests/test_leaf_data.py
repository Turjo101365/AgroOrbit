"""Leaf data cleaning and splitting (Phase 8, step 1-2)."""
from collections import Counter

from app.ml import leaf_data as ld


FAR = 2**64 - 1  # 64 bits from 0: never a near-duplicate


def rec(name, label, sha, ph, source="original"):
    return {"path": name, "label": label, "sha": sha, "phash": ph, "source": source}


def test_exact_duplicates_same_label_keep_one():
    recs = [rec("a", "Brown Spot", "s1", 0), rec("b", "Brown Spot", "s1", 0), rec("c", "Healthy", "s2", FAR)]
    kept, report = ld.clean(recs, external=[])
    assert sorted(r["path"] for r in kept) == ["a", "c"]
    assert report["exact_duplicates_removed"] == 1
    assert report["conflicting_removed"] == 0


def test_conflicting_copies_all_removed():
    recs = [rec("a", "Brown Spot", "s1", 0), rec("b", "Leaf Blast", "s1", 0), rec("c", "Healthy", "s2", FAR)]
    kept, report = ld.clean(recs, external=[])
    assert [r["path"] for r in kept] == ["c"]
    assert report["conflicting_removed"] == 2


def test_near_duplicates_with_conflicting_labels_removed():
    # 1 bit apart = near-duplicate photo; different labels = conflict
    recs = [rec("a", "Brown Spot", "s1", 0b1000), rec("b", "Leaf Blast", "s2", 0b1001), rec("c", "Healthy", "s3", FAR)]
    kept, report = ld.clean(recs, external=[], max_dist=4)
    assert [r["path"] for r in kept] == ["c"]
    assert report["conflicting_removed"] == 2


def test_file_shared_with_external_set_removed_from_training():
    recs = [rec("a", "Brown Spot", "s1", 0), rec("c", "Healthy", "s2", FAR)]
    ext = [rec("x", "Brown Spot", "s1", 0, source="riceleafbd")]
    kept, report = ld.clean(recs, external=ext)
    assert [r["path"] for r in kept] == ["c"]
    assert report["shared_with_external_removed"] == 1


def test_near_shared_with_external_also_removed():
    recs = [rec("a", "Brown Spot", "s1", 0b11), rec("c", "Healthy", "s2", FAR)]
    ext = [rec("x", "Brown Spot", "s9", 0b10, source="riceleafbd")]
    kept, report = ld.clean(recs, external=ext, max_dist=4)
    assert [r["path"] for r in kept] == ["c"]


def test_groups_join_near_duplicates_transitively():
    groups = ld.near_groups([0b0, 0b1, 0b11, FAR], max_dist=1)
    assert groups[0] == groups[1] == groups[2] != groups[3]


def test_split_keeps_groups_together_and_covers_every_class():
    recs = []
    for label in ["A", "B", "C"]:
        for g in range(20):
            for k in range(2):  # pairs of near-duplicates
                recs.append({**rec(f"{label}{g}_{k}", label, f"{label}{g}{k}", 0), "group": f"{label}{g}"})
    split = ld.split(recs, fracs=(0.7, 0.15, 0.15), seed=0)
    by_group = {}
    for r in recs:
        by_group.setdefault(r["group"], set()).add(split[r["path"]])
    assert all(len(s) == 1 for s in by_group.values())
    for part in ("train", "val", "test"):
        assert {r["label"] for r in recs if split[r["path"]] == part} == {"A", "B", "C"}
    counts = Counter(split.values())
    assert counts["train"] > counts["val"] > 0 and counts["test"] > 0


def test_split_is_deterministic():
    recs = [{**rec(f"p{i}", "AB"[i % 2], f"s{i}", 0), "group": f"g{i}"} for i in range(40)]
    assert ld.split(recs, seed=3) == ld.split(recs, seed=3)


def test_nonrice_split_uses_disjoint_categories_and_photos():
    from pathlib import Path
    files = [Path(f"101_ObjectCategories/cat{c}/img{i}.jpg") for c in range(10) for i in range(40)]
    a, b = ld.nonrice_split(files, n=100, seed=7)
    assert len(a) == len(b) == 100
    assert not {p.parent.name for p in a} & {p.parent.name for p in b}
    assert ld.nonrice_split(files, n=100, seed=7) == (a, b)
