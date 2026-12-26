# Bluck, Piotrowska & Maiolino (2023) — The fundamental signature of star formation quenching from AGN feedback: a critical dependence of quiescence on supermassive black hole mass, not accretion rate

ApJ 944, 108. DOI 10.3847/1538-4357/acac7c. Read: arXiv:2301.03677v1 (accepted version, 26 pp.).
**Reading status: full text read** (pp. 1–14 main text, appendix A pp. 17–18; appendix figure pages and reference list skimmed), 2 Nov 2026. Page numbers refer to the arXiv PDF.

## 1. Research question
Which galaxy and environment parameters best predict whether a **central** galaxy is quenched, from z = 2 to z = 0, in EAGLE, Illustris and TNG100-1; and can a photometric proxy for M_BH be tested in SDSS and CANDELS (p. 1–2)?

## 2. Data
Snapshots at z = 0, 0.5, 1, 1.5, 2. TNG fields: `SubhaloSFR`, `SubhaloMassStar` (stellar mass), `SubhaloBHMass`, `SubhaloBHMdot`, `SubhaloHalfmassRad`, `Group_M_Crit200`, `Group_R_Crit200`, positions and IDs (p. 3). Centrals = most massive galaxy of each FoF halo; 9 < log M★ < 12, M_halo > 10¹¹ M☉ (p. 3).

## 3. Methodology
- **Quenched: sSFR < sSFR_peak(z) − 1 dex**, where sSFR_peak is the mode of the sSFR distribution at that redshift; SFR = 0 counts as quenched (eq. 1, p. 5–6). No mass dependence in the threshold, argued to matter little; alternatives (ΔSFR from the main sequence, other thresholds, excluding green valley) "completely stable" (p. 6).
- Each snapshot classified independently (no tracking of individual galaxies).
- Stellar potential proxy φ★ = M★/R_h, argued to scale with M_BH (eq. 4–6, p. 10–11).
- Area statistics (quenched fraction vs one variable split by percentiles of another) as a cross-check (appendix A.1, p. 17).

## 4. Machine learning
- scikit-learn Random Forest, Gini impurity; features **median-subtracted and divided by the IQR**; **balanced 50/50** classes; 50 % of data held out for testing; **25 independent runs**, median importance ± standard deviation; overfitting guard **ΔAUC(train − test) < 0.02** (p. 7).
- Example trees in appendix A.2: M_BH is the first split.
- Observational AUC: SDSS 0.91/0.90, CANDELS 0.85/0.83 (train/test, Fig. 4, p. 13).

## 5. Findings
- M_BH is the most important parameter in every simulation at every redshift; no other parameter reaches beyond ~1/4 of its importance (p. 8). BH-related parameters ≈ 94 % of importance in TNG (Fig. 2 inset).
- Ṁ_BH has essentially no importance; in EAGLE at z = 0 it ranks second but **anti-correlates** with quenching (footnote 8, p. 8).
- In TNG the quenched fraction rises almost as a **step function** of M_BH, much sharper than in EAGLE/Illustris (appendix A.1, p. 17).
- Without M_BH, φ★ = M★/R_h is the best predictor in simulations and observations (Fig. 3–4, p. 11–13).

## 6. Limitations
Causal language ("isolate causality") rests on RF importance controlling for other variables, which is an interpretation, not a causal design. Balanced classes; snapshot classification; centrals only; feature sets small. The step-function behaviour of TNG may be specific to its kinetic-mode switch.

## 7. Relevance to our Capstone
- Our feature list should include **R_h**, so that φ★ = M★/R_h can be formed; Bluck et al. show it is the strongest M_BH proxy. This gives a clean Experiment-B design: does M_BH add information **beyond φ★**?
- The step-like dependence on M_BH means a linear logistic term will be a poor description; a tree model or a piecewise/threshold term is justified.
- Robust-scaling (median/IQR) as preprocessing is a reasonable choice for skewed log features.
- Their quenched definition (1 dex below the sSFR mode) is a ready-made robustness alternative to a fixed 10⁻¹¹.

## 8. Methods worth investigating
Robust scaling; repeated runs with importance intervals; ΔAUC overfitting guard; area statistics as a visual check; φ★ feature.

## 9. Differences from our project
Classification of the *current* state of centrals at several epochs; no forward prediction and no satellites. Our target is a future state of currently star-forming galaxies.

## 10. Key locations
Data fields p. 3; quenched definition eq. 1 p. 5–6; RF set-up p. 7; main result Fig. 2 p. 8–9; φ★ eq. 4–6 p. 10–11; summary p. 14; step-function remark p. 17–18.
