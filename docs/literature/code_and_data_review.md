# Public code and datasets reviewed

Checked 2026-11-02 through the GitHub REST API (metadata and file trees) and by downloading only small text files (README, licence, selected `.py` and `.ipynb`) into a scratch folder outside the repository. **Nothing was cloned and no code was copied into this project.**

## 1. Repositories

| Repository | Licence (GitHub field / file) | Size | Commit inspected | What it contains | Useful for us | Reuse status |
|---|---|---|---|---|---|---|
| illustristng/illustris_python | BSD-2-Clause text in `LICENSE.md` (GitHub: NOASSERTION) | 0.1 MB | 310a5c0e30 | Official readers: `groupcat`, `snapshot`, `sublink`, `lhalotree` | **Primary reference.** `sublink.loadTree` reads rows `RowNum … RowNum + (LastProgenitorID − SubhaloID)`; `onlyMDB` reads the contiguous block from the root descendant to the subhalo (rowStart = RowNum − (SubhaloID − RootDescendantID) + 1); `numMergers` locates rows by `index + (ID − rootID)`. Confirms our row-arithmetic convention and the documented `onlyMDB` behaviour. `treePath` expects 20 `tree_extended.N` chunks; our code reads the single-file `tree_extended.hdf5` present in the Lab. | Used as a library in the Lab (no attribution needed). No code copied. |
| bryannemcd/TNG_workshop | none stated | 63 MB (incl. 54 MB `galcat.npy`, 8.8 MB slides) | 5282859a0f | 3 notebooks (API access; main sequence from catalogues; scale factor → redshift/lookback time, time-averaged SFR from particles); `iapi_TNG.py` with an API-key placeholder | Teaching material on units and API | Not reusable without licence; ideas only. Not cloned (large binary). |
| pathakde/Pathak_2021 | GPL-3.0 (GitHub); the paper says GPL-2.0 | 7.4 MB | 07e0154023 | `Data_Acquisition.ipynb` (API requests; follows `sublink_descendant` links one snapshot at a time), `simulation_data/` module, committed derived HDF5 files | Example of committing small derived TNG files plus an acquisition notebook. Their descendant walk does not stop at the target snapshot and does not flag mergers; API key stored in a source file | Copyleft: do not copy code. |
| jamesmlane/tng-dfs | GPL-3.0 | 1.0 MB | 9646066f11 | Numbered notebooks + `src/tng_dfs` package; `1_parse_sublink_trees.ipynb` uses a project `SublinkTree` class on full per-galaxy tree files to find major mergers (mass ratio at maximum stellar mass, 1:20) | Good example of numbered-notebook organisation and config file | Copyleft: ideas only. |
| tsfraser/FraserTojeiroChittendenPaper | none | 66 MB (22 MB notebook) | d2264dc287 | `get_SFHs_TNG-LIN.ipynb` (API cutouts → SFH and metallicity histories), `PaperNotebook.ipynb`, HDF5 outputs | Shows the API-cutout route is heavy | No licence → not reusable. **The public notebook contains a hard-coded API key** (not reproduced here): a reminder of why our key stays in an environment variable. |
| farhantasy/CosmicWeb-Galaxies | MIT | 114 MB | 3e6c638f88 | TNG100 galaxy catalogues (text) for snapshots **21, 25, 33, 50, 67, 99** with SubfindID, M200c, M★, M_gas, M_BH, SFR, SFRinRad, BHMdot, positions, cosmic-web distances; README with column definitions | Could cross-check unit conversions at snapshot 67 or 99 (not our snapshots). No snapshot 78/84; no descendant links | MIT data; download only if a check is needed (≥ 17 MB per file). |
| wx-ys/AnastrisTNG | MIT (bundles a copy of illustris_python, BSD) | 6.3 MB | 27b1795cdd | Analysis package on top of pynbody: merger-tree helpers, profiles, particle tracing | Heavy dependency (pynbody, numba); does not simplify our catalogue-level extraction | Not adopted. |
| bryannemcd/tng_quenching_ml (found via McDonough et al. 2026) | Apache-2.0 | 18 MB | 6abac0aa7c | RF and XGBoost notebooks per population, parquet inputs, CSV outputs, figure notebooks mapped to paper figures | Example of figure-to-notebook mapping in README; class_weight and grouped split in practice | Permissive; ideas only so far. |

## 2. Datasets

| Dataset | Source | Format / size | Snapshots | Features | IDs / cross-snapshot | Quenching label | Licence | Fit with our question |
|---|---|---|---|---|---|---|---|---|
| TNG Star Formation Rates supplementary catalogue | TNG project (Donnari et al. 2019; Pillepich et al. 2019) | HDF5 per snapshot (size not checked) | all snapshots | SFR averaged over 10, 50, 100, 200, 1000 Myr in apertures 5 pkpc, 2 R½, 30 pkpc, all bound stars | `SubfindID` per snapshot | none (rates only) | TNG terms; cite the two papers | **Strong candidate for a robustness target** (less noisy SFR). Presence in the Lab not yet checked. |
| TNG Nearest Neighbors, Cosmic Web Distances, Merger History, Stellar Assembly catalogues | TNG project | HDF5 | per snapshot (not checked for 78) | environment, merger statistics | `SubfindID` | none | TNG terms | Optional features; future-looking fields (e.g. next merger) must be excluded. |
| CosmicWeb-Galaxies (Hasan et al. 2024, ApJ) | GitHub | text, ~17 MB per snapshot | 21, 25, 33, 50, 67, 99 | see above | SubfindID per snapshot only | none | MIT | Verification of conversions only. |
| tng_quenching_ml data | GitHub / Zenodo 10.5281/zenodo.15476126 | parquet (annuli), 2.2 GB spaxels on Zenodo | z = 0 only | resolved bins + global M_BH, M★, M_halo, δ₅ | galaxy IDs at z = 0 | resolved quenched flag | Apache-2.0 / CC-BY-4.0 | Not compatible (z = 0, region level). |
| Pathak 2021 derived files | GitHub / Zenodo 10.5281/zenodo.5093727 | HDF5, < 0.1 MB | z = 2, 3, 1.5 | ids, population properties | ids linked across 3 snapshots | young/old quiescent | GPL-3.0 | Not compatible (z = 2). |
| Zenodo search (6 queries) | zenodo.org API | — | — | — | — | — | — | No compact galaxy-level quenching table for TNG100 at z ≈ 0.2–0.3 found. Closest: "Galaxy Infall Times… TNG300 and TNG-Cluster" (2.7 GB), CAESAR catalogues for TNG100/EAGLE (18 GB). |
| Kaggle (web search) | — | — | — | — | — | — | — | No TNG100 galaxy-level dataset found in the search results. |

**Conclusion:** no public, compact, processed TNG100 table links snapshots 78 and 84 with a quenching label. Our own extraction remains necessary and is part of the project's originality. Public catalogues are useful only as optional features (TNG supplementary catalogues) or for unit cross-checks.

## 3. Lessons for our code (ideas, not copies)

1. Keep the API key out of code: two of the inspected repositories store it in source files.
2. Map every paper figure to the notebook that makes it in the README (tng_quenching_ml does this).
3. Commit small derived data with an acquisition notebook (Pathak precedent) — subject to the TNG redistribution question in `data/README.md`.
4. Prefer the single-file `tree_extended.hdf5` + offsets in the Lab: the official helper reads per-chunk files and, with `onlyMDB`, whole descendant blocks.
