# Data dictionary

The project uses four tables extracted in the TNG JupyterLab (all in `data/raw/`, each with a `_metadata.json` file that holds its SHA-256) and one table prepared in Nuvolos (`data/processed/galaxies_prepared.csv`). All of them have one row per galaxy and join on `initial_subfind_id`.

| File | Rows × columns | Written by | Section |
|---|---|---|---|
| `tng100_quenching_78_84.csv` | 16,252 × 24 | `src/tng_extraction.py` (Lab 02) | main table, below |
| `tng100_history_72_91.csv` | 16,252 × 79 | `src/tng_history.py` (Lab 03) | history 72–78, mergers, snapshot 91 |
| `tng100_lab04_energy_environment_path.csv` | 16,252 × 70 | `src/tng_lab04.py` (Lab 04) | black-hole energy, environment, path 79–84 |
| `tng100_lab05_72_78.csv` | 16,565 × 50 | `src/tng_lab05.py` (Lab 05) | the same task one period earlier (72 → 78) |

Source fields and units come from the TNG specifications page and were checked against the files.

Conventions: h = 0.6774; z(78) = 0.2977, z(84) = 0.1973; part type 0 = gas, 4 = stars. Missing values are empty in the CSV (NaN in pandas); -1 means "no such object" for IDs.

**Known at prediction date?** "yes" = snapshot-78 quantity, usable as input. "no" = snapshot 84, used only for the target or checks.

## Raw table (TNG JupyterLab)

| Column | Source field | Unit / conversion | Known at 78? | Role |
|---|---|---|---|---|
| `initial_subfind_id` | row index in catalog 78 | — | yes | ID |
| `initial_snapshot`, `target_snapshot` | constants | 78, 84 | — | ID |
| `initial_host_group_id` | `SubhaloGrNr` (78) | — | yes | grouping for CV, never an input |
| `is_central` | `GroupFirstSub[SubhaloGrNr] == id` | 0/1 | yes | input (set C) |
| `pos_x/y/z_ckpc_h` | `SubhaloPos` (78) | ckpc/h, kept in TNG units | yes | spatial blocks only, never an input |
| `n_star_particles` | `SubhaloLenType[:,4]` | count | yes | selection, resolution check |
| `stellar_mass` | `SubhaloMassType[:,4]` | ×1e10/h → M☉ | yes | input (log) |
| `gas_mass` | `SubhaloMassType[:,0]` | ×1e10/h → M☉ | yes | input (as fraction) |
| `black_hole_mass` | `SubhaloBHMass` | ×1e10/h → M☉ | yes | input (set B) |
| `black_hole_accretion_rate` | `SubhaloBHMdot` | ×10.22 → M☉/yr | yes | input (set B) |
| `initial_sfr` | `SubhaloSFR` | M☉/yr (instantaneous, whole subhalo) | yes | input via sSFR |
| `initial_sfr_in_rad` | `SubhaloSFRinRad` | M☉/yr (within 2 stellar half-mass radii) | yes | robustness |
| `stellar_half_mass_radius_kpc` | `SubhaloHalfmassRadType[:,4]` | ckpc/h ÷ h ÷ (1+z) → physical kpc | yes | input |
| `halo_mass_m200c` | `Group_M_Crit200[SubhaloGrNr]` | ×1e10/h → M☉; host halo for satellites | yes | input (set C) |
| `tracking_status` | SubLink walk | ok (15,915) / merged (307) / not_in_tree (19) / skipped_target_snapshot (11); the code also knows no_descendant, which does not occur | no | filter |
| `tracking_steps` | SubLink walk | number of links followed (6 if no snapshot skipped) | no | check |
| `descendant_subfind_id` | `SubfindID` at the descendant row | −1 if none | no | traceability |
| `future_stellar_mass` | `SubhaloMassType[:,4]` (84, descendant) | M☉ | no | target only |
| `future_sfr` | `SubhaloSFR` (84, descendant) | M☉/yr | no | target only |
| `future_sfr_in_rad` | `SubhaloSFRinRad` (84, descendant) | M☉/yr | no | robustness target |
| `future_subhalo_flag` | `SubhaloFlag` (84, descendant) | 0/1 | no | check |

## Derived columns (Nuvolos, `src/preprocessing.py`)

Two sets of names exist. The names below are those of `src/preprocessing.py` (tests and early notebooks). The notebooks 01 to 21 and the final model use the shorter names of `data/processed/galaxies_prepared.csv` and `src/notebook_tools.py`: `log_mass`, `log_ssfr`, `log_gas_fraction`, `log_size`, `log_halo_mass`, `log_bh_mass`, `log_bh_growth` (accretion rate), `no_black_hole`, `is_central`, plus `quenched` (target) and `set` (train or test, split by halo in notebook 01).

| Column | Definition | Known at 78? |
|---|---|---|
| `log_stellar_mass` | log10 M★ | yes |
| `log_ssfr` | log10(max(SFR, 10⁻⁴) / M★) | yes |
| `log_gas_fraction` | log10(max(M_gas, 10⁶) / M★) | yes |
| `log_stellar_half_mass_radius` | log10 r½ [kpc] | yes |
| `log_black_hole_mass` | log10 max(M_BH, 10⁵) | yes |
| `log_black_hole_accretion_rate` | log10 max(Ṁ_BH, 10⁻⁸) | yes |
| `log_halo_mass_m200c` | log10 M200c (NaN if 0) | yes |
| `black_hole_mass_is_zero`, `gas_mass_is_zero` | indicator of a floored value | yes |
| `future_ssfr` | future_sfr / future_stellar_mass | no |
| `quenched_future` | 1 if future_ssfr < threshold (config), NaN without a tracked descendant | **target** |

Floors (config `log_floors`) keep zeros finite; zeros are always flagged so a model can tell "floored" from "small".

## Quality filters

Applied at extraction: `SubhaloFlag == 1`, M★ ≥ 10⁹ M☉, ≥ 100 star particles, sSFR(78) ≥ 10⁻¹¹ yr⁻¹. Applied in Nuvolos: `tracking_status == "ok"` for the main analysis. Every filter is reported with the number of rows it removes.

## History table, snapshots 72 to 91 (Lab 03, `src/tng_history.py`)

Read from the SubLink tree: going back along the main branch (`FirstProgenitorID`) from 78 to 72, and forward along `DescendantID` from 78 to 91. Masses and rates are converted as in the main table (M☉, M☉/yr).

| Columns | Unit | Known at 78? | Role |
|---|---|---|---|
| `history_snapshots_found` | count (7 = all of 72 to 78) | yes | check |
| `stellar_mass_<s>`, `gas_mass_<s>`, `halo_m200c_<s>`, `bh_mass_<s>` for s = 72…78 | M☉ | yes | inputs in notebook 12 (summaries, LSTM) |
| `stellar_mass_in_rad_<s>`, `gas_mass_in_rad_<s>` | M☉, within twice the stellar half-mass radius | yes | central gas, notebook 12 |
| `sfr_<s>`, `sfr_in_rad_<s>`, `bh_accretion_<s>` | M☉/yr | yes | inputs in notebook 12 |
| `mergers_NumMergersLastGyr`, `mergers_NumMajorMergersLastGyr`, `mergers_NumMinorMergersLastGyr`, `mergers_NumMergersLast2Gyr`, `mergers_NumMajorMergersLast2Gyr` | counts (`MergerHistory` catalogue at 78) | yes | the 5 merger counts of notebook 12 |
| `mergers_SnapNumLastMajorMerger` | snapshot number, −1 = never | yes | notebook 12 |
| `status_91`, `subfind_id_91` | ok / merged / not_in_tree / skipped; ID at 91 (−1 if none) | no | longer target, notebook 12 |
| `stellar_mass_91`, `gas_mass_91`, `sfr_91`, `sfr_in_rad_91`, `bh_mass_91`, `halo_m200c_91` | M☉, M☉/yr | no | target at snapshot 91 only |

## Black-hole energy, environment and path 79–84 (Lab 04, `src/tng_lab04.py`)

| Columns | Unit | Known at 78? | Role |
|---|---|---|---|
| `bh_cumegyinjection_rm`, `bh_cumegyinjection_qm` | `BH_CumEgyInjection_RM` / `_QM`, summed over the galaxy's black holes; **TNG code units, not converted** ((10¹⁰ M☉/h)(ckpc/h)² / (0.978 Gyr/h)²) | yes | inputs (only through their log, `src/features.py`) |
| `bh_cummassgrowth_rm`, `bh_cummassgrowth_qm` | `BH_CumMassGrowth_RM` / `_QM`, summed; TNG code units (10¹⁰ M☉/h), not converted | yes | not used by the models |
| `env_host_distance_r200` | distance to the centre of the host group, in units of its R200 (0 for centrals) | yes | input (capped at 5) |
| `env_neighbours_within_1000`, `env_neighbours_within_2000` | number of other galaxies with M★ ≥ 10⁹ M☉ within 1000 and 2000 ckpc/h (comoving, periodic) | yes | inputs (as log(1 + n)) |
| `env_massive_neighbour_dist` | distance to the nearest other galaxy with M★ ≥ 10^10.5 M☉, ckpc/h (comoving) | yes | input (log) |
| `status_path` | ok / merged / not_in_tree / skipped_target_snapshot (same counts as the main table) | no | check |
| `stellar_mass_<s>`, `gas_mass_<s>`, `gas_mass_in_rad_<s>`, `bh_mass_<s>`, `halo_m200c_<s>` for s = 79…84 | M☉ | **no** | explanation only (notebooks 13, 16) |
| `sfr_<s>`, `bh_accretion_<s>` | M☉/yr | **no** | explanation only; first dip below the sSFR threshold (notebook 16) |
| `is_central_<s>` | 0/1 | **no** | explanation only |
| `n_merging_<s>`, `merger_mass_ratio_<s>` | number of galaxies merging in at step s; stellar mass of the largest one divided by ours (0 = no merger) | **no** | explanation only |

The 8 model inputs built from the first block are listed in `src/features.py` (`BLACK_HOLE_ENERGY`, `ENVIRONMENT`), with fixed floors for the logs of the energies.

## The earlier period, 72 → 78 (Lab 05, `src/tng_lab05.py`)

The same selection rules applied at snapshot 72 (16,565 galaxies), each followed to snapshot 78 with the code of Lab 02. Used only to score the frozen final model (notebook 17).

| Columns | Meaning |
|---|---|
| `initial_subfind_id` … `halo_mass_m200c`, `tracking_status`, `tracking_steps`, `descendant_subfind_id`, `future_*` | as in the main table, with snapshot 72 in the role of 78 and 78 in the role of 84 (`initial_snapshot` = 72, `target_snapshot` = 78). Here `initial_subfind_id` is the ID at snapshot 72. |
| `bh_cumegyinjection_*`, `bh_cummassgrowth_*`, `env_*` | as in Lab 04, measured at snapshot 72 (same units) |
| `future_ssfr`, `quenched` | sSFR at 78 and the target (sSFR < 10⁻¹¹ yr⁻¹ at 78) |
| `log_mass` … `no_black_hole`, `log_kinetic_energy` … `log_massive_neighbour_dist` | the 17 inputs of the final model at snapshot 72, with the formulas of notebook 01 and `src/features.py` |

Tracking statuses: ok 16,186, merged 354, not_in_tree 15, skipped_target_snapshot 10; 942 of the 16,186 ok galaxies (5.8 %) are quenched at 78.
