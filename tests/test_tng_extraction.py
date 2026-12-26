"""Tests of the extraction logic on small hand-made trees. No TNG data or server needed.

Run from the repository root:  python -m pytest -q
"""
import json

import numpy as np
import pytest

from src.config import load_config, repo_path
from src.tng_extraction import (
    bh_accretion_to_msun_per_yr, central_flag, length_to_physical_kpc, mass_to_msun,
    select_initial_sample, specific_sfr, track_descendant, track_many,
)


def make_tree(rows):
    """rows: list of (SubhaloID, DescendantID, FirstProgenitorID, SnapNum, SubfindID), stored contiguously."""
    a = np.array(rows, dtype=np.int64)
    return {"SubhaloID": a[:, 0], "DescendantID": a[:, 1], "FirstProgenitorID": a[:, 2],
            "SnapNum": a[:, 3], "SubfindID": a[:, 4]}


# A miniature tree, root first as in SubLink storage order (IDs = 100 + row).
#   row 0  id100  snap 84  sfid 7   descendant of 101 (main) and of 104 (secondary)
#   row 1  id101  snap 82  sfid 5   -> 100
#   row 2  id102  snap 80  sfid 3   -> 101
#   row 3  id103  snap 78  sfid 1   -> 102          main branch: ok
#   row 4  id104  snap 80  sfid 9   -> 100 (but FirstProgenitor of 100 is 101): merged
#   row 5  id105  snap 78  sfid 2   -> 104
#   row 6  id106  snap 78  sfid 4   -> -1           lost
#   row 7  id107  snap 85  sfid 8   descendant of 108, jumps over 84
#   row 8  id108  snap 83  sfid 6   -> 107
#   row 9  id109  snap 78  sfid 0   -> 108          skipped target snapshot
TREE = make_tree([
    (100, -1, 101, 84, 7), (101, 100, 102, 82, 5), (102, 101, 103, 80, 3), (103, 102, -1, 78, 1),
    (104, 100, 105, 80, 9), (105, 104, -1, 78, 2), (106, -1, -1, 78, 4),
    (107, -1, 108, 85, 8), (108, 107, 109, 83, 6), (109, 108, -1, 78, 0),
])


def test_main_branch_is_ok():
    assert track_descendant(3, 1, TREE, 84) == (7, "ok", 3)


def test_absorbed_galaxy_is_merged():
    desc, status, _ = track_descendant(5, 2, TREE, 84)
    assert (desc, status) == (7, "merged")


def test_lost_galaxy():
    assert track_descendant(6, 4, TREE, 84)[1] == "no_descendant"


def test_skipped_snapshot():
    assert track_descendant(9, 0, TREE, 84)[:2] == (-1, "skipped_target_snapshot")


def test_not_in_tree():
    assert track_descendant(-1, 123, TREE, 84) == (-1, "not_in_tree", 0)


def test_wrong_start_row_raises():
    with pytest.raises(ValueError):
        track_descendant(3, 999, TREE, 84)


def test_broken_contiguity_raises():
    bad = make_tree([(100, -1, 101, 84, 7), (101, 100, -1, 78, 1)])
    bad["SubhaloID"] = np.array([100, 150])  # descendant ID no longer matches its row
    bad["DescendantID"] = np.array([-1, 100])
    with pytest.raises(ValueError):
        track_descendant(1, 1, bad, 84)


def test_track_many_uses_rownum_not_index():
    rownum = np.full(10, -1)
    rownum[[1, 2, 4]] = [3, 5, 6]  # SubfindID -> row in tree
    desc, status, _ = track_many(np.array([1, 2, 4, 8]), rownum, TREE, 84)
    assert desc.tolist() == [7, 7, -1, -1]
    assert status.tolist() == ["ok", "merged", "no_descendant", "not_in_tree"]


def test_unit_conversions():
    h = 0.6774
    assert mass_to_msun(1.0, h) == pytest.approx(1e10 / h)
    assert bh_accretion_to_msun_per_yr(1.0) == pytest.approx(10.22, rel=1e-3)
    assert length_to_physical_kpc(1.0, h, 0.2977) == pytest.approx(1 / h / 1.2977)
    assert np.isnan(specific_sfr([1.0], [0.0])[0])
    assert specific_sfr([1.0], [1e10])[0] == pytest.approx(1e-10)


def test_central_flag():
    # groups 0 and 1; subhalo 0 and 2 are the first subhalo of their group
    assert central_flag([0, 0, 1, 1], [0, 2]).tolist() == [True, False, True, False]


def test_selection_cutflow_is_monotone():
    sel = load_config()["sample_selection"]
    mstar = np.array([5e8, 2e9, 2e9, 2e9, 2e10])
    nstar = np.array([500, 50, 500, 500, 5000])
    flag = np.array([1, 1, 1, 0, 1])
    ssfr = np.array([1e-10, 1e-10, 1e-10, 1e-10, 1e-12])
    mask, cutflow = select_initial_sample(mstar, nstar, flag, ssfr, sel)
    assert mask.tolist() == [False, False, True, False, False]
    remaining = [c["remaining"] for c in cutflow]
    assert remaining == sorted(remaining, reverse=True)


def test_known_pairs_fixture():
    cfg = load_config()
    pairs = json.loads(repo_path(cfg["extraction"]["known_pairs_file"]).read_text())["pairs"]
    assert len(pairs) == 14
    assert all(p["descendant_subfind_id"] != p["initial_subfind_id"] for p in pairs)
    assert sum(p["tracking_status"] == "merged" for p in pairs) == 1
