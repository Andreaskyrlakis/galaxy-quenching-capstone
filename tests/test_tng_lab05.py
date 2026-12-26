"""Tests for src/tng_lab05.py: the other period must use exactly the rules of the main table."""
import numpy as np
import pandas as pd
import pytest

from src.config import load_config, repo_path
from src.features import FINAL_INPUTS, load_final_table
from src.tng_lab05 import BASE_INPUTS, add_all_inputs, add_base_inputs, add_target, period_config


def test_period_config_moves_the_snapshots_and_leaves_the_original_alone():
    cfg = load_config()
    cfg5 = period_config(cfg, redshift=0.4)
    assert cfg5["simulation"]["initial_snapshot"] == 72 and cfg5["simulation"]["target_snapshot"] == 78
    assert cfg5["simulation"]["initial_redshift"] == 0.4
    assert cfg5["sample_selection"] == cfg["sample_selection"]                 # same selection rules
    assert cfg["simulation"]["initial_snapshot"] == 78                         # original untouched


def test_add_target_marks_quenched_galaxies_and_leaves_untracked_ones_empty():
    table = pd.DataFrame({"tracking_status": ["ok", "ok", "merged", "ok"],
                          "future_stellar_mass": [1e10, 1e10, 1e10, 0.0],
                          "future_sfr": [0.05, 0.5, 0.0, 0.0]})
    out = add_target(table, threshold=1e-11)
    assert out["quenched"].iloc[0] == 1.0 and out["quenched"].iloc[1] == 0.0  # 5e-12 and 5e-11 per year
    assert np.isnan(out["quenched"].iloc[2]) and np.isnan(out["quenched"].iloc[3])


@pytest.fixture(scope="module")
def main_table():
    """The main (78 -> 84) galaxies: raw Lab 02 columns and the inputs notebook 01 + features.py made."""
    cfg = load_config()
    prepared = pd.read_csv(repo_path(cfg["paths"]["processed_dir"]) / "galaxies_prepared.csv")
    return cfg, load_final_table(repo_path("."), cfg, prepared)


def test_base_inputs_match_notebook_01_on_the_main_table(main_table):
    cfg, final = main_table
    raw = pd.read_csv(repo_path(cfg["paths"]["raw_table"]))
    raw = raw[raw["initial_subfind_id"].isin(final["initial_subfind_id"])].reset_index(drop=True)
    mine = add_base_inputs(raw, cfg["log_floors"]).set_index("initial_subfind_id")[BASE_INPUTS]
    theirs = final.set_index("initial_subfind_id").loc[mine.index, BASE_INPUTS]
    np.testing.assert_allclose(mine.to_numpy(float), theirs.to_numpy(float), rtol=1e-6)


def test_all_17_inputs_match_the_final_model_inputs(main_table):
    cfg, final = main_table
    raw = pd.read_csv(repo_path(cfg["paths"]["raw_table"]))
    lab04 = pd.read_csv(repo_path(cfg["paths"]["lab04_table"]))
    raw = raw[raw["initial_subfind_id"].isin(final["initial_subfind_id"])].merge(lab04, on="initial_subfind_id")
    mine = add_all_inputs(raw, cfg["log_floors"]).set_index("initial_subfind_id")[FINAL_INPUTS]
    theirs = final.set_index("initial_subfind_id").loc[mine.index, FINAL_INPUTS]
    assert len(mine) == len(final)
    np.testing.assert_allclose(mine.to_numpy(float), theirs.to_numpy(float), rtol=1e-6)


def test_finish_table_builds_target_and_17_inputs_from_catalogue_arrays():
    """Two fake galaxies at snapshot 72 run through the same assembly as the Lab run."""
    from src.tng_lab05 import finish_table
    cfg5 = period_config(load_config(), redshift=0.4)
    n = 3
    mass = np.zeros((n, 6))
    mass[:, 0], mass[:, 4] = 0.5, 1.0                                       # gas and stars, 1e10 Msun/h
    sub0 = {"SubhaloGrNr": np.array([0, 0, 1]), "SubhaloPos": np.ones((n, 3)),
            "SubhaloLenType": np.full((n, 6), 500), "SubhaloMassType": mass,
            "SubhaloBHMass": np.array([0.01, 0.0, 0.01]), "SubhaloBHMdot": np.array([1e-4, 0.0, 1e-4]),
            "SubhaloSFR": np.array([2.0, 1.0, 1.0]), "SubhaloSFRinRad": np.ones(n),
            "SubhaloHalfmassRadType": np.full((n, 6), 5.0)}
    grp0 = {"GroupFirstSub": np.array([0, 2]), "Group_M_Crit200": np.array([100.0, 20.0])}
    sub1 = {"SubhaloMassType": mass, "SubhaloSFR": np.array([2.0, 0.0, 1.0]), "SubhaloSFRinRad": np.ones(n),
            "SubhaloFlag": np.ones(n)}
    ids = np.array([0, 1])
    inputs = {"bh_cumegyinjection_rm": np.array([0.0, 0.0]), "bh_cumegyinjection_qm": np.array([1e5, 0.0]),
              "env_host_distance_r200": np.array([0.0, 0.3]), "env_neighbours_within_1000": np.array([2, 2]),
              "env_neighbours_within_2000": np.array([5, 5]), "env_massive_neighbour_dist": np.array([900.0, 950.0])}
    table = finish_table(cfg5, sub0, grp0, sub1, ids, np.array([0, 1]), np.array(["ok", "ok"]),
                         np.array([6, 6]), inputs)
    assert table["initial_snapshot"].tolist() == [72, 72] and table["target_snapshot"].tolist() == [78, 78]
    assert table["quenched"].tolist() == [0.0, 1.0]                         # galaxy 1 stops forming stars
    assert table["is_central"].tolist() == [1, 0] and table["no_black_hole"].tolist() == [0, 1]
    assert np.isfinite(table[FINAL_INPUTS].to_numpy(float)).all()
