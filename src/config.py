"""Load the project configuration and resolve repository-relative paths.

Every notebook and script reads its settings from config/project_config.json
through this module, so a choice (threshold, seed, path) is made in one place.
"""
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = REPO_ROOT / "config" / "project_config.json"


def load_config(path=CONFIG_FILE):
    """Return the configuration as a dictionary."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def repo_path(relative):
    """Turn a path written relative to the repository root into an absolute Path."""
    return REPO_ROOT / relative
