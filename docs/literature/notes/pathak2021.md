# Pathak, Belli & Weinberger (2021) — Quenching, Mergers, and Age Profiles for z = 2 Galaxies in IllustrisTNG

ApJ Letters 916, L23. DOI 10.3847/2041-8213/ac13a7. Read: arXiv:2105.02234v3 (10 pp.).
**Reading status: partial.** Read pages 1–4 (abstract, introduction, data and sample selection, sizes) on 2 Nov 2026. Not yet read: age profiles and merger analysis (pp. 4–8), conclusions.

*Bibliographic correction:* full title "Quenching, Mergers, and Age Profiles for z = 2 Galaxies in IllustrisTNG".

## 1. Research question
What are the physical properties (sizes, age profiles, merger histories) of young quiescent galaxies at z = 2 in TNG100, and are mergers needed to quench them (abstract)?

## 2. Data
TNG100-1 **through the web API** (p. 2); z = 2 snapshot; 1,045 galaxies with M★ ≥ 10¹⁰·⁵ M☉; 850 star-forming / 195 quiescent using **sSFR averaged over the last 100 Myr < 10⁻¹⁰·⁵ yr⁻¹** (an order of magnitude below the z ≈ 2 main sequence); young quiescent = mass-weighted age < 1.15 Gyr (41 galaxies), chosen by abundance matching to observations (p. 2).

## 3. Methodology
Star formation histories from star particles (100-Myr bins); half-light radii in U and V bands from particle photometry; age gradients; merger histories from SubLink.

## 4. Machine learning
None.

## 5. Findings (abstract)
More than half of young quiescent galaxies show positive age gradients from recent central starbursts triggered by significant mergers, but a sizeable population quenched without significant mergers; young quiescent galaxies are not unusually compact in TNG, in tension with observations.

## 6. Limitations
z = 2 only; massive galaxies only; small quiescent sample; particle-level data required.

## 7. Relevance to our Capstone
Low scientific overlap (redshift, mass range, question). Useful as **reproducibility example**: code public on GitHub under **GPL-2.0** (github.com/pathakde/Pathak_2021) and data on Zenodo (DOI 10.5281/zenodo.5093727) (p. 2–3); data obtained through the web API. A precedent for an "obtain data by API + archive the derived data on Zenodo" route (Requirement 4.15).
GPL-2.0 is a copyleft licence: copying its code into our repository would impose GPL terms; take ideas only.

## 8. Methods worth investigating
SFR averaged over 100 Myr rather than instantaneous (a robustness idea if we ever read particle data; not planned).

## 9. Differences from our project
High redshift, massive galaxies, structural question; no prediction.

## 10. Key locations
Code/data footnote p. 2; sample selection §2.2 p. 2.
