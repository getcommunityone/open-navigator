"""Where the website quality snapshot lives: written by ``export_quality_json``, read by the admin API (#4146).

Outside ``web_app/public`` on purpose. Everything in that folder is served to the public and shipped by the deploys.
``data/`` is ignored by git and is never served.
"""

from __future__ import annotations

from pathlib import Path

# Repo root (…/packages/ingestion/src/ingestion/jurisdictions/mapping/<this>).
_ROOT = Path(__file__).resolve().parents[6]

QUALITY_SNAPSHOT_PATH = _ROOT / "data" / "admin" / "jurisdiction_mapping_quality.json"
