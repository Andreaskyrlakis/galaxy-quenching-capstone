# Goubert, Bluck, Piotrowska & Maiolino (2024) — The role of environment and AGN feedback in quenching local galaxies: comparing cosmological hydrodynamical simulations to the SDSS

MNRAS 528, 4891–4921. DOI 10.1093/mnras/stae269. Read: arXiv:2401.12953v1 (accepted version, 32 pp.).
**Reading status: partial.** Read pages 1–14 (introduction, data, sample, methods, simulation results 4.1.1–4.1.2), summary §6 (p. ~27–28) and appendix B (p. 30–31) on 2 Nov 2026. Not yet read: §4.1.3–5 (quenching angles, SDSS results, location within halo, discussion, pp. 14–27). Page numbers refer to the arXiv PDF.

## 1. Research question
Are centrals, high-mass satellites and low-mass satellites quenched mainly by intrinsic properties (M_BH, M★) or by environment (M_halo, local over-density, distance to the central), in EAGLE, Illustris, TNG100-1 and SDSS at z ≈ 0 (p. 1, 3)?

## 2. Data
z = 0 snapshot; TNG100-1 parent sample 22,029 galaxies with M★ > 10⁹ M☉ and M_halo > 10¹¹ M☉ (Table 1, p. 3; Table 3, p. 6). TNG: 11,726 centrals (1,483 quenched), 10,303 satellites (4,983 quenched). Satellites split: low-mass M★ < 10¹⁰ M☉, high-mass M★ > 10¹⁰·⁵ M☉ — the gap is deliberate (p. 6).

## 3. Methodology
- Quenched: **log sSFR < −11 yr⁻¹**, same for centrals and satellites; shown to separate the two density peaks in the SFR–M★ plane (p. 6–7, Fig. 3).
- Environment features: over-density δₙ to the 3rd, 5th, 10th nearest neighbour, **with periodic box replication** to avoid edge effects (p. 8–10, Fig. 6); distance to central D_cen; halo mass.
- "SDSS-like" mock: random 2D projection and reweighting of the stellar mass function by resampling with replacement; **split into train/test before resampling** so that duplicates never cross the split (p. 8, 10).
- **Missing black holes:** in the simulations a notable fraction of galaxies have M_BH = 0, attributed to SubFind/SubLink artefacts: ≪ 1 % of centrals, < 10 % of high-mass satellites, **~20–40 % of low-mass satellites**. They replace those values with random draws from a Gaussian of the class mean and standard deviation; requiring M_BH > 0 instead gives the same qualitative RF result (p. 9, appendix B p. 30).

## 4. Machine learning
Random Forest (scikit-learn), Gini; features M_BH, M_halo, M★, δ₃, δ₅, δ₁₀, D_cen and a **random number** (p. 10); balanced 50/50 train and test sets; 10 runs, mean ± standard deviation of importance; **ΔAUC < 0.02** overfitting guard (p. 11).

## 5. Findings
- Centrals and high-mass satellites: M_BH is the most predictive feature in all simulations (Fig. 7, p. 11–12); environmental importance rises only slightly for high-mass satellites (TNG +2.8 %).
- Low-mass satellites: **halo mass** is the most predictive in all simulations; intrinsic importance falls to 0.5 % in TNG (p. 11). Secondary dependence on δ and D_cen.
- In TNG, satellite quenched fraction rises from 0.008 (11 < log M_halo < 12) to 0.234 (12–13) and 0.689 (> 13) (Table 4, p. 7).
- SDSS (from the summary): same for centrals and high-mass satellites; for low-mass satellites δ (not M_halo) is most predictive, possibly because observed halo masses are noisy (p. ~27).

## 6. Limitations
Snapshot classification at z = 0; balanced classes; imputation of M_BH by random draws adds noise; Gini importance with correlated environment measures; gap 10¹⁰–10¹⁰·⁵ M☉ excluded from satellite analysis.

## 7. Relevance to our Capstone
- **Directly supports analysing centrals and satellites separately**, and suggests a mass split for satellites. For low-mass satellites, we should expect host halo mass, not M_BH, to carry the signal.
- **M_BH = 0 is frequent for low-mass satellites in TNG** and probably an artefact. Our plan to floor and flag zeros (`black_hole_mass_is_zero`) is appropriate; we must report the zero fraction by class and test the sensitivity (drop vs flag).
- If we add an over-density feature, periodic boundaries matter; distance to the central and δ₁₀ are candidate environment variables computed from positions at snapshot 78 only.
- The "split before resampling" rule is a good leakage reminder for any class rebalancing we do.

## 8. Methods worth investigating
Population-specific models (centrals, high- and low-mass satellites); random reference feature; periodic nearest-neighbour density; zero-M_BH handling compared both ways.

## 9. Differences from our project
Current state at z = 0, balanced classes, observations comparison. We predict a future transition over 1 Gyr for galaxies that are star-forming now.

## 10. Key locations
Sample split p. 6; threshold p. 6–7; density method p. 8–10; M_BH = 0 artefact p. 9 and appendix B p. 30; RF set-up p. 10–11; simulation results Fig. 7 p. 11–12; Table 4 p. 7; summary §6.
