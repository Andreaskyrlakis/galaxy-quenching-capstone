"""The galaxies of the galaxy game (one per choice of size x gas x black-hole wind, plus a quencher).

Pool: training galaxies only (the test set stays untouched), followed without problem from
snapshot 72 to 84 (7 snapshots found in the Lab 03 history, status "ok" in the Lab 04 path).
Boxes: mass tertiles x gas-fraction tertiles of the pool at snapshot 78, x wind mode on/off,
x place (central, or satellite orbiting a bigger galaxy).
In each box the film shows the most typical galaxy: the one closest to the box median in
(log mass, log gas fraction), after scaling both by their spread in the pool.

The model's chance of quenching for each galaxy is its out-of-part probability, as in
notebook 14 cell 5: the average of the HGB and MLP of the part that never saw the galaxy,
with the Optuna settings saved in reports/tables/tab07_all_models.csv.

Usage, from the repository root:
    python -m src.game_galaxies           # writes data/game/game_galaxies.csv and game_pool.csv
"""
import ast
from pathlib import Path

import numpy as np
import pandas as pd

from src.features import FINAL_INPUTS, load_final_table
from src.notebook_tools import grouped_parts, load_project

# Block map of this file:
#   0. SETTINGS            the labels of the boxes (size, gas, wind, place)
#   1. DATA                saved_settings(): the Optuna settings saved by notebook 14
#   2. DATA PROCESSING     out_of_part_probability(), build_pool(), pick(): the model's chances,
#                          the pool of training galaxies, the boxes and the galaxy shown in each box
#   4. WRITING THE FILES   main(): writes game_galaxies.csv and game_pool.csv
#   5. RUNNING THE SCRIPT

# =====================================================================
# 0. SETTINGS
# =====================================================================
# The words the game uses for each choice. Their order matters: it is the order of
# the tertiles (small to large, little to lots of gas) and of the yes/no flags.
SIZE = ["small", "medium", "large"]
GAS = ["little gas", "some gas", "lots of gas"]
WIND = ["quiet", "blowing wind"]
PLACE = ["alone", "orbiting a bigger galaxy"]      # central or satellite of its group at snapshot 78


# =====================================================================
# 1. DATA: the model settings saved by notebook 14
# =====================================================================
# I do not tune the models again: I read back the Optuna settings that notebook 14
# found for each of the 5 outer parts, so the probabilities match the notebook.
def saved_settings(project, model):
    """Optuna settings of the 5 outer parts saved by notebook 14 for one model."""
    table = pd.read_csv(project / "reports" / "tables" / "tab07_all_models.csv", dtype={"notebook": str})
    # the row of notebook 14 for this model
    row = table[(table["notebook"] == "14") & (table["model"] == model)].iloc[0]
    # the settings are saved as text; I turn them back into a Python list
    return ast.literal_eval(row["settings"])


# =====================================================================
# 2. DATA PROCESSING: the model's chances, the pool and the boxes
# =====================================================================
# I score every training galaxy with the models that never saw it, keep the galaxies
# followed cleanly from snapshot 72 to 84, cut them into boxes and pick one per box.
def out_of_part_probability(project, seed, X, y, halo):
    """Notebook 14 cell 5, raw part only: each training galaxy scored by the pair that never saw it."""
    # I import the learning libraries here, only when this function runs
    import optuna
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    hgb_parts = saved_settings(project, "gradient boosting, Optuna, 17 inputs")
    mlp_parts = saved_settings(project, "neural network, Optuna, 17 inputs")

    def hgb_from(trial):
        """Gradient boosting model built with the settings of one Optuna trial."""
        return HistGradientBoostingClassifier(
            learning_rate=trial.suggest_float("learning_rate", 0.01, 0.3, log=True),
            max_leaf_nodes=trial.suggest_int("max_leaf_nodes", 8, 64, log=True),
            min_samples_leaf=trial.suggest_int("min_samples_leaf", 10, 200, log=True),
            l2_regularization=trial.suggest_float("l2_regularization", 1e-4, 10, log=True),
            max_features=trial.suggest_float("max_features", 0.4, 1.0),
            class_weight=trial.suggest_categorical("class_weight", [None, "balanced"]),
            max_iter=500, early_stopping=True, random_state=seed)

    def mlp_from(trial):
        """Neural network (after scaling the inputs) built with the settings of one Optuna trial."""
        n_layers = trial.suggest_int("n_layers", 1, 3)
        layers = tuple(trial.suggest_int(f"width_{i + 1}", 8, 128, log=True) for i in range(n_layers))
        network = MLPClassifier(
            hidden_layer_sizes=layers,
            alpha=trial.suggest_float("alpha", 1e-5, 1e-1, log=True),
            learning_rate_init=trial.suggest_float("learning_rate_init", 1e-4, 1e-2, log=True),
            batch_size=trial.suggest_categorical("batch_size", [64, 128, 256]),
            early_stopping=True, max_iter=500, random_state=seed)
        # I scale the inputs so they all weigh the same for the network
        return make_pipeline(StandardScaler(), network)

    probability = np.zeros(len(y))  # one chance per training galaxy, filled part by part
    # 5 parts that keep the galaxies of the same halo together
    for part, (learn, check) in enumerate(grouped_parts(seed, n_parts=5).split(X, y, halo)):
        # FixedTrial replays the settings saved for this part
        hgb = hgb_from(optuna.trial.FixedTrial(hgb_parts[part])).fit(X.iloc[learn], y.iloc[learn])
        mlp = mlp_from(optuna.trial.FixedTrial(mlp_parts[part])).fit(X.iloc[learn], y.iloc[learn])
        # I average the two models, only on the galaxies this part never learned from
        probability[check] = (hgb.predict_proba(X.iloc[check])[:, 1] + mlp.predict_proba(X.iloc[check])[:, 1]) / 2
    return probability


def build_pool(project, config, galaxies):
    """Training galaxies with the final inputs, their out-of-part probability and the pool flag."""
    from sklearn.metrics import average_precision_score

    seed = config["modelling"]["random_seed"]
    table = load_final_table(project, config, galaxies)
    train = table[table["set"] == "train"].reset_index(drop=True)  # I keep only the training galaxies
    X, y, halo = train[FINAL_INPUTS], train["quenched"], train["initial_host_group_id"]
    train["model_probability"] = out_of_part_probability(project, seed, X, y, halo)
    print(f"Out-of-part average precision: {average_precision_score(y, train['model_probability']):.3f} "
          f"(notebook 14: 0.745 as a mean over parts)")

    # how many of the 7 history snapshots were found
    history = pd.read_csv(project / config["paths"]["history_table"],
                          usecols=["initial_subfind_id", "history_snapshots_found"])
    train = train.merge(history, on="initial_subfind_id", how="left", validate="one_to_one")
    # 7 of 7 found, and a clean path
    in_pool = (train["history_snapshots_found"] == 7) & (train["status_path"] == "ok")
    return train[in_pool].reset_index(drop=True)


def pick(pool):
    """Assign boxes, then the most typical galaxy and the real quenched share of each box."""
    pool = pool.copy()
    # mass tertiles: a third of the pool in each size
    pool["size"] = pd.qcut(pool["log_mass"], 3, labels=SIZE).astype(str)
    pool["gas"] = pd.qcut(pool["log_gas_fraction"], 3, labels=GAS).astype(str)  # gas-fraction tertiles
    pool["wind"] = np.where(pool["kinetic_mode_on"] == 1, WIND[1], WIND[0])
    pool["place"] = np.where(pool["is_central"] == 1, PLACE[0], PLACE[1])
    # spread in the pool, so mass and gas weigh the same
    spread = pool[["log_mass", "log_gas_fraction"]].std()

    def describe(star, role, box):
        """One output row: the chosen galaxy and the facts of its whole box."""
        return {
            "size": star["size"], "gas": star["gas"], "wind": star["wind"], "place": star["place"], "role": role,
            "initial_subfind_id": int(star["initial_subfind_id"]),
            "box_galaxies": len(box),
            "box_quenched": int(box["quenched"].sum()),
            "box_quenched_share": round(float(box["quenched"].mean()), 4),
            "box_mean_model_probability": round(float(box["model_probability"].mean()), 4),
            "small_box": bool(len(box) < 20),
            "log_mass": round(float(star["log_mass"]), 3),
            "log_gas_fraction": round(float(star["log_gas_fraction"]), 3),
            "log_ssfr": round(float(star["log_ssfr"]), 3),
            "is_central": int(star["is_central"]),
            "kinetic_mode_on": int(star["kinetic_mode_on"]),
            "model_probability": round(float(star["model_probability"]), 4),
            "quenched": int(star["quenched"]),
            "subfind_id_84": int(star["descendant_subfind_id"]),
        }

    def most_typical(galaxies):
        """The galaxy closest to the box median in (log mass, log gas fraction), scaled by the spread."""
        centre = galaxies[["log_mass", "log_gas_fraction"]].median()
        # squared distance in units of spread
        distance = (((galaxies[["log_mass", "log_gas_fraction"]] - centre) / spread) ** 2).sum(axis=1)
        return galaxies.loc[distance.idxmin()]

    rows = []
    for _, box in pool.groupby(["size", "gas", "wind", "place"]):  # one box per size x gas x wind x place
        # only galaxies with every input can be chosen
        complete = box.dropna(subset=FINAL_INPUTS + ["model_probability"])
        rows.append(describe(most_typical(complete), "typical", box))
        # extra (not in the spec's 18): the most typical galaxy among those of the box that really quench,
        # so that the game can also show the other fate when the typical galaxy keeps forming stars
        quenchers = complete[complete["quenched"] == 1]
        if rows[-1]["quenched"] == 0 and len(quenchers):
            rows.append(describe(most_typical(quenchers), "typical_quencher", box))
        # and the other way round: when the typical galaxy itself switches off, the most typical one that does not
        keepers = complete[complete["quenched"] == 0]
        if rows[-1]["role"] == "typical" and rows[-1]["quenched"] == 1 and len(keepers):
            rows.append(describe(most_typical(keepers), "typical_keeper", box))
    # the natural order of the labels, to sort the rows
    order = {name: k for k, name in enumerate(SIZE + GAS + WIND + PLACE)}
    out = pd.DataFrame(rows)
    # I sort the boxes in that natural order (the role column alphabetically)
    return out.sort_values(["size", "gas", "wind", "place", "role"], key=lambda c: c.map(order) if c.name != "role" else c).reset_index(drop=True), pool


# =====================================================================
# 4. WRITING THE FILES: the chosen galaxies and the pool
# =====================================================================
# main() runs the steps above and saves two tables in data/game/: the galaxies the
# game shows, and the whole pool (for the counts and the map of the game).
def main():
    """Build the pool, choose the galaxies and write game_galaxies.csv and game_pool.csv."""
    project, config, galaxies = load_project(Path(__file__).resolve().parent)
    pool = build_pool(project, config, galaxies)
    chosen, pool = pick(pool)
    out_dir = project / "data" / "game"
    out_dir.mkdir(parents=True, exist_ok=True)
    chosen.to_csv(out_dir / "game_galaxies.csv", index=False)
    pool[["initial_subfind_id", "size", "gas", "wind", "place", "log_mass", "log_gas_fraction", "kinetic_mode_on",
          "quenched", "model_probability"]].to_csv(out_dir / "game_pool.csv", index=False, float_format="%.5g")
    print(f"Pool: {len(pool):,} training galaxies, {pool['quenched'].mean():.1%} quenched")
    print(chosen[["size", "gas", "wind", "place", "role", "initial_subfind_id", "box_galaxies", "box_quenched_share",
                  "model_probability", "quenched"]].to_string(index=False))


# =====================================================================
# 5. RUNNING THE SCRIPT
# =====================================================================
# Run from the repository root: python -m src.game_galaxies
if __name__ == "__main__":
    main()
