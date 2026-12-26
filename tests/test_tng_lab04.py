"""Tests for src/tng_lab04.py on small hand-built data (no TNG files needed)."""
import numpy as np
import pytest

from src.tng_lab04 import black_hole_sums, environment, forward_path, path_table, periodic_distance


def _tree():
    """A host H (81 <- 80 <- 79) that absorbs a smaller galaxy G (79 <- 78) at snapshot 80.

    Rows: 0 = H at 81, 1 = H at 80, 2 = H at 79, 3 = G at 79, 4 = G at 78. SubhaloID = row.
    """
    snap = np.array([81, 80, 79, 79, 78])
    desc = np.array([-1, 0, 1, 1, 3])
    first = np.array([1, 2, -1, 4, -1])
    nxt = np.array([-1, -1, 3, -1, -1])           # H at 79 and G at 79 are both progenitors of H at 80
    mass = np.zeros((5, 6))
    mass[:, 4] = [1.0, 1.0, 1.0, 0.25, 0.25]       # G is four times lighter than H
    return {
        "SubhaloID": np.arange(5), "DescendantID": desc, "FirstProgenitorID": first, "NextProgenitorID": nxt,
        "SnapNum": snap, "SubfindID": np.arange(5),
        "FirstSubhaloInFOFGroupID": np.array([0, 1, 2, 2, 4]),   # G at 79 is a satellite of H at 79
        "SubhaloMassType": mass, "SubhaloMassInRadType": mass / 2, "SubhaloSFR": np.ones(5),
        "SubhaloSFRinRad": np.ones(5), "SubhaloBHMass": np.full(5, 0.01), "SubhaloBHMdot": np.full(5, 0.001),
        "Group_M_Crit200": np.full(5, 10.0),
    }


def test_black_hole_sums_adds_each_galaxys_black_holes():
    offset, count = np.array([0, 2, 2]), np.array([2, 0, 1])
    values = np.array([1.0, 2.0, 5.0])
    assert black_hole_sums(np.array([0, 1, 2]), offset, count, values).tolist() == [3.0, 0.0, 5.0]


def test_periodic_distance_wraps_around_the_box():
    assert periodic_distance([1.0, 0, 0], [99.0, 0, 0], box=100.0) == pytest.approx(2.0)


def test_environment_counts_neighbours_and_finds_the_nearest_massive_one():
    pos = np.array([[10.0, 10, 10], [12.0, 10, 10], [50.0, 50, 50], [98.0, 10, 10]])
    mass = np.array([1e10, 1e9, 1e9, 1e11])       # galaxy 3 is massive and, through the box edge, 12 from galaxy 0
    out = environment(np.array([0, 3]), pos, mass, host_number=np.array([0, 0, 1, 2]),
                      group_positions=np.array([[10.0, 10, 10], [50.0, 50, 50], [98.0, 10, 10]]),
                      group_r200=np.array([5.0, 5.0, 5.0]), box=100.0, radii=(5.0, 20.0), massive_min_mass=1e10)
    assert out["neighbours_within_5"].tolist() == [1, 0]
    assert out["neighbours_within_20"].tolist() == [2, 2]
    assert out["massive_neighbour_dist"][0] == pytest.approx(12.0)   # galaxy 3, across the periodic edge
    assert out["massive_neighbour_dist"][1] == pytest.approx(12.0)   # galaxy 3's nearest other massive one is 0
    assert out["host_distance_r200"].tolist() == [0.0, 0.0]


def test_forward_path_sees_a_galaxy_merging_in():
    rows, merged_in, status = forward_path(2, _tree(), 81)          # H from 79 to 81
    assert rows == {80: 1, 81: 0} and merged_in == {80: [3], 81: []} and status == "ok"


def test_forward_path_marks_the_absorbed_galaxy_as_merged():
    rows, merged_in, status = forward_path(4, _tree(), 81)          # G from 78: absorbed by H at 80
    assert rows == {79: 3, 80: 1, 81: 0} and merged_in[80] == [2] and status == "merged"


def test_path_table_records_centrality_and_merger_ratio():
    cfg = {"simulation": {"hubble_h": 0.5}}
    table = path_table(cfg, np.array([2, 4]), np.array([2, 4]), _tree(), 79, 81)
    assert table["status_path"].tolist() == ["ok", "merged"]
    assert np.isnan(table["is_central_79"].iloc[0]) and table["is_central_79"].iloc[1] == 0.0   # G is a satellite
    assert table["n_merging_80"].tolist() == [1, 1]
    assert table["merger_mass_ratio_80"].iloc[0] == pytest.approx(0.25)    # H swallows a galaxy 4 times lighter
    assert table["merger_mass_ratio_81"].iloc[0] == 0.0                    # no merger at that step
