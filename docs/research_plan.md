# Research plan

What I set out to test, and what I did in the end. The results are in the paper and in notebook 21.

## 1. Question and hypotheses

Can machine learning predict which star-forming galaxies at snapshot 78 (z = 0.30) are quenched at snapshot 84 (z = 0.20), 1.02 billion years later? And do black hole properties improve the forecast?

- H1. Quenching one billion years ahead can be predicted better than chance.
- H2. Black hole properties improve the prediction once the other properties of the galaxy are known.
- H3. As in the published studies, black hole mass is the most useful single property.

Finding no improvement would also have been a valid result (Requirement 7.3). A better forecast shows an association; it does not prove a cause.

## 2. Sample and target

- One row is one galaxy (subhalo) of TNG100-1 at snapshot 78.
- Selection: `SubhaloFlag == 1`, stellar mass of at least 10⁹ M☉, at least 100 star particles, and sSFR of at least 10⁻¹¹ per year, so that the galaxy can still quench. 20,133 galaxies pass the first three cuts and 16,252 pass all four.
- Each galaxy is followed through the SubLink merger tree (see `extraction_strategy.md`). I keep the 15,915 with a clear descendant and leave out 307 merged, 19 missing from the tree and 11 that skip snapshot 84.
- Target: quenched if the sSFR of the descendant at snapshot 84 is below 10⁻¹¹ per year. This is the case for 1,005 galaxies (6.3%).

At 10⁹ M☉ the threshold corresponds to about 10⁻² M☉ per year, close to the smallest star formation rate that TNG100 resolves. For the smallest galaxies, "quenched" can therefore mean "below the resolution". Notebook 06 checks other thresholds and a higher mass cut.

## 3. Inputs, all measured at snapshot 78

| Group | Inputs |
|---|---|
| Base (9) | stellar mass, sSFR, gas fraction, size, halo mass, black hole mass, black hole growth, no black hole (flag), central or satellite |
| Black hole energy (4) | energy injected in the wind (kinetic) mode, energy injected in the thermal mode, wind mode on, share of the wind mode |
| Environment (4) | distance to the centre of the host halo, neighbours within two radii, distance to the nearest massive neighbour |

The past of each galaxy (snapshots 72 to 78), the central gas and the mergers were also tested in notebook 12. They did not help boosting or the network, so they are not in the final model.

Never used as inputs: anything measured after snapshot 78, the tracking status, identifiers and positions.

## 4. Models

| Family | Notebook |
|---|---|
| Majority class, logistic regression | 03 |
| Decision tree, random forest, k nearest neighbours | 04 |
| Regularised logistic regression, naive Bayes | 07 |
| Bagging, AdaBoost, gradient boosting, voting | 08 |
| Neural networks (scikit-learn, PyTorch, Keras) | 09 |
| PCA, k-means, Gaussian mixtures | 10 |
| Gaussian processes, active learning | 11 |
| LSTM and Transformer on the past of the galaxies | 12 |
| Final model: average of gradient boosting and a network, tuned with Optuna | 14 |
| Kaplan-Meier curves and Cox model | 16 |

## 5. Validation

- Split of 80% training and 20% test galaxies, grouped by halo and stratified by the target. Galaxies of the same halo share an environment, so they always stay on the same side.
- Settings and inputs chosen by cross-validation on the training galaxies, with the same grouping. Nested cross-validation for the main scores.
- Score: average precision, because only 6.3% of the galaxies quench and accuracy would reward a model that never predicts quenching. The Brier score and calibration curves check the probabilities.
- Models compared on the same parts, with a *t*-test corrected for repeated cross-validation.
- The final model is scored once on the test set (notebook 18). Notebook 05 had used the test set once before, for an early random forest; nothing was chosen on that result.

## 6. How each hypothesis is tested

| Hypothesis | Test | Notebooks |
|---|---|---|
| H1 | Model scores against chance, then the test set | 03 to 14, 18 |
| H2 | The same model with and without the black hole inputs, on the same parts | 05, 06, 13, 14 |
| H3 | The published analysis redone, then moved to my setting one change at a time | 19 |

Further checks: other thresholds, star formation in the centre only and a higher mass cut (06), an earlier period (17), a model with only the 10 most useful inputs.

## 7. Planned but not done

- Holding out one region of the simulation box at a time.
- Including merged galaxies as a separate check.
- Defining quenching by the distance to the main sequence, or with star formation averaged over time.

## 8. Main limits

1. Resolution: a star formation rate of zero in a small galaxy can mean "too small to be resolved".
2. A galaxy just above the threshold can cross it because of a short fluctuation.
3. Inputs such as stellar mass, halo mass and black hole mass move together, so importance scores split the credit between them.
4. One simulation and one physical model of black holes. Nothing was tested on real galaxies.
