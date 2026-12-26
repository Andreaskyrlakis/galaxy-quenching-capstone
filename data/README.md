# Data

## What is here

| File | Content | Rows × columns | Produced by | Run time in the Lab |
|---|---|---|---|---|
| `raw/tng100_quenching_78_84.csv` | Main table: each star-forming galaxy at snapshot 78, followed to its descendant at snapshot 84 | 16,252 × 24 | `src/tng_extraction.py --full` (Lab 02) | 931 s |
| `raw/tng100_history_72_91.csv` | History 72 → 78, merger counts at 78, the same galaxy at snapshot 91 | 16,252 × 79 | `src/tng_history.py --full` (Lab 03) | 1,591 s |
| `raw/tng100_lab04_energy_environment_path.csv` | Black-hole energy and environment at 78, path 79 → 84 | 16,252 × 70 | `src/tng_lab04.py --full` (Lab 04) | 2,031 s |
| `raw/tng100_lab05_72_78.csv` | The same task one period earlier: galaxies at 72, outcome at 78 | 16,565 × 50 | `src/tng_lab05.py --full` (Lab 05) | 857 s |
| `raw/*_metadata.json` | For each CSV: run time, counts (cut-flow, tracking statuses) and the SHA-256 of the CSV; the main and Lab 05 files also record the selection and package versions | — | same | — |
| `processed/galaxies_prepared.csv` | The 15,915 galaxies with tracking status `ok`, the target, the derived inputs and the train/test split by halo | 15,915 × 35 | notebook 01 | — |
| `game/`, `physics/` | Small tables read by `src/game_assets.py` (galaxy game) and `src/physics_figures.py` (physics figures); not used by the models | — | — | — |

Every column and its unit is described in `docs/data_dictionary.md`. The SHA-256 of each CSV matches its metadata file; notebook 00 checks the main table again in Nuvolos.

## Source

- **Simulation:** IllustrisTNG, TNG100-1 (box of 75 cMpc/h, Planck 2015 cosmology, h = 0.6774).
- **Files read:** group catalogs `output/groups_078/`, `output/groups_084/` (Subfind subhalos and FoF groups); `postprocessing/offsets/offsets_078.hdf5` (row of each subhalo in the tree); `postprocessing/trees/SubLink/tree_extended.hdf5` (merger tree, single file, 468,603,252 rows, 443 GB).
- **Where:** TNG JupyterLab at MPCDF, path `/home/tnguser/sims.TNG/TNG100-1/`, read-only.
- **Documentation:** https://www.tng-project.org/data/docs/specifications/ (fields and units), https://www.tng-project.org/data/docs/scripts/ (`illustris_python`).

## Licence and redistribution

The TNG data are described as publicly available after free registration. Neither the data page nor the background page states a licence or rules for redistributing derived data. The Lab's own README asks users not to copy or move the simulation files.

What this project does:
- It **never** copies or commits raw TNG files (`*.hdf5` is in `.gitignore`).
- It commits only the four small derived tables above (selected catalogue values for about 16,000 galaxies), with the code that rebuilds them and the citations below.
- TNG states no licence for derived data, so these tables carry no licence of their own. They are small extracts of catalogue values and the source is cited below. Anyone who wants the original data should get it from the TNG website, with the steps under *Rebuild the tables* (Requirement 4.15).

Required citations (TNG background page): Nelson et al. 2019a (data release); Pillepich et al. 2018b; Springel et al. 2018; Nelson et al. 2018a; Naiman et al. 2018; Marinacci et al. 2018; methods: Weinberger et al. 2017, Pillepich et al. 2018a. SubLink: Rodriguez-Gomez et al. 2015.

## Rebuild the tables

1. Register at https://www.tng-project.org/users/register/ and request TNG JupyterLab access (academic users; approval is manual).
2. In the Lab, put this repository in `/home/tnguser/capstone/` (upload or `git clone`; whether the Lab can reach GitHub has not been checked).
3. From that folder, in a terminal: `python -m src.tng_extraction --validate` (must report 14/14), then `python -m src.tng_extraction --full`. Then the other tables: `python -m src.tng_history --full`, `python -m src.tng_lab04 --full` and `python -m src.tng_lab05 --full` (each also has a `--pilot` mode on 200 galaxies that writes nothing). Do not replace the Lab's `PYTHONPATH`: `illustris_python` is found through it. The full runs take 14 to 34 minutes each; start them with `nohup ... &`, because the Lab stops idle notebooks, and the batches let a stopped run continue.
4. Download each CSV and its metadata file to `data/raw/`; compare the SHA-256 with the metadata.

Without Lab access, the same descendants can in principle be obtained through the public web API (one request per galaxy, about 4 s each, so about 18 hours for 16,000 galaxies, measured on 14 galaxies). That path is documented as a fallback but is not implemented.
