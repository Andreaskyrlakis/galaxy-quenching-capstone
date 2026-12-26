"""Turn the extracted table into model inputs and the target. Runs in Nuvolos.

All modelling choices that change the data (target threshold, log floors,
feature sets) are read from config/project_config.json, so a robustness check
is a change of one value, not a new copy of the code.
"""
import numpy as np
import pandas as pd

# Columns that describe snapshot 84. They build the target and must never be model inputs.
FUTURE_COLUMNS = [
    "descendant_subfind_id", "future_stellar_mass", "future_sfr", "future_sfr_in_rad",
    "future_subhalo_flag", "future_ssfr", "quenched_future", "tracking_status", "tracking_steps",
]
# Identifiers and positions: used for grouping and splitting only.
ID_COLUMNS = [
    "initial_subfind_id", "initial_snapshot", "target_snapshot", "initial_host_group_id",
    "pos_x_ckpc_h", "pos_y_ckpc_h", "pos_z_ckpc_h",
]

# Nested feature sets for the experiments of docs/research_plan.md.
FEATURE_SETS = {
    "A_baseline": ["log_stellar_mass", "log_gas_fraction", "log_ssfr", "log_stellar_half_mass_radius"],
    "B_black_hole": ["log_stellar_mass", "log_gas_fraction", "log_ssfr", "log_stellar_half_mass_radius",
                     "log_black_hole_mass", "log_black_hole_accretion_rate"],
    "C_environment": ["log_stellar_mass", "log_gas_fraction", "log_ssfr", "log_stellar_half_mass_radius",
                      "log_halo_mass_m200c", "is_central"],
    "D_all": ["log_stellar_mass", "log_gas_fraction", "log_ssfr", "log_stellar_half_mass_radius",
              "log_black_hole_mass", "log_black_hole_accretion_rate", "log_halo_mass_m200c", "is_central"],
}


def add_target(table, threshold_per_yr, sfr_column="future_sfr"):
    """Add future_ssfr and quenched_future (1 = quenched) for rows with a tracked descendant."""
    t = table.copy()
    t["future_ssfr"] = np.where(t["future_stellar_mass"] > 0, t[sfr_column] / t["future_stellar_mass"], np.nan)
    t["quenched_future"] = np.where(t["future_ssfr"].notna(), (t["future_ssfr"] < threshold_per_yr).astype(float), np.nan)
    return t


def add_log_features(table, floors):
    """log10 of the initial properties. Zeros are floored (see config) and flagged."""
    t = table.copy()
    t["log_stellar_mass"] = np.log10(t["stellar_mass"])
    t["log_ssfr"] = np.log10(np.maximum(t["initial_sfr"], floors["sfr_msun_per_yr"]) / t["stellar_mass"])
    t["log_gas_fraction"] = np.log10(np.maximum(t["gas_mass"], floors["gas_mass_msun"]) / t["stellar_mass"])
    t["log_stellar_half_mass_radius"] = np.log10(t["stellar_half_mass_radius_kpc"])
    t["log_black_hole_mass"] = np.log10(np.maximum(t["black_hole_mass"], floors["bh_mass_msun"]))
    t["log_black_hole_accretion_rate"] = np.log10(np.maximum(t["black_hole_accretion_rate"], floors["bh_accretion_msun_per_yr"]))
    t["log_halo_mass_m200c"] = np.log10(t["halo_mass_m200c"].where(t["halo_mass_m200c"] > 0))
    t["black_hole_mass_is_zero"] = (t["black_hole_mass"] <= 0).astype(int)
    t["gas_mass_is_zero"] = (t["gas_mass"] <= 0).astype(int)
    return t


def modelling_sample(table, statuses):
    """Rows whose descendant is tracked with an allowed status; the rest are counted, not silently dropped."""
    keep = table["tracking_status"].isin(statuses)
    return table[keep].reset_index(drop=True), table.loc[~keep, "tracking_status"].value_counts()


def check_no_leakage(feature_names):
    """Fail loudly if a snapshot-84 or identifier column is used as a model input."""
    bad = sorted(set(feature_names) & set(FUTURE_COLUMNS + ID_COLUMNS))
    if bad:
        raise ValueError(f"future or identifier columns used as features: {bad}")
    return True
