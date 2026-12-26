"""Tests for src/features.py on a tiny hand-made table."""
import numpy as np
import pandas as pd
import pytest

from src.features import FINAL_INPUTS, KINETIC_ENERGY_FLOOR, add_new_inputs


def _table():
    return pd.DataFrame({
        "bh_cumegyinjection_rm": [0.0, 100.0],
        "bh_cumegyinjection_qm": [1e6, 300.0],
        "env_host_distance_r200": [0.0, 7.0],
        "env_neighbours_within_1000": [0, 9],
        "env_neighbours_within_2000": [3, 99],
        "env_massive_neighbour_dist": [1000.0, 10.0],
    })


def test_new_inputs_follow_fixed_rules():
    out = add_new_inputs(_table())
    assert out["log_kinetic_energy"].tolist() == pytest.approx([np.log10(KINETIC_ENERGY_FLOOR), 2.0])
    assert out["log_thermal_energy"].tolist() == pytest.approx([6.0, 3.0])        # 300 is raised to the floor 1e3
    assert out["kinetic_mode_on"].tolist() == [0, 1]
    assert out["kinetic_share"].tolist() == pytest.approx([0.0, 0.25])
    assert out["host_distance_r200"].tolist() == [0.0, 5.0]                      # capped at 5 group radii
    assert out["log_neighbours_1000"].tolist() == pytest.approx([0.0, np.log(10)])
    assert out["log_massive_neighbour_dist"].tolist() == pytest.approx([3.0, 1.0])


def test_the_same_galaxy_gets_the_same_inputs_alone_or_in_a_table():
    both = add_new_inputs(_table())
    alone = add_new_inputs(_table().iloc[[1]])
    new = [c for c in FINAL_INPUTS if c in both.columns]
    assert both.loc[1, new].tolist() == alone.loc[1, new].tolist()                 # no dependence on other galaxies


def test_final_inputs_are_17():
    assert len(FINAL_INPUTS) == 17 and len(set(FINAL_INPUTS)) == 17
