"""Small helpers shared by the project notebooks (01 onwards).

They hold the code that every notebook would otherwise repeat: finding the
project folder, loading the training galaxies, building the grouped parts,
scoring a model with nested cross-validation and saving the result.
"""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedGroupKFold

# The nine inputs used by every model of notebooks 03 to 11 (all measured at snapshot 78).
INPUTS = ["log_mass", "log_ssfr", "log_gas_fraction", "log_size", "log_halo_mass",
          "log_bh_mass", "log_bh_growth", "no_black_hole", "is_central"]
BLACK_HOLE_INPUTS = ["log_bh_mass", "log_bh_growth", "no_black_hole"]


def find_project(start=None):
    """Return the project folder, i.e. the folder that contains config/project_config.json.

    Nuvolos starts notebooks in /files, so the current folder, its parents and its
    direct sub-folders are all searched.
    """
    start = Path.cwd() if start is None else Path(start)
    for folder in [start, *start.parents, *start.glob("*/")]:
        if (folder / "config" / "project_config.json").exists():
            return folder
    raise FileNotFoundError("No folder with config/project_config.json found near " + str(start))


def load_project(start=None):
    """Return (project folder, configuration, prepared galaxy table)."""
    project = find_project(start)
    config = json.loads((project / "config" / "project_config.json").read_text())
    galaxies = pd.read_csv(project / config["paths"]["processed_dir"] / "galaxies_prepared.csv")
    return project, config, galaxies


def grouped_parts(seed, n_parts=5):
    """The grouped, stratified parts used everywhere (same seed, so the same parts)."""
    return StratifiedGroupKFold(n_splits=n_parts, shuffle=True, random_state=seed)


def nested_score(search, features, target, groups, seed):
    """Score a tuned model honestly with nested cross-validation.

    `search` is a scikit-learn search object (GridSearchCV or RandomizedSearchCV)
    without its `cv` argument set. For each of the 5 outer parts, the search is tuned
    on the other 4 parts only (with 3 inner grouped parts) and then scored on the
    outer part, which the tuning never saw.
    """
    outer = grouped_parts(seed, n_parts=5)
    scores, settings = [], []
    start = time.perf_counter()
    for learn_rows, check_rows in outer.split(features, target, groups):
        tuned = clone(search).set_params(cv=grouped_parts(seed, n_parts=3))
        tuned.fit(features.iloc[learn_rows], target.iloc[learn_rows], groups=groups.iloc[learn_rows])
        probability = tuned.predict_proba(features.iloc[check_rows])[:, 1]
        scores.append(average_precision_score(target.iloc[check_rows], probability))
        settings.append(tuned.best_params_)
    return {
        "average_precision": float(np.mean(scores)),
        "spread": float(np.std(scores)),
        "part_scores": [round(s, 4) for s in scores],
        "settings_per_part": settings,
        "seconds": round(time.perf_counter() - start, 1),
    }


def save_result(project, notebook, model, family, result):
    """Add (or replace) one model's row in reports/tables/tab07_all_models.csv."""
    table_file = project / "reports" / "tables" / "tab07_all_models.csv"
    table_file.parent.mkdir(parents=True, exist_ok=True)
    row = pd.DataFrame([{
        "notebook": notebook,
        "model": model,
        "family": family,
        "average_precision": round(result["average_precision"], 4),
        "spread": round(result["spread"], 4),
        "settings": str(result.get("settings_per_part", "")),
        "seconds": result.get("seconds", ""),
    }])
    if table_file.exists():
        table = pd.read_csv(table_file, dtype={"notebook": str})   # keep "07", not 7
        table = table[~((table["notebook"] == notebook) & (table["model"] == model))]
        row = pd.concat([table, row], ignore_index=True)
    row.to_csv(table_file, index=False)
    return table_file


def score_and_save(search, features, target, groups, seed, project, notebook, model, family):
    """Score a tuned model with nested cross-validation, save its row and print a short report.

    This replaces the six lines that every model cell of notebooks 07 and 08 repeated.
    """
    result = nested_score(search, features, target, groups, seed)
    save_result(project, notebook, model, family, result)
    print(f"{model}: average precision {result['average_precision']:.3f} "
          f"(spread {result['spread']:.3f}, {result['seconds']} s)")
    print("Settings chosen in each part:")
    for part, settings in enumerate(result["settings_per_part"], start=1):
        shown = {name: round(value, 4) if isinstance(value, float) else value
                 for name, value in settings.items()}
        print(f"  part {part}: {shown}")
    return result
