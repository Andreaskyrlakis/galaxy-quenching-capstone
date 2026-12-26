![The gas of one galaxy before and after it stops making stars](docs/images/banner.jpg)

# Forecasting galaxy quenching in IllustrisTNG

[![Watch the video](docs/images/video_button.svg)](https://youtu.be/j1xsknNWz7s)
[![Play the game](docs/images/play_button.svg)](https://andreaskyrlakis.github.io/will-it-switch-off/)
[![Read the paper](docs/images/paper_button.svg)](reports/paper.pdf)

Some galaxies stop making stars. Can machine learning see it coming one billion years ahead, and does it help to know the black hole? I test this on 15,915 galaxies of the IllustrisTNG100-1 simulation.

Andreas Kyrlakis, Advanced Data Analytics, HEC Lausanne, autumn 2026.

## Start here

| What | Where |
|---|---|
| The paper | [reports/paper.pdf](reports/paper.pdf) |
| The video, 17 minutes | [YouTube](https://youtu.be/j1xsknNWz7s) or [the file in this repository](video/galaxy_quenching_video.mp4) (73 MB, to download) |
| The results in one notebook | [notebooks/21_summary.ipynb](notebooks/21_summary.ipynb) |
| How the game is built | [reports/game_report.pdf](reports/game_report.pdf) |

## Results

| Question | Answer |
|---|---|
| Can we forecast it? | Yes. Average precision 0.701 on 3,183 test galaxies, against 0.063 for chance. |
| Does the black hole help? | Yes, a little: about 0.02 in cross-validation. |
| Is black hole mass the most useful input? | For central galaxies, yes. With satellites added, it is fourth. |

## Where things are

| Folder | What is inside |
|---|---|
| `notebooks/` | the analysis, one notebook per stage, numbered in order |
| `notebooks/tng_lab/` | the notebooks that extracted the data, run on the TNG servers |
| `src/` | code shared by the notebooks, and the extraction scripts |
| `data/` | the extracted tables ([source and licence](data/README.md)) |
| `reports/` | the two reports, the figures and the result tables |
| `docs/` | the plan, the decisions, the [meaning of each column](docs/data_dictionary.md), the tools used |
| `docs/game/` | the code of the game |
| `video/` | the presentation video |
| `tests/` | automatic checks |
| `config/` | thresholds, seeds and paths |

## The notebooks

| Stage | Notebooks |
|---|---|
| Check and explore the data | 00, 01, 02 |
| First models and first black hole tests | 03, 04, 05, 06 |
| All model families | 07, 08, 09, 10, 11 |
| History, black hole energy, environment | 12, 13 |
| Final model and what it looks at | 14, 15 |
| When galaxies quench, and an earlier period | 16, 17 |
| The test set, scored once | 18 |
| Comparison with published papers | 19 |
| Figures and summary | 20, 21 |

## How it works

1. I take every star-forming galaxy of the simulation at snapshot 78 and follow it to snapshot 84, one billion years later. I keep 15,915 galaxies, and 6.3% of them have stopped making stars by then.
2. For each galaxy the model gets 17 inputs measured at snapshot 78 only: its mass, gas, size, halo, black hole and surroundings.
3. I put 20% of the galaxies aside as a test set. Galaxies of the same halo always stay on the same side.
4. I compare the model families with cross-validation on the other 80%. The final model averages gradient boosting and a neural network.
5. I score the final model once on the test set.

## Run it

You can read everything without installing anything: the notebooks are saved with their results, so they open on GitHub.

To run them you need [Python 3.12](https://www.python.org/downloads/) and git. The tables are already in `data/`, so no TNG account and no key are needed.

### 1. Download the project

```bash
git clone https://github.com/Andreaskyrlakis/galaxy-quenching-capstone.git
cd galaxy-quenching-capstone
```

### 2. Quick check, a few minutes

This installs the basic packages, runs the tests, then runs six notebooks: the data, the first models, the comparison with published papers and the summary.

```bash
pip install -r requirements.txt
python -m pytest -q
python run_all.py --only 00 01 02 03 19 21
```

### 3. Everything, about two hours

The other notebooks need PyTorch, TensorFlow and a few more packages, which are a large download.

```bash
pip install -r requirements-extra.txt --extra-index-url https://download.pytorch.org/whl/cpu
python run_all.py --only 00 01 02 03 04 05 06 07 08 09 10 11 12 13 14 15 16 17 19 20 21
```

Two hours is the time on the course workspace (Nuvolos, 1 CPU, 4 GB of memory). `run_all.py` runs the notebooks in order and saves the results in them. You can also open one in Jupyter, but notebooks 15 and 17 need the model file that notebook 14 writes.

### What does not run again

- Notebook 18 is left out because the test set was scored only once. Its result is saved in the notebook and in `reports/tables/`.
- The extraction (`notebooks/tng_lab/`) needs the 443 GB merger tree, which exists only on the TNG servers. The extracted tables are in `data/raw/`.

[docs/reproducibility_plan.md](docs/reproducibility_plan.md) gives the details.

## Data

IllustrisTNG, TNG100-1 ([Nelson et al. 2019](https://arxiv.org/abs/1812.05609)), from <https://www.tng-project.org/data/>.
