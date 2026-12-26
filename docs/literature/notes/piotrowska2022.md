# Piotrowska, Bluck, Maiolino & Peng (2022) — On the quenching of star formation in observed and simulated central galaxies: evidence for the role of integrated AGN feedback

MNRAS 512(1), 1052–1090. DOI 10.1093/mnras/stab3673. Read: arXiv:2112.07672v1 (accepted version, 40 pp. incl. appendices).
**Reading status: partial.** Read pages 1–16 (introduction, data, sample, method, results 4.1–4.3 start) and 28–29 (summary) on 2 Nov 2026. Not yet read: sections 4.3.2–5 (partial correlations in detail, gas content, discussion, pp. 16–28) and appendices A–E. Page numbers refer to the arXiv PDF.

*Bibliographic correction:* the candidate list gave only the short title; the full title adds "evidence for the role of integrated AGN feedback", and there is a fourth author (Y. Peng). DOI is 10.1093/mnras/stab3673.

## 1. Research question
Which of M_BH, M_halo, M★ (and, in simulations, Ṁ_BH) best separates quenched from star-forming **central** galaxies at z = 0, in EAGLE, Illustris, TNG100-1 and SDSS (p. 1, 3)?

## 2. Data
z = 0 snapshot only (no time evolution). TNG100-1: 101,798 subhaloes with M★ > 0; sample 10⁹ < M★ < 10¹² M☉, M_halo > 10¹¹ M☉, **centrals only** → 11,623 TNG galaxies (p. 6). SDSS DR7: 230,636 centrals with M_BH from velocity-dispersion or bulge-mass calibrations (p. 6–7).

## 3. Methodology
- Quenched: log sSFR < −11 yr⁻¹; conclusions reported robust for thresholds between −10.5 and −11.5 (p. 6).
- Quenched fractions in 0.4-dex bins (Fig. 3); medians of sSFR vs each mass (Fig. 4); observation-like Gaussian noise added to simulated quantities to compare fairly (p. 12).
- Partial correlation coefficients (Spearman-based) and "quenching vectors" (p. 15–16, eq. 20–21).

## 4. Machine learning
- scikit-learn `RandomForestClassifier`, Gini criterion, 200 trees (text says 100 bootstrap samples in one place, `n_estimators = 200` in another, p. 8 and 10), `max_features` = None (main) or sqrt (appendix), `min_samples_leaf` tuned per dataset (TNG: 15) to maximise training AUC subject to **AUC_train − AUC_test ≤ 0.01** (p. 10, Table 1).
- **Balanced classes**: all quenched + equal random subset of star-forming; 50/50 train/test split; repeated **500 times**; importance = median with 5th–95th percentile bars (p. 9).
- Feature importance = mean decrease in Gini impurity; permutation importance checked to give the same conclusion (p. 9). A **uniform random feature** is added as a reference (p. 14).
- Metric: ROC-AUC. TNG test AUC ≈ 0.98 (Table 1, p. 9).
- Code: Docker images at hub.docker.com/u/jpiotrowska (p. 3) — not inspected.

## 5. Findings
- In all three simulations and in SDSS, M_BH dominates the RF importance for centrals; M★ and M_halo get little importance once M_BH is available (Fig. 5, p. 14).
- Ṁ_BH (instantaneous) has negligible importance compared with M_BH (Fig. 6, p. 15). At fixed M_BH, higher accretion goes with *higher* sSFR (co-fuelling) (p. 16). Interpretation: quenching tracks the **integrated** AGN energy (M_BH), not current activity.
- In TNG, quenched fraction reaches 0.5 at log M_BH ≈ 8.2, log M_halo ≈ 12.2, log M★ ≈ 10.6 (Table 3, p. 11); simulations quench at higher thresholds than SDSS.
- TNG transitions are much steeper than observed (Fig. 3).

## 6. Limitations
Snapshot classification at one epoch (z = 0): describes *being* quenched, not *becoming* quenched. Balanced resampling changes class priors, so AUC and importances are not directly comparable with an imbalanced prediction task. Only 3–4 features: high importance of M_BH is relative to that small set. Gini importance is known to be biased with correlated features; they mitigate with "all features at each split" and a random feature.

## 7. Relevance to our Capstone
- Strong prior that **M_BH should matter** in TNG; our sub-question B is a *predictive, forward-in-time* version of their snapshot result. If M_BH adds little over M★ for future quenching of currently star-forming galaxies, that is an informative difference, not a failure.
- Supports including Ṁ_BH but expecting it to be weak; and testing M_BH at fixed M★ (partial correlation or nested models).
- Methods to borrow (ideas): random reference feature; repeated resampling to get importance intervals; train–test AUC gap as an overfitting check; permutation importance as cross-check.

## 8. Methods worth investigating
Partial correlations of each feature with future sSFR controlling for M★; random-noise feature in the RF; repeated splits to report importance distributions.

## 9. Differences from our project
Centrals only; z = 0 state; balanced classes; no time horizon; observations–simulation comparison. Our sample is currently star-forming galaxies (centrals and satellites) and the label is their state 1 Gyr later.

## 10. Key locations
Sample: p. 6 (§2.3). RF set-up: p. 8–10 (§3.3), Table 1 p. 9. Quenching thresholds: Table 3 p. 11. Importances: Fig. 5 p. 14, Fig. 6 p. 15. Summary: p. 28–29.
