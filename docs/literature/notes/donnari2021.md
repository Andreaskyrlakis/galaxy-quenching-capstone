# Donnari, Pillepich, Joshi, Nelson, Genel et al. (2021) — Quenched fractions in the IllustrisTNG simulations: the roles of AGN feedback, environment, and pre-processing

MNRAS 500, 4004–4024 (issue dated 2021; online 4 Dec 2020). DOI 10.1093/mnras/staa3006. 11 authors. Read: arXiv:2008.00005v2 (21 pp.).
**Reading status: partial.** Read abstract, §2 (methods and definitions, pp. 3–4) and §3.1 (pp. 4–6) on 2 Nov 2026. Not yet read: §3.2–4.5 (quenched fractions vs time and host mass, phase space, pre-processing), conclusions, appendix A (resolution).

*Bibliographic note:* the candidate list gave year 2020; the issue year is 2021 (online 2020). Citation key `donnari2021`. A companion paper (Donnari et al. 2021b, MNRAS, DOI 10.1093/mnras/stab1950, arXiv:2008.00004) compares quenched fractions with observations — not downloaded.

## 1. Research question
How do quenched fractions in TNG100/TNG300 depend on stellar mass, environment (host mass, cluster-centric distance, infall time) and time (z ≤ 0.5), and how much of satellite quenching comes from AGN feedback vs environmental "pre-processing" in earlier hosts (abstract)?

## 2. Data
TNG100 and TNG300; galaxies with M★ = 10⁹–10¹² M☉ (≥ 1000 star particles in TNG100); hosts M200c > 10¹³ M☉ (TNG100: 182 hosts, 2,857 satellites in them; 10,942 centrals overall) (§2.2, Table 1, p. 4–5). Non-cosmological subhaloes removed (SubhaloFlag logic).

## 3. Methodology (definitions to note)
- **Stellar mass and SFR measured within 2 × stellar half-mass radius**, SFR "instantaneous" from gas cells (p. 4). (Our catalogue `SubhaloSFR` and `SubhaloMassType` are whole-subhalo values; `SubhaloSFRinRad` matches their aperture.)
- **SFR = 0 (below resolution)** replaced by a random value in 10⁻⁵–10⁻⁴ M☉/yr (p. 4).
- **Quenched = SFR more than 1 dex below the star-forming main sequence**, found by iterative median in 0.2-dex mass bins, linear fit in 10⁹–10¹⁰·² M☉ and extrapolated above (p. 4).
- At low z this MS-based definition is **equivalent to a fixed sSFR ≤ 10⁻¹¹ yr⁻¹ to within a few percentage points** in quenched fraction; choices in fitting the MS can change fractions by **10–20 percentage points** in low-statistics regimes; results at z ≲ 1 robust to better than 10 % to the definition (p. 4).

## 4. Machine learning
None.

## 5. Findings (abstract and §3.1)
- Quenched fraction ~70–90 % for centrals and satellites above ~10¹⁰·⁵ M☉, regardless of host mass, time (0 ≤ z ≤ 0.5), distance or infall time: mass quenching by AGN feedback.
- Low-mass centrals (≲ 10¹⁰ M☉) are rarely quenched (< ~5–8 %), while low-mass satellites in groups and clusters reach ~80 % (p. 5).
- Within TNG "there are no secular or internal, population-wide quenching mechanisms other than AGN feedback" (p. 5).
- ~30 % of quenched group/cluster satellites were already quenched before infall into their current host (pre-processing); low-mass satellites accreted > 4–6 Gyr ago are almost all passive (abstract).
- Some low-mass "centrals" could be backsplash galaxies (footnote, p. 5).

## 6. Limitations
z ≤ 0.5 and host-centred; quenched fractions, not individual predictions; definition of satellite extended in time.

## 7. Relevance to our Capstone
- **Directly supports the 10⁻¹¹ yr⁻¹ threshold at our redshifts** as equivalent (within a few points) to the MS − 1 dex definition, which becomes our main robustness alternative.
- **Aperture matters:** using `SubhaloSFRinRad` and a matching aperture mass is a meaningful robustness check (already planned).
- Low-mass satellites are where environment dominates: supports a central/satellite split and host-mass feature.
- Pre-processing implies that satellite history matters; our snapshot-78 host mass captures only the current host. Time since infall would be a candidate extension (needs tree history).
- Backsplash galaxies: a "central" at 78 can be a former satellite; a limitation to state.

## 8. Methods worth investigating
Iterative MS fit in mass bins; aperture-consistent SFR/M★; minimum 10 galaxies per bin when reporting fractions.

## 9. Differences from our project
Population fractions at fixed epochs, focus on groups and clusters; no prediction.

## 10. Key locations
Definitions §2.3–2.4 p. 4; sample Table 1 p. 5; Fig. 1 p. 5 (quenched fraction vs M★ for centrals and satellites).
