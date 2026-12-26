"""Tests for src/tng_history.py on a small hand-built SubLink tree (no TNG files needed).

Rows follow SubLink's depth-first order: a subhalo's first progenitor is stored right
after it, and SubhaloID equals the storage row, so the row arithmetic can be checked.
"""
import numpy as np
import pytest

from src.tng_history import (build_history_table, descendant_row, history_rows, main_branch_rows,
                             read_at, read_properties)


def _tree():
    rows = []  # (SnapNum, DescendantID, FirstProgenitorID)
    # rows 0-22: one galaxy followed from snapshot 92 down to 70 along its main branch
    for i, snap in enumerate(range(92, 69, -1)):
        rows.append((snap, i - 1 if i > 0 else -1, i + 1 if snap > 70 else -1))
    # rows 23-27: a host (81 -> 79) and a galaxy G (79 -> 78) that falls into it at snapshot 80
    rows += [(81, -1, 24), (80, 23, 25), (79, 24, -1), (79, 24, 27), (78, 26, -1)]
    # rows 28-29: a galaxy whose chain jumps from snapshot 78 straight to 80
    rows += [(80, -1, 29), (78, 28, -1)]
    n = len(rows)
    snap, desc, first = (np.array(column) for column in zip(*rows))
    mass_type = np.zeros((n, 6))
    mass_type[:, 0], mass_type[:, 4] = 0.5, 1.0          # gas 0.5, stars 1.0 (in 1e10 Msun/h)
    return {
        "SubhaloID": np.arange(n), "DescendantID": desc, "FirstProgenitorID": first, "SnapNum": snap,
        "SubfindID": np.arange(n),
        "SubhaloMassType": mass_type, "SubhaloMassInRadType": mass_type / 2,
        "SubhaloSFR": snap.astype(float), "SubhaloSFRinRad": snap / 2.0,
        "SubhaloBHMass": np.full(n, 0.01), "SubhaloBHMdot": np.full(n, 0.001),
        "Group_M_Crit200": np.full(n, 10.0),
    }


def test_main_branch_goes_back_to_the_first_snapshot():
    rows = main_branch_rows(14, _tree(), first_snap=72)      # row 14 is the galaxy at snapshot 78
    assert rows == {78: 14, 77: 15, 76: 16, 75: 17, 74: 18, 73: 19, 72: 20}


def test_main_branch_stops_at_the_first_progenitor():
    assert main_branch_rows(27, _tree(), first_snap=72) == {78: 27}


def test_descendant_row_statuses():
    tree = _tree()
    assert descendant_row(14, tree, 91) == (1, "ok")
    assert descendant_row(27, tree, 81) == (23, "merged")
    assert descendant_row(29, tree, 79) == (-1, "skipped_target_snapshot")
    assert descendant_row(0, tree, 93) == (-1, "no_descendant")


def test_broken_row_arithmetic_is_detected():
    tree = _tree()
    tree["FirstProgenitorID"] = tree["FirstProgenitorID"].copy()
    tree["FirstProgenitorID"][14] = 99                     # points to an ID stored elsewhere
    with pytest.raises(ValueError):
        main_branch_rows(14, tree, first_snap=72)


class _IncreasingOnly:
    """Mimics h5py: fancy indexing must use strictly increasing rows."""
    def __init__(self, values):
        self.values = values

    def __getitem__(self, rows):
        assert np.all(np.diff(rows) > 0), "rows must be strictly increasing"
        return self.values[rows]


def test_read_at_handles_unsorted_and_repeated_rows():
    values = np.arange(10) * 10
    assert read_at(_IncreasingOnly(values), [7, 2, 7, 0]).tolist() == [70, 20, 70, 0]


def test_read_properties_converts_units_and_keeps_missing_rows():
    h = 0.5
    out = read_properties(_tree(), [14, -1], h)
    assert out["stellar_mass"][0] == pytest.approx(1.0 * 1e10 / h)
    assert out["gas_mass_in_rad"][0] == pytest.approx(0.25 * 1e10 / h)
    assert out["sfr"][0] == 78.0
    assert np.isnan(out["stellar_mass"][1])


def test_history_table_has_one_row_per_galaxy():
    tree = _tree()
    cfg = {"simulation": {"hubble_h": 0.5}, "history": {"long_target_snapshot": 91}}
    ids = np.array([14, 27])
    snaps, rows, future_row, future_status = history_rows(ids, np.arange(30), tree, 72, 78, 91)
    table = build_history_table(cfg, ids, snaps, rows, future_row, future_status, tree,
                                {"mergers_NumMergersLastGyr": np.array([0, 2])})
    assert table["history_snapshots_found"].tolist() == [7, 1]
    assert table["sfr_75"].iloc[0] == 75.0 and np.isnan(table["sfr_75"].iloc[1])
    assert table["status_91"].tolist() == ["ok", "no_descendant"]
    assert table["subfind_id_91"].tolist() == [1, -1]
    assert table["mergers_NumMergersLastGyr"].tolist() == [0, 2]


def test_run_full_saves_batches_and_resumes(tmp_path, monkeypatch):
    import src.tng_history as th

    class _File:
        def close(self):
            pass

    ids = np.array([14, 27, 29])
    written = {}
    monkeypatch.setattr(th, "galaxy_ids", lambda cfg: ids)
    monkeypatch.setattr(th, "load_rownum", lambda cfg, snap: np.arange(30))
    monkeypatch.setattr(th, "open_tree", lambda cfg: (_File(), _tree()))
    monkeypatch.setattr(th, "load_mergers", lambda cfg, chunk: {"mergers_NumMergersLastGyr": np.zeros(len(chunk))})
    monkeypatch.setattr(th, "lab_paths", lambda cfg: {"work": tmp_path})
    monkeypatch.setattr(th, "write_outputs", lambda cfg, table, seconds: written.update(table=table))
    cfg = {"simulation": {"hubble_h": 0.5, "initial_snapshot": 78},
           "history": {"first_snapshot": 72, "long_target_snapshot": 91, "batch_size": 2}}

    th.run_full(cfg)
    assert sorted(p.name for p in (tmp_path / "batches_history").iterdir()) == ["batch_000.csv", "batch_001.csv"]
    assert written["table"]["initial_subfind_id"].tolist() == [14, 27, 29]

    (tmp_path / "batches_history" / "batch_001.csv").unlink()     # as if the run had stopped
    th.run_full(cfg)                                                # resumes: only the missing batch is redone
    assert written["table"]["history_snapshots_found"].tolist() == [7, 1, 1]
