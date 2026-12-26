# Cross-paper synthesis and recommendations

Written 2026-11-02 from the notes in `notes/`. Reading depth differs by paper (see `literature_database.md`); statements below cite the note and page. **Recommendations are proposals**: nothing in the project methodology has been changed because of them. Decision identifiers (D-xx) refer to `../decision_log.md`.

## 1. How the literature handles each methodological choice

| Topic | What the papers do | Agreement? |
|---|---|---|
| **Stellar-mass threshold** | M★ ≥ 10⁹ M☉ (Walters, Piotrowska, Bluck, Goubert, Casimiro, Donnari; McDonough uses ≥ 1000 star particles ≈ 10⁹ M☉). Higher cuts only for specific questions (Quai 10¹⁰; Pathak 10¹⁰·⁵; Kurinchi-Vendhan 10¹⁰·⁶). Donnari: 10⁹ M☉ ≈ 1000 star particles in TNG100. | Consensus on 10⁹ M☉. Our extra "≥ 100 particles" cut is redundant at 10⁹ M☉ (harmless). |
| **Halo-mass threshold** | M_halo > 10¹¹ M☉ (Piotrowska, Bluck, Goubert). | Common; not in our selection. Probably removes few galaxies at M★ ≥ 10⁹; to check in notebook 01. |
| **Numerical resolution of SFR** | SFR = 0 means below resolution. Treated as quenched (Walters, Bluck), replaced by random 10⁻⁵–10⁻⁴ M☉/yr (Donnari), sSFR = 10⁻¹² (McDonough). Time-averaged SFRs from star particles exist as a TNG supplementary catalogue (see `code_and_data_review.md`). | All treat zero as "low", not missing. Our target treats SFR = 0 as quenched: consistent. |
| **Quenching definition** | Fixed log sSFR < −11 (Piotrowska, Goubert); 1 dex below MS (Donnari; Bluck uses 1 dex below the sSFR mode); SFMS-relative SF > −0.7 dex, Q < −2.7 dex (Walters); σ-normalised offset, Q < −5σ, GV −5σ…−2σ (Casimiro); 3σ below MS (Quai); ΔΣ_SFR < −2.4 (McDonough, resolved). | **Debated in detail but convergent at low z:** Donnari reports the MS − 1 dex and fixed 10⁻¹¹ definitions agree to a few percentage points at low z; Piotrowska finds conclusions stable for thresholds −10.5 to −11.5; Bluck reports stability to alternatives. |
| **Aperture** | Whole subhalo (Piotrowska, Casimiro via catalog) vs 2 R½ (Donnari, Kurinchi-Vendhan, Bluck's φ★ uses R_h). Donnari stresses aperture changes SFR during quenching. | Choice matters most for galaxies in transition — exactly our positives. |
| **Time horizon** | Walters: median τq 1.3 Gyr, ~40 % < 1 Gyr. Casimiro: durations bimodal, 62 % fast (< 0.56 Gyr). Quai: 0.5-Gyr window, ~5 % (post-mergers) and ~2.4 % (controls) quench. Casimiro: onsets peak at z ≈ 0.33. | No paper predicts forward over a fixed window from a star-forming start: **our design is new** relative to this set. |
| **Merger-tree tracking** | Backwards along the main progenitor branch (Walters, Casimiro, Fraser); forward to descendants (Quai; Pathak via API links). Official `onlyMDB` returns more than one branch when the galaxy is not on the main branch of its z = 0 descendant (TNG scripts page). Official code locates rows by ID differences (`illustris_python/sublink.py`, `numMergers`). | Our forward `DescendantID` walk with row arithmetic follows the same convention as the official code. |
| **Mergers** | Mergers rarely trigger quenching in TNG (Quai: ~5 % within 0.5 Gyr; Casimiro: neither necessary nor sufficient, no excess after mass matching). | Consensus in TNG. Excluding merged galaxies (~1.4 %) is unlikely to change conclusions, but must be reported. |
| **Missing descendants / artefacts** | Walters requires quenched for 2 consecutive snapshots to avoid SubFind switching dips. Goubert: M_BH = 0 for 20–40 % of low-mass satellites, attributed to SubFind/SubLink artefacts, imputed. McDonough: only 8 centrals and 99 satellites with M_BH = 0, attributed to seeding rules, kept at 0. | **Conflict** on M_BH = 0 (artefact vs physical seeding). Our data will tell us the frequency; we must report it and test both treatments. |
| **Central / satellite** | Centrals only (Walters, Piotrowska, Bluck, Casimiro). Split centrals / high-mass satellites (> 10¹⁰·⁵) / low-mass satellites (< 10¹⁰) (Goubert); split at 2×10¹⁰ M☉ (McDonough). | Consensus: populations quench differently; low-mass satellites are environment-driven. |
| **Leakage** | Casimiro masks feature pairs that would reconstruct M★; Goubert splits before resampling; McDonough splits by galaxy ID. All use contemporaneous features (state at z = 0 explained by properties at z = 0). | Our forward design avoids contemporaneous leakage by construction, but leakage can still enter through preprocessing fitted on all data, tuning on the test set (Casimiro tunes `min_samples_leaf` on test AUC), or future-looking catalogue fields. |
| **Splits** | 50/50 random split of balanced samples (Piotrowska, Bluck, Goubert, Casimiro); grouped by galaxy (McDonough). None groups by host halo or by region. | Gap in the literature that our grouped and spatial validation addresses. |
| **Class balance** | Almost all subsample to 50/50 quenched vs star-forming. | Balanced subsampling suits importance ranking, **not** calibrated prediction at the true prevalence. |
| **Correlated features** | RF with `max_features=None` (Piotrowska, Bluck, Goubert, Casimiro, McDonough), justified by Bluck et al. 2022; partial correlations (Piotrowska); XGBoost spreads importance across correlated features (McDonough); importance is relative to the feature set (McDonough). | Agreement that raw importances are fragile; methods to mitigate differ. |
| **RF importance** | Gini importance (all); permutation importance as a check (Piotrowska); uniform random feature as baseline (Piotrowska, Goubert, Casimiro); repeated runs with spread (all). | Agreed practice. |
| **Physical interpretation of BH properties** | M_BH = integrated AGN energy, Ṁ_BH = current activity; M_BH dominates, Ṁ_BH negligible or anti-correlated at fixed M_BH (Piotrowska, Bluck). Threshold ~10⁸–10⁸·² M☉ (Walters, Quai, Piotrowska Table 3), almost a step function in TNG (Bluck). φ★ = M★/R_h is the best non-BH proxy (Bluck). Gas fraction < ~0.1 separates quenched galaxies (Quai). TNG star-forming galaxies have BHs ~2 dex too massive vs observations (Walters citing Terrazas). | Strong consensus **within TNG**, partly built into the model (kinetic switch). |
| **Robustness tests** | Thresholds (Piotrowska, Bluck), GV width (Walters), convergence with TNG100-2 (Walters), MSL range (Casimiro), M_BH = 0 treatment (Goubert), edge effects (Goubert), merger-ratio method (Casimiro). | — |

## 2. Conflicts and what they imply for us

1. **Fixed vs relative quenching threshold.** Equivalent at low z for *fractions* (Donnari), but individual galaxies near the line can switch class. Implication: keep 10⁻¹¹ as the main target, report agreement with an MS-relative target galaxy by galaxy (D-01, D-03).
2. **M_BH = 0: artefact or seeding?** Implication: count zeros by population; compare "floor + flag" with "drop"; do not impute random values (it adds noise that can bias importance) (D-09).
3. **Balanced subsampling vs natural prevalence.** Literature balances to rank features; we want honest predictive performance. Implication: train with class weights on the natural sample, evaluate with PR-AUC at natural prevalence; optionally reproduce a balanced RF only for comparison with the literature (D-11).
4. **RF vs XGBoost importances.** Implication: do not answer sub-question B with importances alone (D-08).
5. **Causal language.** Bluck et al. state RF can "isolate causality"; this is an interpretation. In TNG, M_BH's role is partly hard-coded through the kinetic-mode switch. Implication: phrase results as predictive information within the TNG model (D-08).
6. **Instantaneous vs time-averaged SFR.** Instantaneous SFR is noisy and resolution-limited; time-averaged SFRs exist in a TNG catalogue. Implication: robustness target with 50–200 Myr averages if the catalogue is present in the Lab (D-03).

## 3. Answers to the ten scientific questions

| # | Question | Answer from the literature | Status |
|---|---|---|---|
| 1 | Is sSFR < 10⁻¹¹ yr⁻¹ defensible? | Yes at low z: used by Piotrowska and Goubert for TNG100; equivalent to MS − 1 dex within a few points (Donnari §2.4). Caveat: near resolution at 10⁹ M☉. | **Established** (for z ≲ 0.5), with robustness needed |
| 2 | Are snapshots 78 → 84 appropriate? | Quenching onsets peak at z ≈ 0.33 (Casimiro Fig. 4), so the window is where quenching is frequent; ~40–60 % of quenchers are fast (< 1 Gyr or < 0.56 Gyr), so many transitions complete in 1 Gyr, while slow ones only enter the green valley. | **Supported**; exact forward design not tested in literature (**unverified**) |
| 3 | Which selection criteria? | SubhaloFlag = 1, M★ ≥ 10⁹ M☉ (consensus); star-forming at 78. Optional M_halo > 10¹¹ M☉ (Bluck group); stricter "clearly star-forming" start as robustness. | **Established** (core), optional extras proposed |
| 4 | Centrals and satellites separately? | Yes: different drivers (Goubert, McDonough, Donnari). | **Established** |
| 5 | Mergers and disappearing galaxies? | Mergers minor in TNG (Quai, Casimiro). Exclude `merged` from the main target, report counts, sensitivity with inclusion; disappearing galaxies are rare (0.1 % not in tree; none lost in 500-galaxy test). | **Established** for mergers' minor role; our handling is a **proposal** |
| 6 | Features that risk leakage? | Anything from snapshot ≥ 79 (descendant values, tracking status, RootDescendantID, SnapNumNextMajorMerger); preprocessing or resampling fitted before the split; tuning on test; positions/IDs as features. | **Established** ML practice |
| 7 | Best validation strategy? | Literature uses random 50/50 splits (one groups by galaxy). Dependence through shared haloes and large-scale structure argues for grouped (host halo) and spatial-block validation. | **Unverified** (our contribution); effect to be measured |
| 8 | How do others compare M_BH with gas, M★, environment? | RF importances on centrals: M_BH ≫ M★, M_halo, Ṁ_BH (Piotrowska, Bluck, Casimiro); satellites: M_halo for low mass (Goubert, McDonough); gas fraction separates populations (Quai). All on *current* state, not future transition. | **Established for current state; unverified for forward prediction** |
| 9 | How should correlation affect interpretation? | Use nested models on identical folds, permutation importance on held-out data, random reference feature, partial correlations at fixed M★; treat importances as relative to the feature set. | **Established** as good practice |
| 10 | Which robustness tests matter most? | In order: (a) target definition (MS-relative, aperture, time-averaged SFR); (b) mass cut 10⁹·⁵ for resolution; (c) grouped and spatial validation; (d) centrals vs satellites; (e) M_BH = 0 treatment; (f) inclusion of merged galaxies; (g) stricter star-forming start. | **Proposal** |

## 4. Proposed changes (for discussion; not implemented)

| ID | Proposal | Why | Cost |
|---|---|---|---|
| P1 | Add derived feature φ★ = M★ / R½ (no new extraction) and test "M_BH beyond φ★ and M★" in Experiment B | Bluck 2023: φ★ is the best M_BH proxy; makes sub-question B sharper | none |
| P2 | Add a uniform random feature to tree models; report permutation importance on the test set | Piotrowska, Goubert, Casimiro practice | none |
| P3 | Robustness target from the TNG time-averaged SFR catalogue (e.g. 100 or 200 Myr, InRad) | Less noisy than instantaneous SFR; aperture-consistent | small extraction change; availability in Lab **not checked** |
| P4 | Persistence check: quenched at 84 and still quenched at 85 | Walters' two-snapshot rule removes momentary dips | extraction change (read snapshot 85 descendant) |
| P5 | Separate models for centrals, high-mass satellites (≥ 10¹⁰·⁵) and low-mass satellites (< 10¹⁰) in addition to the pooled model | Goubert, McDonough | none; sample sizes to check |
| P6 | Report M_BH = 0 fractions by population; sensitivity "drop vs flag"; never impute random values | Goubert vs McDonough conflict | none |
| P7 | Keep natural class prevalence for the main evaluation; use class weights; optionally one balanced RF for literature comparison | Honest prediction metrics | none |
| P8 | Optional environment feature: nearest-neighbour over-density with periodic boundaries, from positions at snapshot 78 | Goubert, McDonough | small; computable from extracted positions |
| P9 | Optional unsupervised step (PCA of features, GMM) as exploratory analysis | Course content late November; Fraser 2023 | none |

## 5. What makes our project different (originality argument)

All Random-Forest studies read here classify the **current** state of galaxies from **contemporaneous** properties, usually with balanced classes and random splits. Our project asks a **forward-in-time** question (state 1 Gyr later of galaxies that are star-forming now), uses **galaxy-by-galaxy descendant tracking**, evaluates at the **natural class prevalence**, and checks **dependence-aware validation** (host-halo groups, spatial blocks). Whether M_BH remains the dominant predictor in this forward setting is an open, testable question.
