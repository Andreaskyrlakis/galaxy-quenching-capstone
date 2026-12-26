# Walters, Woo & Ellison (2022) — Quenching time-scales in the IllustrisTNG simulation

MNRAS 511, 6126–6142. DOI 10.1093/mnras/stac283. Read: arXiv:2202.00015v1 (accepted version, 18 pp.), full text pages 1–16 read on 2 Nov 2026 (reference list skimmed). Page numbers below refer to the arXiv PDF.

## 1. Research question
How long does quenching take for TNG100-1 central galaxies, how does that duration depend on epoch, and which properties *before* leaving the star-forming main sequence (SFMS) predict a fast or slow quench (p. 1, 3)?

## 2. Data
TNG100-1; centrals with M★ > 10⁹ M☉ at z = 0 (12,227), required to be centrals in the snapshot before quenching; histories traced back along the **main progenitor branch**; times before z = 3.5 excluded (p. 3). Twelve properties at the last snapshot before leaving the SFMS: M★, M_halo, M_BH, infalling-gas mass and angular momentum, R_e, M_BH/M★, BH accretion rate, gas disc fraction, gas fractions (Fig. 7, p. 8). MaNGA observations used for comparison (263 quiescent centrals, p. 11).

## 3. Methodology
- **Mass-relative classification (p. 3–4):** SFMS locus = median sSFR of subhaloes with M★ < 10¹⁰ M☉ at each epoch. Star-forming: log sSFR > locus − 0.7 dex. Quenched: log sSFR < locus − 2.7 dex, **including sSFR = 0** (unresolved). Between: green valley (GV). The 2-dex GV width is called "somewhat arbitrary"; a 1-dex GV was also tested.
- Start of quenching = last time in the SF region; end = first time at the bottom of the GV; must stay quenched **two consecutive snapshots** "to avoid momentary dips due to, for example, SUBFIND switching near mergers" (p. 4).
- Snapshot spacing 87–235 Myr after z ≈ 4, so τq < 1 Gyr values are "unreliable" in detail (p. 4).
- Mergers are not modelled; they cite Quai et al. (2021) for mergers not driving quenching in TNG (p. 3).
- Convergence checked with TNG100-2 (not shown, p. 3).

## 4. Machine learning
None. Running medians, Spearman correlations, histograms by class (Fig. 7–8).

## 5. Findings
- About 40 % of quenched centrals quench in < 1 Gyr; median τq = 1.3 Gyr (0.7 Gyr with a 1-dex GV); long tail to ~10 Gyr (p. 4, Fig. 3).
- 29 % of GV galaxies left the SFMS > 2 Gyr ago and never fully quench (p. 5): a long-lived GV population.
- Rejuvenation after quenching: ~8 % since z = 3.5 (p. 4); 13 % of fast vs 4 % of slow quenchers (p. 11).
- M★, M_halo and M_BH correlate most with τq (Spearman ρ > 0.4, p. 7), and are correlated with each other. Virtually all quenched and long-term GV centrals have M_BH ≳ 10⁸–10⁸·² M☉, the scale where TNG switches to kinetic AGN feedback (p. 7, 9; citing Terrazas et al. 2020).
- More massive galaxies (and more massive BHs) quench **more slowly** when τq is measured in sSFR; colour-based definitions reverse this (p. 2–3, 14).
- BH masses of star-forming TNG galaxies are too high by almost two orders of magnitude compared with observations (p. 11, citing Terrazas et al. 2020).

## 6. Limitations
Centrals only; no satellites. Definitions of SFMS and GV are tuned by hand. No predictive (out-of-sample) evaluation. τq limited by snapshot spacing.

## 7. Relevance to our Capstone
- A horizon of 1.02 Gyr is comparable to a "fast" quench, so in 6 snapshots a galaxy can only move partly through a 2-dex GV. Many positives at 10⁻¹¹ yr⁻¹ will be galaxies that **cross a fixed line** rather than complete quenching.
- Supports a robustness check with an **SFMS-relative target** (for example "≥ 1 dex below the SFMS at z(84)") and a **persistence check** (quenched at snapshots 84 *and* 85), both target-side only, so no leakage.
- The M_BH ≈ 10⁸ M☉ threshold implies a strongly non-linear effect: a linear logistic term in log M_BH may miss it; tree models or a spline/threshold feature are justified.
- Evidence that M★, M_halo and M_BH are strongly correlated: nested-model comparison is safer than single importances.

## 8. Methods worth investigating (ideas, not code)
SFMS locus as a running median per snapshot; two-snapshot persistence rule; GV width sensitivity; separating fast transitions from long-term GV residents.

## 9. Differences from our project
They describe timescales of galaxies already quenched by z = 0 (retrospective, centrals only). We predict a binary future state over a fixed 1-Gyr window, for centrals and satellites, out of sample.

## 10. References inside the paper worth following
Terrazas et al. (2020) — kinetic-mode threshold; Zinger et al. (2020) — ejective and preventative feedback; Quai et al. (2021) — mergers; Donnari et al. (2019, 2021a,b) — SFMS and quenched fractions; Nelson et al. (2018a) — colour-based timescales.
