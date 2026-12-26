# Reproducibility

Goal: anyone can clone the repository, follow the README and get the figures and tables of the paper, without a TNG account.

## 1. Who runs what

| Step | Where | Input | Output | Can be rerun in Nuvolos? |
|---|---|---|---|---|
| Extraction (Labs 01 to 05) | TNG JupyterLab | TNG100-1 files, read-only | `data/raw/*.csv` and metadata | No, it needs the 443 GB merger tree. The code, the saved output and a record of the machine are in the repository (Requirement 4.25). Anyone with a free TNG account can ask for access and rerun it. |
| Figure 1 of the paper | TNG JupyterLab | particle data | `reports/figures/fig01_fastest_shutdown_gas.png` | No, same reason. |
| Notebooks 00 to 17, 19 to 21 | Nuvolos | `data/raw/*.csv` | `data/processed/`, `models/`, `reports/` | Yes. |
| Notebook 18 | Nuvolos | the final model and the test set | `reports/tables/tab18_test_set.csv` | It was run once. `tab18_scored.marker` stops a second run; delete it in a copy to redo the score. |

No model is trained in the TNG JupyterLab. The final model file is not in git: notebook 14 trains it again.

## 2. Order

1. Install `requirements.txt`, then `requirements-extra.txt`.
2. `python -m pytest -q`
3. `python run_all.py --only 00 01 02 03 04 05 06 07 08 09 10 11 12 13 14 15 16 17 19 20 21`

The numeric order matters: each notebook loads what the earlier ones saved. Notebook 14 must run before 15, 17 and 18, because it writes the model file they load. For a quick check with `requirements.txt` only, run 00, 01, 02, 03, 19 and 21.

## 3. Same result every time

- One seed (`modelling.random_seed` in `config/project_config.json`) for the splits and the models.
- The train/test split is saved in the column `set` of `data/processed/galaxies_prepared.csv`. Notebook 18 rebuilds it and checks that it is the same.
- All paths are relative to the project folder.
- Notebook 00 compares the SHA-256 of the main table with its metadata.
- Package versions are pinned to those of Nuvolos.

Very small differences are possible on another machine, because neural networks depend on the processor and the library versions.

## 4. Environments

| | TNG JupyterLab | Nuvolos |
|---|---|---|
| Python | 3.11.4 | 3.12.12 |
| numpy / pandas | 1.24.3 / 2.0.3 | 2.3.5 / 2.3.3 |
| scikit-learn | not used | 1.8.0 |
| h5py | 3.9.0 | not needed |
| CPU / memory | 2 / 10 GiB | 1 / 4 GB |

## 5. Clean repository (Requirement 4.12)

`.gitignore` leaves out caches, checkpoints, virtual environments, editor settings, model files, raw TNG files and anything that looks like a key. The TNG API key lives only in an environment variable.

## 6. Checks

| Where | What | Result |
|---|---|---|
| TNG JupyterLab | 14 known galaxy pairs, `python -m src.tng_extraction --validate` | 14 of 14 |
| TNG JupyterLab | Full extraction of the main table | 16,252 galaxies in 931 s |
| Nuvolos | Notebooks 00 to 17 and 19 to 21, each in a fresh kernel | all ran without error, 122 minutes in total |
| Nuvolos | All notebooks: cells executed in order, no error saved | checked |

## 7. Test from the repository alone

The repository was cloned into empty folders on a Windows PC, with a new Python 3.12 environment, following the README and without a TNG key.

| Check | Result |
|---|---|
| `python -m pytest -q` | 57 tests passed |
| Notebooks 00 to 17 and 19 to 21 | all 21 ran without error |
| Final model, black hole tests, SHAP, other period, feature groups | same results as in the paper |
| Model comparison, 30 models | 24 have the same average precision to 4 decimals |

The other six are networks and models that depend on the machine:

| Notebook | Model | In the repository | In the test |
|---|---|---|---|
| 08 | AdaBoost | 0.6992 | 0.6990 |
| 09 | PyTorch network | 0.6987 | 0.7014 |
| 09 | Keras network | 0.7028 | 0.7014 |
| 11 | Sparse Gaussian process, all galaxies | 0.7182 | 0.7178 |
| 11 | Deep kernel Gaussian process | 0.6874 | 0.6968 |
| 12 | Transformer on snapshots 72 to 78 | 0.6661 | 0.6727 |

None of them is used in the final model.
