# Casimiro, Bluck, Goubert, Pinto Franco & Piotrowska (2026) — Beyond the Merger–Quasar–Quench Paradigm I: Mergers are neither necessary nor sufficient to quench central galaxies in IllustrisTNG

Accepted in MNRAS (accepted 10 Mar 2026). Journal volume, pages and DOI not yet assigned in arXiv or Crossref (checked 2 Nov 2026). Read: arXiv:2603.12651v1 (31 pp.).
**Reading status: partial (most of the paper).** Read pages 1–18 (introduction, data, methods, results 4.1–4.5.2 start) and appendix C (pp. 26–31, ML set-up and hyperparameters) on 2 Nov 2026. Not yet read: the rest of §4.5 (in-situ vs ex-situ growth), §5 discussion, §6 summary (pp. 18–25), appendix A (merger-ratio method). Page numbers refer to the arXiv PDF.

*Bibliographic correction:* the full subtitle is "Mergers are neither necessary nor sufficient to quench central galaxies in IllustrisTNG"; five authors.

## 1. Research question
Are galaxy mergers necessary or sufficient for quenching TNG100-1 centrals, and does cumulative merger history predict quenching or black hole growth (p. 1–2)?

## 2. Data
TNG100-1; **11,724 centrals with M★ ≥ 10⁹ M☉ at z = 0** (p. 3). Histories along the main progenitor branch from SubLink (most massive stellar progenitor), from the first snapshot with M★ ≥ 10⁸ M☉. Mergers from secondary progenitors in SubLink via `illustris_python` (p. 3). Typical snapshot spacing ~150 Myr at z ≲ 1 (p. 3).

## 3. Methodology
- **Quenching classification per snapshot, mass- and redshift-dependent** (p. 3–5): 2-D KDE in (log M★, log sSFR); highest-density region with α = 0.70 (stable for 0.6–0.8); linear main-sequence fit to the density ridge; Gaussian width σ(z). Normalised offset r = (log sSFR − MS)/σ(z). **Star-forming r ≥ −2; green valley −5 ≤ r < −2; quenched r < −5.** σ(z = 0) ≈ 0.22 dex (Fig. 2).
- Histories smoothed with a Savitzky–Golay filter (window 100, order 3) after cubic interpolation; only complete SF→Q transitions count; temporary excursions ignored; rejuvenated systems (1–3 %) excluded (p. 5–7).
- Merger association window: from 1 Gyr (or 2 Gyr) before quenching onset to quenching completion (p. 7). Stellar-mass-matched star-forming controls to remove chance coincidences (p. 11–12).

## 4. Machine learning
- Random Forest classifier (quenched vs star-forming; fast vs SF; slow vs SF) and regressor (log M_BH). Features: z = 0 M_BH, M★, M_halo, eight merger-history metrics and a **random feature** (p. 15–16, Fig. 13).
- Balanced classes, features standardised, 50/50 train/test, **1000 trees, max_depth None, max_features None, bootstrap, random_state 42, 100 realisations** (Fig. C1, p. 30).
- `min_samples_leaf` tuned in 2–200 by **maximum mean test AUC** with ΔAUC ≤ 0.035 (p. 30). Results reported as insensitive for MSL between 2 and 90.
- Explicit **leakage control**: removing pairs of merger features that would let the model reconstruct M★ (M_m / R_m) (p. 16).
- Test AUC ≈ 0.98 with M_BH; ≈ 0.96–0.97 without M_BH; ≈ 0.90–0.93 with merger features only (Fig. 14–15).

## 5. Findings
- Quenching onsets peak at **z ≈ 0.33** (t ≈ 10 Gyr); only ~27 % start at z > 1 (p. 8, Fig. 4). More massive galaxies start earlier (downsizing).
- Quenching durations are **bimodal**: peaks at log Δτ ≈ 8.29 and 9.11 (yr); split at **0.56 Gyr**; 62 % fast, 38 % slow (Fig. 4–5, p. 9–10).
- At z = 0: 75.8 % SF, 10.8 % quenched, 10.7 % green valley, 2.7 % rejuvenated (Fig. 5).
- Only ~3 % of major mergers (12 % of all mergers) are followed by quenching within 1 Gyr (p. 10). After mass matching, no merger excess before quenching (δQ = 0) (p. 12–13).
- M_BH dominates RF importance; merger features < ~6 % of importance (p. 16). M_BH itself is predicted mainly by M★ (RF regression R² test 0.914) (p. 17).

## 6. Limitations
- The RF classifies the **z = 0 state using z = 0 properties** (including M_BH measured after quenching): this is association, not forward prediction; quenching may itself change some features.
- `min_samples_leaf` chosen on **test** AUC: the test set is used for model selection, so test scores are slightly optimistic. A separate validation set (or CV) would avoid this.
- Centrals only; balanced classes; random split of galaxies.

## 7. Relevance to our Capstone
- **Strong support for our window:** quenching activity in TNG100 peaks around z ≈ 0.3, which is exactly snapshot 78 (z = 0.30). Our 78→84 window sits where quenching is most frequent.
- The fast-quenching mode (< 0.56 Gyr) fits within our 1.02-Gyr horizon; slow quenchers may only enter the green valley. A **three-state target (SF / GV / Q, MS-relative)** is a candidate robustness check.
- Merger features add little once M_BH is known: we do not need merger-history features in the main model (keeps the extraction small). A "time since last merger" feature remains an optional extension.
- Methodological lessons to adopt: random reference feature; explicit leakage control between paired features; report train/test gap; **do not tune on the test set** (we use CV on the training set).

## 8. Methods worth investigating
KDE/HDR main-sequence fit per snapshot and σ-normalised offset r; Savitzky–Golay smoothing (only if we use histories); mass-matched controls; feature-set ablation (with/without M_BH, with/without M★).

## 9. Differences from our project
Retrospective (z = 0 outcome, whole history); centrals only; balanced classification of current state. We predict, out of sample and forward in time, for all star-forming galaxies at snapshot 78.

## 10. Key locations
Sample p. 3; MS-offset classification p. 3–5, Fig. 2; association window p. 7; onset/duration distributions Fig. 4 p. 9; sample composition Fig. 5 p. 10; RF results Fig. 14 p. 17; leakage control p. 16; hyperparameters Fig. C1 and p. 30.
