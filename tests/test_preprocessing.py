"""Tests of target construction and the leakage guard on a hand-made table."""
import numpy as np
import pandas as pd
import pytest

from src.config import load_config
from src.preprocessing import FEATURE_SETS, add_log_features, add_target, check_no_leakage, modelling_sample


def toy_table():
    return pd.DataFrame({
        "stellar_mass": [1e10, 1e10, 1e10],
        "gas_mass": [1e9, 0.0, 1e9],
        "initial_sfr": [1.0, 0.5, 0.2],
        "stellar_half_mass_radius_kpc": [3.0, 2.0, 4.0],
        "black_hole_mass": [1e7, 0.0, 1e8],
        "black_hole_accretion_rate": [1e-3, 0.0, 1e-4],
        "halo_mass_m200c": [1e12, 1e13, 1e12],
        "is_central": [1, 0, 1],
        "tracking_status": ["ok", "ok", "merged"],
        "future_stellar_mass": [1.1e10, 1.0e10, np.nan],
        "future_sfr": [1.0, 0.0, np.nan],
    })


def test_target_threshold():
    t = add_target(toy_table(), 1e-11)
    assert t["quenched_future"].tolist()[:2] == [0.0, 1.0]  # sSFR 9e-11 active; SFR = 0 quenched
    assert np.isnan(t["quenched_future"].iloc[2])            # no tracked descendant values -> no target


def test_log_features_are_finite_with_zeros():
    t = add_log_features(toy_table(), load_config()["log_floors"])
    for cols in FEATURE_SETS.values():
        assert np.isfinite(t[cols].to_numpy(dtype=float)).all()
    assert t["black_hole_mass_is_zero"].tolist() == [0, 1, 0]


def test_modelling_sample_reports_dropped_rows():
    kept, dropped = modelling_sample(toy_table(), ["ok"])
    assert len(kept) == 2 and dropped.to_dict() == {"merged": 1}


def test_every_feature_set_passes_leakage_guard():
    for cols in FEATURE_SETS.values():
        assert check_no_leakage(cols)


def test_leakage_guard_catches_future_column():
    with pytest.raises(ValueError):
        check_no_leakage(["log_stellar_mass", "future_sfr"])
