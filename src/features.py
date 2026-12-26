"""Inputs of the final model: the 9 inputs at snapshot 78 plus the Lab 04 black-hole energy and environment.

Notebook 13 built these 8 new inputs inside the notebook. Notebooks 14 to 18 need exactly the
same inputs for the training galaxies and for the test galaxies, so they are built here once.
The floors are fixed numbers (not taken from the data), so the test galaxies are transformed
with the same rule as the training galaxies.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from src.notebook_tools import INPUTS

# Smallest values kept before log10, in the code units of BH_CumEgyInjection_*. They sit just
# below the smallest non-zero values seen in the training galaxies (log10 about -4.1 and 3.4).
KINETIC_ENERGY_FLOOR = 1e-5
THERMAL_ENERGY_FLOOR = 1e3

BLACK_HOLE_ENERGY = ["log_kinetic_energy", "log_thermal_energy", "kinetic_mode_on", "kinetic_share"]
ENVIRONMENT = ["host_distance_r200", "log_neighbours_1000", "log_neighbours_2000", "log_massive_neighbour_dist"]
FINAL_INPUTS = INPUTS + BLACK_HOLE_ENERGY + ENVIRONMENT


def add_new_inputs(frame):
    """Return a copy of a table holding the Lab 04 columns, with the 8 new inputs added."""
    out = frame.copy()
    kinetic, thermal = out["bh_cumegyinjection_rm"], out["bh_cumegyinjection_qm"]
    out["log_kinetic_energy"] = np.log10(kinetic.clip(lower=KINETIC_ENERGY_FLOOR))
    out["log_thermal_energy"] = np.log10(thermal.clip(lower=THERMAL_ENERGY_FLOOR))
    out["kinetic_mode_on"] = (kinetic > 0).astype(int)                         # the wind mode has switched on
    total = kinetic + thermal
    out["kinetic_share"] = np.where(total > 0, kinetic / total.where(total > 0, 1), 0.0)
    out["host_distance_r200"] = out["env_host_distance_r200"].clip(upper=5)    # 0 for centrals, capped at 5 radii
    out["log_neighbours_1000"] = np.log1p(out["env_neighbours_within_1000"])
    out["log_neighbours_2000"] = np.log1p(out["env_neighbours_within_2000"])
    out["log_massive_neighbour_dist"] = np.log10(out["env_massive_neighbour_dist"])
    return out


def load_final_table(project, config, galaxies):
    """The prepared galaxies joined to the Lab 04 table, with the final inputs (train and test rows)."""
    lab04 = pd.read_csv(Path(project) / config["paths"]["lab04_table"])
    joined = galaxies.merge(lab04, on="initial_subfind_id", how="left", validate="one_to_one")
    return add_new_inputs(joined)
