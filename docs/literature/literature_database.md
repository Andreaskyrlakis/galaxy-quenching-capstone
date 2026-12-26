# Literature database

Single list of every source considered for the project. Updated 2026-11-04 (VariableTNG added; 10 papers screened from the TNG results list, see section 4).
Bibliographic data verified with Crossref and the arXiv API. PDFs are arXiv versions, stored locally in `docs/literature/pdfs/` (not committed: see `.gitignore`); hashes in `pdf_manifest.csv`. Notes in `notes/<key>.md`. BibTeX in `references.bib`.

**Reading status scale.** `full` = whole main text read. `partial` = the sections listed in the note were read; the rest was not. `abstract+methods` = abstract, sample and method sections, and conclusions only. `abstract` = arXiv abstract only (screening). Nothing is marked `full` unless it was read.

## 1. Status overview

| Key | Verified | PDF | Reading | Note | Compared in synthesis | Informs a decision | Cited in paper |
|---|---|---|---|---|---|---|---|
| walters2022 | yes | yes (v1) | full (pp. 1–16) | yes | yes | D-03, D-05 (proposed) | not yet |
| piotrowska2022 | yes, corrected | yes (v1) | partial (pp. 1–16, 28–29) | yes | yes | D-07, D-08 (proposed) | not yet |
| bluck2023 | yes | yes (v1) | full (main text + app. A) | yes | yes | D-06, D-08 (proposed) | not yet |
| goubert2024 | yes | yes (v1) | partial (pp. 1–14, summary, app. B) | yes | yes | D-04, D-09 (proposed) | not yet |
| casimiro2026 | yes, corrected | yes (v1) | partial (pp. 1–18, app. C) | yes | yes | D-02, D-07 (proposed) | not yet |
| mcdonough2026 | yes, corrected | yes (v1) | partial (pp. 1–11, 14–17, 22–23) | yes | yes | D-07, D-09 (proposed) | not yet |
| donnari2021 | yes | yes (v2) | partial (abstract, §2, §3.1) | yes | yes | D-01, D-03 (proposed) | not yet |
| quai2021 | yes, **corrected (first author)** | yes (v1) | partial (abstract, §2.2, §6) | yes | yes | D-04, D-10 (proposed) | not yet |
| pathak2021 | yes, corrected | yes (v3) | partial (pp. 1–4) | yes | partly | — | not yet |
| fraser2023 | yes, corrected | yes (v3) | abstract+methods+conclusion | yes | partly | — | not yet |
| kurinchivendhan2024 | yes, corrected | yes (v4) | abstract+methods+conclusion | yes | partly | — | not yet |
| alfaro2026 | yes (arXiv API, 2026-11-04) | no | abstract | no | no | I-01 (proposed, see `implementation_ideas.md`) | not yet |

Download status: 11/11 legal open-access PDFs from arXiv (no paywall issue) for the first 11 records; alfaro2026 not downloaded. Journal versions not downloaded.

## 2. Records

### walters2022
- **Title:** Quenching time-scales in the IllustrisTNG simulation. **Authors:** D. Walters, J. Woo, S. L. Ellison. **Journal:** MNRAS 511, 6126–6142 (2022). **DOI:** 10.1093/mnras/stac283. **arXiv:** 2202.00015v1.
- **Relevance:** high — quenching definitions and timescales in TNG100, tracking along main branches.
- **Methods:** SFMS-relative SF/GV/Q classes; quenching durations; Spearman correlations of pre-quenching properties. **Data/sample:** TNG100-1 centrals, M★ > 10⁹ M☉ at z = 0 (12,227).
- **Code/data:** none found. **Key findings:** ~40 % quench in < 1 Gyr, median 1.3 Gyr; M_BH ≳ 10⁸ M☉ for virtually all quenched centrals; slow quenchers more massive. **Limitations:** centrals only; no predictive test.

### piotrowska2022
- **Title:** On the quenching of star formation in observed and simulated central galaxies: evidence for the role of integrated AGN feedback. **Authors:** J. M. Piotrowska, A. F. L. Bluck, R. Maiolino, Y. Peng. **Journal:** MNRAS 512(1), 1052–1090 (2022). **DOI:** 10.1093/mnras/stab3673. **arXiv:** 2112.07672v1.
- **Relevance:** high — RF classification of quenched centrals; M_BH vs M★, M_halo, Ṁ_BH.
- **Methods:** balanced RF (scikit-learn), Gini importance, 500 repetitions, partial correlations. **Data:** TNG100-1, EAGLE, Illustris, SDSS at z = 0; TNG: 11,623 centrals.
- **Code/data:** Docker images (hub.docker.com/u/jpiotrowska), not inspected. **Findings:** M_BH dominates; Ṁ_BH negligible. **Limitations:** z = 0 state, balanced classes, few features.

### bluck2023
- **Title:** The Fundamental Signature of Star Formation Quenching from AGN Feedback… **Authors:** A. F. L. Bluck, J. M. Piotrowska, R. Maiolino. **Journal:** ApJ 944, 108 (2023). **DOI:** 10.3847/1538-4357/acac7c. **arXiv:** 2301.03677v1.
- **Relevance:** high — M_BH vs accretion rate; φ★ = M★/R_h proxy.
- **Methods:** RF, robust scaling, 25 runs, ΔAUC < 0.02; quenched = 1 dex below sSFR mode. **Data:** EAGLE, Illustris, TNG100-1 at z = 0–2 (centrals); SDSS, CANDELS.
- **Code/data:** none in paper. **Findings:** M_BH most important at all z; Ṁ_BH not; step-like f_Q(M_BH) in TNG. **Limitations:** snapshot classification; causal wording.

### goubert2024
- **Title:** The role of environment and AGN feedback in quenching local galaxies… **Authors:** P. H. Goubert, A. F. L. Bluck, J. M. Piotrowska, R. Maiolino. **Journal:** MNRAS 528, 4891–4921 (2024). **DOI:** 10.1093/mnras/stae269. **arXiv:** 2401.12953v1.
- **Relevance:** high — centrals vs satellites, environment features, M_BH = 0 issue.
- **Methods:** RF per population; periodic nearest-neighbour densities; SDSS-like mocks. **Data:** TNG100-1 z = 0, 22,029 galaxies.
- **Findings:** M_BH for centrals and high-mass satellites; halo mass for low-mass satellites. **Limitations:** z = 0 state; imputation of M_BH.

### donnari2021
- **Title:** Quenched fractions in the IllustrisTNG simulations: the roles of AGN feedback, environment, and pre-processing. **Authors:** M. Donnari, A. Pillepich, G. D. Joshi, D. Nelson, S. Genel et al. (11). **Journal:** MNRAS 500, 4004–4024 (2021). **DOI:** 10.1093/mnras/staa3006. **arXiv:** 2008.00005v2.
- **Relevance:** high for definitions — MS − 1 dex vs fixed sSFR 10⁻¹¹ equivalence, aperture, SFR = 0 handling.
- **Findings:** low-mass centrals rarely quenched; low-mass group/cluster satellites ~80 % quenched; pre-processing ~30 %.

### casimiro2026
- **Title:** Beyond the Merger–Quasar–Quench Paradigm I: Mergers are neither necessary nor sufficient to quench central galaxies in IllustrisTNG. **Authors:** C. A. Casimiro, A. F. L. Bluck, P. Goubert, T. Pinto Franco, J. M. Piotrowska. **Journal:** MNRAS, accepted 10 Mar 2026 (volume/DOI pending). **arXiv:** 2603.12651v1.
- **Relevance:** highest — TNG100-1 SubLink histories, quenching onsets and durations, RF with leakage control.
- **Findings:** onset peak z ≈ 0.33; bimodal durations (split 0.56 Gyr); mergers neither necessary nor sufficient; M_BH dominates.

### mcdonough2026
- **Title:** Understanding the regulation of star formation within TNG100 galaxies on kpc-scales using machine learning I: Global versus local. **Authors:** B. McDonough, S. S. Iyengar, A. Brew-Smith, A. F. L. Bluck, J. Piotrowska. **Status:** arXiv preprint 2604.15182v1, submitted to Astronomy & Computing.
- **Relevance:** high — RF vs XGBoost with correlated features; split by galaxy ID.
- **Code/data:** github.com/bryannemcd/tng_quenching_ml (Apache-2.0); spaxel data Zenodo 10.5281/zenodo.15476126.

### quai2021
- **Title:** Interacting galaxies in the IllustrisTNG simulations – III. (The rarity of) quenching in post-merger galaxies. **Authors:** S. Quai, M. H. Hani, S. L. Ellison, D. R. Patton, J. Woo. **Journal:** MNRAS 504(2), 1888–1901 (2021). **DOI:** 10.1093/mnras/stab988. **arXiv:** 2104.03327v1.
- **Correction:** previously listed as "Ellison et al. (2021)". **Data:** TNG300-1 (not TNG100). **Findings:** ~5 % of post-mergers quench within 500 Myr; gas fraction boundary f_gas ≈ 0.1.

### pathak2021
- **Title:** Quenching, Mergers, and Age Profiles for z = 2 Galaxies in IllustrisTNG. **Journal:** ApJL 916, L23 (2021). **DOI:** 10.3847/2041-8213/ac13a7. **arXiv:** 2105.02234v3.
- **Code/data:** github.com/pathakde/Pathak_2021 (GitHub licence field: GPL-3.0; the paper says GPL-2.0 — discrepancy noted); Zenodo 10.5281/zenodo.5093727. **Relevance:** low science, useful reproducibility example.

### fraser2023
- **Title:** Applying unsupervised learning to resolve evolutionary histories and explore the galaxy–halo connection in IllustrisTNG. **Journal:** MNRAS 522, 5758–5774 (2023). **DOI:** 10.1093/mnras/stad015. **arXiv:** 2112.12516v3.
- **Code:** github.com/tsfraser/FraserTojeiroChittendenPaper (no licence file). **Relevance:** medium for an optional PCA/GMM step.

### kurinchivendhan2024
- **Title:** On the origin of star formation quenching in massive galaxies at z ≳ 3 in the cosmological simulations IllustrisTNG. **Journal:** MNRAS 534, 3974–3988 (2024). **DOI:** 10.1093/mnras/stae2297. **arXiv:** 2310.03083v4.
- **Relevance:** low (z ≳ 3); supports the kinetic-mode threshold picture.

### alfaro2026
- **Title:** The VariableTNG project: Unveiling the physical drivers of galaxy quenching. **Authors:** I. G. Alfaro, A. D. Montero-Dorta, H. Guo, C. Riveros-Jara, K. Liu, Y. Liu, L. C. Ho. **Status:** arXiv preprint 2608.17011v1 (17 Aug 2026), not peer-reviewed when checked on 2026-11-04. Listed on tng-project.org/results.
- **Relevance:** high for interpretation methods — Random Forest regressors + SHAP values (magnitude and direction) on the quenched fraction, by stellar mass and for centrals vs satellites.
- **Data:** 26 VariableTNG boxes (8 galaxy-formation parameters varied, same initial conditions), compared with TNG100-1 at z = 0. **Findings (abstract):** stellar-wind parameter dominates at low M★, AGN parameters at high M★; same shift for centrals and satellites. **Limitations:** z = 0 quenched fractions of whole boxes, not galaxy-by-galaxy forward prediction. Reading: abstract only.

## 3. Sources identified but not yet retrieved
- Donnari et al. (2019), arXiv:1812.07584 — main sequence and quenched-fraction systematics; required citation for the TNG Star Formation Rates catalogue.
- Donnari et al. (2021b), arXiv:2008.00004 — quenched fractions vs observations.
- Terrazas et al. (2020) and Zinger et al. (2020): now screened, see section 4.
- Rodriguez-Gomez et al. (2015) — SubLink.
- Nelson et al. (2019), arXiv:1812.05609 — TNG data release.
- Bluck et al. (2022) — RF methodology appendix cited by every Bluck-group paper.

## 4. Screened on abstract (2026-11-04)

Picked from the 1,538 entries of https://www.tng-project.org/results/ (keyword pass on quenching, AGN feedback, environment and machine learning, then manual choice for ideas we can implement). Metadata from the arXiv API, journal details from Crossref. **Only the arXiv abstract was read**; no PDF downloaded. What each one suggests for the project is in `implementation_ideas.md`.

| Key | Reference | arXiv | Journal / status | Why it was picked |
|---|---|---|---|---|
| terrazas2020 | Terrazas, Bell, Pillepich, Nelson et al. — The relationship between black hole mass and galaxy properties: examining the black hole feedback model in IllustrisTNG | 1906.02747 | MNRAS 493(2), 1888–1906 (2020), doi 10.1093/mnras/staa374 | Sharp M_BH threshold; quenching when cumulative kinetic energy exceeds gas binding energy |
| zinger2020 | Zinger, Pillepich, Nelson, Weinberger et al. — Ejective and preventative: the IllustrisTNG black hole feedback and its effects on the thermodynamics of the gas | 2004.06132 | MNRAS 499(1), 768–792 (2020), doi 10.1093/mnras/staa2607 | Kinetic-mode onset as the switch; CGM entropy and cooling time |
| davies2020 | Davies, Crain, Oppenheimer, Schaye — The quenching and morphological evolution of central galaxies is facilitated by the feedback-driven expulsion of circumgalactic gas | 1908.11380 | MNRAS 491(3), 4462–4480 (2020), doi 10.1093/mnras/stz3201 | CGM gas fraction at fixed halo mass and halo concentration as quenching predictors |
| mcgibbon2022 | McGibbon, Khochfar — Multi-Epoch Machine Learning 1: Unravelling nature vs nurture for galaxy formation | 2112.08424 | MNRAS (2022), doi 10.1093/mnras/stac1269 (volume not returned by Crossref) | Extremely randomised trees on properties at many past epochs; importance by epoch |
| hasan2023 | Hasan, Burchett, Abeyta, Hellinger et al. — The evolving effect of cosmic web environment on galaxy quenching | 2303.08088 | ApJ 950(2), 114 (2023), doi 10.3847/1538-4357/acd11c | TNG100 distance to nodes and filaments; effect grows at z < 0.5, mainly for low-mass satellites |
| mucesh2024 | Mucesh, Hartley, Gilligan-Lee, Lahav — Nature versus nurture in galaxy formation: the effect of environment on star formation with causal machine learning | 2412.02439 | arXiv preprint (not peer-reviewed when checked) | Causal effect of environment; controlling for M★ at one snapshot is not enough |
| uchida2025 | Uchida, Cooray, Nishizawa, Takeuchi, Behroozi — Insights into the dependence of galaxy properties on the environment with explainable machine learning models | 2505.06815 | MNRAS 543(2), 934–950 (2025), doi 10.1093/mnras/staf1453 | Nearest-neighbour features; SFR needs up to the 3rd neighbour; distance to nearest neighbour most useful |
| jiang2025 | Jiang, Wang, Wang, Ma, Kong — Dissecting the mass quenching in TNG50: galaxy size determines the quenching mode | 2510.24886 | ApJ 994(2), 220 (2025), doi 10.3847/1538-4357/ae17c1 | Compact galaxies quench fast after kinetic feedback, large ones slowly (TNG50, 46 galaxies) |
| gawade2025 | Gawade — Quenching pathways in the green valley at low redshift: confronting SDSS AGN hosts with IllustrisTNG and EAGLE | 2512.22268 | arXiv preprint (single author, not peer-reviewed when checked) | TNG100 green-valley centrals pile up at the SFR floor: near-binary shutdown |
| deisidio2026 | de Isídio, Popesso, Tacchella, Pasquali et al. — Circumgalactic medium depletion drives satellite quenching in IllustrisTNG | 2608.03693 | arXiv preprint (Aug 2026, not peer-reviewed when checked) | Time since infall as the clock for satellites; delayed-then-rapid quenching |

