"""Tests for src/notebook_tools.py, on small synthetic data (no TNG files needed)."""
import json

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV

from src.notebook_tools import find_project, nested_score, save_result, score_and_save


def _synthetic(n=600, seed=0):
    rng = np.random.default_rng(seed)
    features = pd.DataFrame({"a": rng.normal(size=n), "b": rng.normal(size=n)})
    target = pd.Series((features["a"] + 0.5 * rng.normal(size=n) > 1.2).astype(int))
    groups = pd.Series(rng.integers(0, 150, size=n))
    return features, target, groups


def test_find_project_searches_sub_folders(tmp_path):
    project = tmp_path / "my-project"
    (project / "config").mkdir(parents=True)
    (project / "config" / "project_config.json").write_text(json.dumps({}))
    assert find_project(tmp_path) == project          # like Nuvolos: started one level above
    assert find_project(project / "config") == project  # started inside the project


def test_nested_score_is_better_than_chance_and_reproducible():
    features, target, groups = _synthetic()
    search = GridSearchCV(LogisticRegression(max_iter=500), {"C": [0.1, 1.0]},
                          scoring="average_precision")
    first = nested_score(search, features, target, groups, seed=1)
    second = nested_score(search, features, target, groups, seed=1)
    assert first["average_precision"] > target.mean() + 0.2
    assert first["part_scores"] == second["part_scores"]
    assert len(first["settings_per_part"]) == 5


def test_save_result_replaces_the_same_model(tmp_path):
    result = {"average_precision": 0.5, "spread": 0.01, "settings_per_part": [], "seconds": 1}
    save_result(tmp_path, "07", "logistic", "linear", result)
    save_result(tmp_path, "07", "logistic", "linear", {**result, "average_precision": 0.6})
    save_result(tmp_path, "07", "naive bayes", "probabilistic", result)
    table = pd.read_csv(tmp_path / "reports" / "tables" / "tab07_all_models.csv", dtype={"notebook": str})
    assert len(table) == 2
    assert table.loc[table["model"] == "logistic", "average_precision"].item() == 0.6


def test_score_and_save_scores_saves_and_reports(tmp_path, capsys):
    features, target, groups = _synthetic()
    search = GridSearchCV(LogisticRegression(max_iter=500), {"C": [0.1, 1.0]},
                          scoring="average_precision")
    result = score_and_save(search, features, target, groups, 1, tmp_path, "09", "logistic", "test")
    table = pd.read_csv(tmp_path / "reports" / "tables" / "tab07_all_models.csv", dtype={"notebook": str})
    assert table["model"].tolist() == ["logistic"]
    assert table["average_precision"].item() == round(result["average_precision"], 4)
    assert "part 5:" in capsys.readouterr().out
