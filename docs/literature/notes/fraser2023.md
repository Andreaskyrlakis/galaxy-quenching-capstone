# Fraser, Tojeiro & Chittenden (2023) — Applying unsupervised learning to resolve evolutionary histories and explore the galaxy–halo connection in IllustrisTNG

MNRAS 522, 5758–5774. DOI 10.1093/mnras/stad015. Read: arXiv:2112.12516v3 (19 pp.).
**Reading status: partial.** Read the abstract, §3 start (data extraction, pp. 3–4), and the conclusion (§6, pp. 16–17) on 2 Nov 2026; method lines on GMM, NMF and PCA located by keyword search. Not read in full: §2 method details, §4–5 results and discussion.

*Bibliographic correction:* full title adds "and explore the galaxy–halo connection in IllustrisTNG".

## 1. Research question
Can unsupervised clustering (Gaussian Mixture Models) of compressed star-formation and metallicity histories identify TNG100 galaxy sub-populations with distinct evolutionary and halo-assembly histories, better than clustering on colours (abstract)?

## 2. Data
TNG100; **12,535 galaxies with log M★ > 9.5 at z = 0** (p. 3–4); ages and metallicities of star particles within two effective radii; star-formation histories in 100 linear lookback-time bins; histories along the main progenitor branch.

## 3. Methodology
Non-negative matrix factorisation (NMF) to compress histories (chosen over PCA because of non-negativity); GMM clustering, number of clusters chosen with BIC and other metrics; PCA and Monte-Carlo resampling to test whether clusters are distinct (keyword lines 214–454).

## 4. Machine learning
Unsupervised only (NMF, GMM, PCA). No prediction or train/test split.

## 5. Findings (abstract and conclusion)
Star-formation and metallicity histories are indispensable to recover populations with distinct histories; colours alone fail. Red-sequence galaxies split into a lower-mass satellite-dominated quiescent group and a higher-mass central-dominated group with higher ex-situ fraction and not fully quenched SFH; a post-starburst-like cluster is found.

## 6. Limitations
Requires particle-level histories (heavy extraction); clusters depend on representation and number of components; descriptive.

## 7. Relevance to our Capstone
- Course block on **PCA, GMM and clustering** (late November): a small unsupervised step on our snapshot-78 features (for example GMM on standardised features, or PCA to show correlation structure) would draw on later course material without new data.
- Shows the value of history features; ours would be limited to catalogue quantities at earlier snapshots via the tree (for example SFR at snapshot 72) — an optional extension, not in the current plan.
- The repository (tsfraser/FraserTojeiroChittendenPaper) is listed for inspection in `code_and_data_review.md`.

## 8. Methods worth investigating
PCA on standardised features to describe collinearity; GMM with BIC; checking cluster distinctness by resampling.

## 9. Differences from our project
Unsupervised, z = 0 histories; no future target.

## 10. Key locations
Abstract p. 1; data extraction §3.1 p. 3–4; conclusion §6 p. 16–17.
