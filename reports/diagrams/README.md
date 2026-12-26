# Project diagrams

Schematic figures of the project, for the report (TikZ, in English) and an overview page in French.

| File | What it shows |
|---|---|
| `d1_pipeline` | From IllustrisTNG100-1 (MPCDF) through the TNG Lab and the CSV tables to the Nuvolos notebooks 00-19, the frozen model, the test set, the report and the game |
| `d2_data_target` | Inputs at snapshot 78, label at snapshot 84 (1.02 Gyr later), the earlier period used in notebook 17, and the sample selection (4,605,119 → 15,915 → 1,005 quench) |
| `d3_split_cv` | Train/test split grouped by halo (12,732 / 3,183) and the nested cross-validation (5 outer parts, 3 inner parts) |
| `d4_model_path` | Baselines → course model families → new inputs → final HGB + MLP average (AP 0.745 ± 0.035) → explanations |
| `d5_black_hole_question` | Where the answer to "why does the black hole not help more?" comes from |
| `overview_fr.html` | One-page overview in French, for the oral presentation |

Each `d*.tex` holds only a `tikzpicture`. `diagrams_preamble.tex` loads TikZ and defines the colours (those of the notebook 19 figures) and the styles.
The diagrams stay readable in black and white: the final model has a thick border and held-out data a dashed one.

Numbers come from the notebooks, `reports/tables/` and `reports/final_model.json`. The SHAP shares in `d4` and `d5` (71 / 17 / 12 %) are the family sums of `tab15_shap_importance.csv` divided by their total.

## Rebuild the PDF and PNG files

```bash
python reports/diagrams/build_diagrams.py            # all diagrams
python reports/diagrams/build_diagrams.py d1_pipeline
```

Needs `pdflatex` (packages tikz, standalone, newtx) and `pdftoppm`.

## Use in the report (Overleaf)

Either include the PDF:

```latex
\includegraphics[width=\textwidth]{diagrams/d1_pipeline.pdf}
```

or compile the TikZ in the report, with `\input{diagrams/diagrams_preamble}` once in the preamble and, in the figure,

```latex
\resizebox{\textwidth}{!}{\input{diagrams/d1_pipeline}}
```
