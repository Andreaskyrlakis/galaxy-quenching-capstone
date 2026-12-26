# Project status

Forecasting which star-forming galaxies of TNG100-1 quench between snapshots 78 and 84, and whether black hole properties help. Course project, Advanced Data Analytics, HEC Lausanne, autumn 2026.

## Where things stand

| Area | State |
|---|---|
| Data | Four tables extracted in the TNG JupyterLab and saved in `data/raw/`, each with its metadata and SHA-256. The main table has 16,252 galaxies; 15,915 have a clear descendant and 1,005 of them (6.3%) are quenched at snapshot 84. |
| Notebooks 00 to 17, 19 to 21 | Run in Nuvolos in a fresh kernel, no errors. Times are in `reports/run_all_log.json`. |
| Notebook 18 | The final model was scored once on the test set. It is not run again. |
| Final model | Average of gradient boosting and a neural network, 17 inputs. Described in `reports/final_model.json`. |
| Figures and tables | Made by notebook 20 from the saved results. Figure 1 is drawn in the TNG JupyterLab because it needs the particle data. |
| Paper | Written in the SIAM article style. |

## Main results

| Result | Value | Where |
|---|---|---|
| Average precision on the test set (3,183 galaxies, 201 quenched) | 0.701, 95% interval 0.616 to 0.769 | notebook 18 |
| Average precision in nested cross-validation (12,732 galaxies) | 0.745 ± 0.035 | notebook 14 |
| Random guessing | 0.063 | notebook 03 |
| Gain from the seven black hole inputs of the final model | 0.022, better in 14 of 15 paired tests | `reports/tables/tab14_black_hole_tests.csv` |
| Earlier period, snapshots 72 to 78 (16,186 galaxies) | 0.731, where chance is 0.058 | notebook 17 |

`reports/final_model.json` was written by notebook 14 before the test, so it still says that the final model was not scored. Notebook 18 holds the result.

## Known limits

- The test set was used once before the end: notebook 05 scored an early random forest on it, with and without the black hole inputs. Nothing was tuned or chosen on that result.
- The cross-validation score is slightly optimistic, because the inputs and the average of two models were chosen on the same parts.
- One simulation, one main time window. The result says nothing direct about real galaxies.
- TNG does not state a licence for tables derived from its data (see `data/README.md`).

## Where to find things

- Question, inputs, models and checks: `docs/research_plan.md`
- Choices and their reasons: `docs/decision_log.md`
- Columns and units: `docs/data_dictionary.md`
- How galaxies are followed between snapshots: `docs/extraction_strategy.md`
- How to rerun everything: `README.md` and `docs/reproducibility_plan.md`
- Papers: `docs/literature/`
- Tools used: `docs/ai_and_code_attribution.md`
