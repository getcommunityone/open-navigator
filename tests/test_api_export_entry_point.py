"""The API-types export and Dockerfile.app serve the same app as the hosted site (#3155).

``api.main:app`` is what production runs. The export script behind
``npm run gen:api`` and ``Dockerfile.app`` must use it, so a router added to
``api/main.py`` can never be missing from the generated types or a container.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
EXPORT_SCRIPT = REPO_ROOT / "scripts" / "frontend" / "export_openapi.py"


def test_export_writes_every_route_of_the_served_app(tmp_path: Path) -> None:
    from api.main import app as served

    spec = importlib.util.spec_from_file_location("export_openapi", EXPORT_SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    out = tmp_path / "openapi.json"
    import sys

    argv = sys.argv
    sys.argv = ["export_openapi.py", "--out", str(out)]
    try:
        assert module.main() == 0
    finally:
        sys.argv = argv

    exported_paths = set(json.loads(out.read_text())["paths"])
    served_paths = set(served.openapi()["paths"])
    missing = sorted(served_paths - exported_paths)
    assert not missing, f"routes in api.main but not in the export: {missing[:10]}"


def test_dockerfile_app_runs_the_served_app() -> None:
    text = (REPO_ROOT / "Dockerfile.app").read_text()
    assert "api.main:app" in text
    assert "api.app:app" not in text
