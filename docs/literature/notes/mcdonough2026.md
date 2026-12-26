# McDonough, Iyengar, Brew-Smith, Bluck & Piotrowska (2026) — Understanding the regulation of star formation within TNG100 galaxies on kpc-scales using machine learning I: Global versus local

Preprint, arXiv:2604.15182v1 (16 Apr 2026), "submitted to Astronomy & Computing". **Not peer-reviewed yet** (no DOI in Crossref, checked 2 Nov 2026).
**Reading status: partial.** Read pages 1–11 (introduction, data, pre-processing, methods, classification results), 14–17 (discussion 5.1–5.2) and 22–23 (summary) on 2 Nov 2026. Not yet read: regression results and PCA (pp. 11–14), satellite discussion (pp. 17–22), appendices.

*Bibliographic correction:* the full title contains "on kpc-scales" and the subtitle "Global versus local".

## 1. Research question
Which global (galaxy-level) and local (radial-bin) properties best predict whether **regions** of TNG100 galaxies are quenched, and what drives their SFR surface density (p. 1, 3–4)?

## 2. Data
TNG100-1, z = 0 only. 6,189 galaxies with ≥ 1000 star particles (≈ 10⁹ M☉), split at M★ = 2×10¹⁰ M☉ into high/low-mass centrals and satellites (p. 4). Particles mapped to 0.5 h⁻¹ kpc "spaxels", averaged into 1.5-kpc annuli → ~63,000 bins (p. 5). Features: M_BH, M★, M_halo (FoF total), δ₅ (5th-nearest-neighbour over-density), r/R_e, Σ★ (p. 4, 9).

## 3. Methodology
- Region SFR averaged over 20 Myr (or 100 Myr); zero-SFR spaxels set to sSFR = 10⁻¹² yr⁻¹ with 0.1-dex scatter (p. 5).
- Quenched bin: offset from the resolved main sequence ΔΣ_SFR < −2.4 dex (p. 5).
- **M_BH = 0:** only 8 centrals and 99 satellites (5 high-mass) have no black hole; explained by **seeding rules** (satellites that never crossed the seeding halo mass before infall), and kept as 0 (p. 5–6). This contrasts with Goubert et al. (2024), who attribute M_BH = 0 to SubFind/SubLink artefacts and impute values.

## 4. Machine learning
- scikit-learn `RandomForestClassifier/Regressor` and `XGBClassifier/Regressor` (p. 6–8).
- **Train/test split by galaxy ID (50/50)** so that bins of the same galaxy are never in both sets (p. 6) — a group-aware split.
- 10 independent runs with different seeds; hyperparameters chosen by `RandomizedSearchCV` (RF, XGB classification) or `GridSearchCV` (XGB regression) on the training set; coarse grid tuned so that train − test AUC ≤ 0.03 (p. 6–7).
- RF: `max_features=None`, `class_weight="balanced"`, `min_samples_leaf` 100–700 (Table 2). XGB: depth 1–3, learning rate 0.003–0.05, L1/L2 regularisation (Table 3).
- Importance: RF Gini decrease; XGB split count ("weight"), gain gave similar results (p. 8).
- AUC (test) ≈ 0.74–0.82 (Fig. 1).
- **Code public:** github.com/bryannemcd/tng_quenching_ml, archived on Zenodo (Iyengar et al. 2026); spaxel data on Zenodo (McDonough et al. 2025a) (p. 4).

## 5. Findings
- Centrals: M_BH dominates (RF 75 ± 2 %, XGB 51 ± 2 %) (p. 9).
- Low-mass satellites: halo mass dominates (RF 92 ± 3 %); XGB gives M_BH 34 ± 4 % (p. 10).
- RF and XGB agree on the top feature, but **XGB spreads importance across correlated features** and has larger run-to-run variance for secondary features; authors consider RF more reliable for identifying the primary driver among correlated features (p. 15–16).
- Importance is **relative to the feature set**; missing features inflate correlated ones (p. 16).
- Quenching is global, star formation is local (Σ★ drives Σ_SFR) (p. 22–23).

## 6. Limitations
Preprint; z = 0 state, not forward prediction; region-level samples (correlated within galaxies, handled by the split); impurity-based importances; arbitrary threshold choices for bins.

## 7. Relevance to our Capstone
- Clear precedent for **grouped train/test splitting** in TNG ML to avoid leakage between related samples (they group by galaxy; we group by host halo).
- Warns that importance rankings depend on algorithm and feature set; supports our plan to **answer sub-question B with nested-model performance** rather than raw importances, and to report importance uncertainty across runs.
- Gives a second view on **M_BH = 0** in TNG (seeding, not artefact) — we must document zero counts by central/satellite and mass, and test both treatments.
- XGBoost is not taught in the course; gradient boosting could be a justified extra only if trees/forests leave structure; not planned.

## 8. Methods worth investigating
Group-aware split; multiple seeds with importance variance; hyperparameter search inside the training set only; comparing two ensemble methods on the same features as a robustness check.

## 9. Differences from our project
Spatially resolved bins at z = 0; no time evolution; mixes local and global features. We work at galaxy level and predict a future state.

## 10. Key locations
Sample p. 4; quenched-bin definition p. 5; M_BH = 0 p. 5–6; split by galaxy ID p. 6; hyperparameters Tables 2–3 p. 7; results Fig. 1 p. 10; RF vs XGB discussion p. 15–16; summary p. 22–23.
