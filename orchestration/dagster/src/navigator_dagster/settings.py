"""Path and runtime settings for the local Dagster code location."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def repo_root(start: Path | None = None) -> Path:
    """Return the open-navigator checkout root.

    Uses ``OPEN_NAVIGATOR_REPO_ROOT`` when set; otherwise walks up from this file
    until it finds ``dbt_project/dbt_project.yml``.
    """
    override = os.environ.get("OPEN_NAVIGATOR_REPO_ROOT")
    if override:
        return Path(override).expanduser().resolve()

    origin = (start or Path(__file__)).resolve()
    for candidate in (origin, *origin.parents):
        if (candidate / "dbt_project" / "dbt_project.yml").is_file():
            return candidate
    raise FileNotFoundError(f"Could not find dbt_project/dbt_project.yml above {origin}")


def dbt_project_dir(root: Path | None = None) -> Path:
    """Return the dbt project directory."""
    override = os.environ.get("OPEN_NAVIGATOR_DBT_PROJECT_DIR")
    if override:
        return Path(override).expanduser().resolve()
    return (root or repo_root()) / "dbt_project"


def dbt_manifest_path(project_dir: Path | None = None) -> Path:
    """Return the path to dbt's compiled ``manifest.json``."""
    return (project_dir or dbt_project_dir()) / "target" / "manifest.json"


def runner_python(root: Path | None = None) -> str:
    """Return the Python executable used to invoke existing open-navigator modules."""
    override = os.environ.get("OPEN_NAVIGATOR_PYTHON")
    if override:
        return override

    base = root or repo_root()
    venv_python = base / ".venv" / "bin" / "python"
    if venv_python.is_file():
        return str(venv_python)
    return sys.executable
