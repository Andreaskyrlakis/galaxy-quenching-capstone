# Declaration of tools and attribution (Requirements 5 and 6)

## Generative AI tools

| Tool | What it was asked to do | What I checked |
|---|---|---|
| Claude Code (Anthropic) | Pre-audit scripts for data feasibility (not part of this repository) and explanations of the TNG JupyterLab | — |
| Claude Code (Anthropic) | Read-only inspection of the TNG JupyterLab; first version of the repository structure, `config/project_config.json`, `src/config.py`, `src/tng_extraction.py`, `src/preprocessing.py`, `tests/`, `notebooks/00_environment_check.ipynb`, README files and `docs/` | I re-read all of it, changed it and can explain it |
| Claude Code (Anthropic) | Copy of the extraction code to the TNG Lab and `--validate` run; bibliographic verification (Crossref, arXiv API), download and reading of 11 papers, structured notes, synthesis, BibTeX, review of 8 public repositories (no code copied), `docs/project_status.md`, `docs/decision_log.md` | I read everything and checked the sources |
| Claude Code (Anthropic) | Notebooks 01 to 21 and the TNG Lab notebooks: help writing the cells and the figures, corrections, checks for errors and data leakage | I re-read all of it, changed it and can explain it |
| Claude Code (Anthropic) | The game (`docs/game`, `src/game_galaxies.py`, `src/tng_game_render.py`, `src/game_assets.py`): code written from my instructions, then simplified at my request | I tested the game and decided the corrections |
| Claude Code (Anthropic) | Presentation: code of the slides (not part of this repository), draft of the recording script, and editing of the video (cuts, subtitles, music and sounds) | I recorded my own voice, decided the changes and chose the final version |
| ChatGPT (OpenAI) | Explanations of the TNG JupyterLab in plain French (no code) | — |

All results come from code in this repository that I ran.

## Code from other sources

| Where | Source | Licence | Note |
|---|---|---|---|
| `src/tng_extraction.py`, `track_descendant` | Method described by the TNG team: follow `DescendantID` and locate rows by ID differences inside a tree (TNG forum topics 539 and 916; offsets logic of `illustris_python/sublink.py`) | illustris_python: BSD 2-Clause | Idea only, no code copied; written for this project |
| Unit conversions | TNG specifications page (field units) | — | Constants, not code |

## Libraries used as intended (no attribution needed, Requirement 6.2)

numpy, pandas, scipy, scikit-learn, matplotlib, h5py, illustris_python (TNG official package, used only in the TNG JupyterLab), pytest, nbclient.
