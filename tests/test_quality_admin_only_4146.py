"""#4146: the website quality pages' data is for admins only.

An anonymous request gets 401 on every ``/api/jurisdiction-mapping`` route and 404 on the old public file, in both API
apps, on every path that leads to a static folder. No database: the guard answers before a route runs.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from api.admin_only_files import is_admin_only_file

ROOT = Path(__file__).resolve().parents[1]
FILE = "jurisdiction_mapping_quality.json"
ROUTES = (
    "/api/jurisdiction-mapping/missing-youtube-channel",
    "/api/jurisdiction-mapping/quality-snapshot",
    "/api/jurisdiction-mapping/unmapped",
    "/api/jurisdiction-mapping/youtube-channel-coverage",
    "/api/jurisdiction-mapping/youtube-channel-diagnostics",
    "/api/jurisdiction-mapping/youtube-state-rollup",
)
PUBLIC_PATHS = (
    f"/data/{FILE}",
    f"/static/data/{FILE}",
    f"/{FILE}",
    f"/data/{FILE}/",
    f"/data//{FILE}",
    f"/data/{FILE.upper()}",
    f"/data/{FILE.replace('_', '%5F')}",
)


@pytest.fixture(scope="module")
def main_app():
    import api.main as m

    return m.app


@pytest.fixture(scope="module")
def client(main_app) -> TestClient:
    return TestClient(main_app)  # no ``with``: startup would open the database


def _mapping_routes(app) -> list[str]:
    return sorted({r.path for r in app.routes if getattr(r, "path", "").startswith("/api/jurisdiction-mapping")})


def test_the_list_above_is_every_route_on_the_router(main_app) -> None:
    assert _mapping_routes(main_app) == sorted(ROUTES)


@pytest.mark.parametrize("path", ROUTES)
def test_an_anonymous_request_gets_401(client: TestClient, path: str) -> None:
    # entity and state_code are valid on every route, so the 401 is the guard and not a parameter error.
    r = client.get(path, params={"entity": "county", "state_code": "AL"})
    assert r.status_code == 401, r.text


@pytest.mark.parametrize("path", ROUTES)
def test_a_signed_in_non_admin_gets_403(main_app, client: TestClient, path: str) -> None:
    from api.auth import require_auth

    main_app.dependency_overrides[require_auth] = lambda: SimpleNamespace(is_admin=False, email="reader@example.org")
    try:
        r = client.get(path, params={"entity": "county", "state_code": "AL"})
    finally:
        main_app.dependency_overrides.pop(require_auth)
    assert r.status_code == 403, r.text


def test_an_admin_reads_the_snapshot_and_it_is_never_stored(
    main_app, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from api.auth import require_admin
    from api.routes import jurisdiction_mapping as jm

    saved = tmp_path / FILE
    monkeypatch.setattr(jm, "QUALITY_SNAPSHOT_PATH", saved)
    main_app.dependency_overrides[require_admin] = lambda: SimpleNamespace(is_admin=True, email="admin@example.org")
    try:
        missing = client.get("/api/jurisdiction-mapping/quality-snapshot")
        saved.write_text('{"summary_by_type": []}', encoding="utf-8")
        found = client.get("/api/jurisdiction-mapping/quality-snapshot")
    finally:
        main_app.dependency_overrides.pop(require_admin)
    assert missing.status_code == 404
    assert found.status_code == 200
    assert found.json() == {"summary_by_type": []}
    assert found.headers["cache-control"] == "private, no-store"
    # Signed out again, the same address gives nothing: no cache kept the admin's answer.
    assert client.get("/api/jurisdiction-mapping/quality-snapshot").status_code == 401


def test_no_mapping_route_is_in_the_shared_cache() -> None:
    from api.main import response_cache_config

    assert [p for p in ROUTES if response_cache_config.matches(p)] == []


@pytest.mark.parametrize("path", PUBLIC_PATHS)
def test_the_file_is_404_in_the_main_app(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


def test_the_file_is_404_in_the_other_app_and_both_install_the_guard(main_app) -> None:
    from api.admin_only_files import AdminOnlyFilesMiddleware
    from api.app import app as other_app

    other = TestClient(other_app)
    assert [p for p in PUBLIC_PATHS if other.get(p).status_code != 404] == []
    # A checkout without the file would answer 404 anyway, so check the guard is there as well.
    for app in (main_app, other_app):
        assert AdminOnlyFilesMiddleware in [m.cls for m in app.user_middleware]


def test_the_guard_answers_before_a_static_folder_that_holds_the_file(tmp_path: Path) -> None:
    """The real danger: an old copy still on disk under the mounts and the page fallback."""
    from fastapi import FastAPI
    from fastapi.responses import FileResponse

    from api.admin_only_files import AdminOnlyFilesMiddleware
    from api.static_cache import CachedStaticFiles

    (tmp_path / FILE).write_text('{"secret": 1}', encoding="utf-8")
    (tmp_path / "manifest.json").write_text("{}", encoding="utf-8")

    def build(guarded: bool) -> TestClient:
        app = FastAPI()
        app.mount("/data", CachedStaticFiles(directory=tmp_path))

        @app.get("/{full_path:path}")
        def fallback(full_path: str) -> FileResponse:
            return FileResponse(tmp_path / FILE)

        if guarded:
            app.add_middleware(AdminOnlyFilesMiddleware)
        return TestClient(app)

    assert build(False).get(f"/data/{FILE}").status_code == 200  # without the guard it leaks
    guarded = build(True)
    for path in PUBLIC_PATHS:
        r = guarded.get(path)
        assert r.status_code == 404, path
        assert "secret" not in r.text
        assert r.headers["cache-control"] == "no-store"
    assert guarded.get("/data/manifest.json").status_code == 200


def test_other_files_are_not_refused() -> None:
    assert not is_admin_only_file("/data/census-map/manifest.json")
    assert not is_admin_only_file("/api/jurisdiction-mapping/quality-snapshot")


def test_the_export_writes_outside_every_served_folder() -> None:
    from ingestion.jurisdictions.mapping import export_quality_json, snapshot

    out = export_quality_json.OUT
    assert out == snapshot.QUALITY_SNAPSHOT_PATH
    for served in ("web_app", "api"):
        assert not out.is_relative_to(ROOT / served)
    assert subprocess.run(["git", "check-ignore", "-q", str(out)], cwd=ROOT, check=False).returncode == 0


def test_nginx_refuses_the_file_before_any_location() -> None:
    conf = (ROOT / ".huggingface" / "nginx.conf").read_text(encoding="utf-8")
    rule = re.search(r'if \(\$uri ~\* "([^"]+)"\) \{\s*return 404;\s*\}', conf)
    assert rule, "no 404 rule for the quality file in .huggingface/nginx.conf"
    for path in (f"/data/{FILE}", f"/static/data/{FILE}", f"/{FILE}"):
        assert re.search(rule.group(1), path, re.IGNORECASE)
    assert not re.search(rule.group(1), "/data/census-map/manifest.json")
    server = conf.index("listen 7860;")
    assert server < rule.start() < conf.index("location ", server)


def test_the_hugging_face_deploy_leaves_the_file_out(tmp_path: Path) -> None:
    """Runs the script's own ``git add`` line in a throwaway repository that holds an old copy."""
    script = (ROOT / "packages/hosting/scripts/huggingface/deploy-huggingface.sh").read_text(encoding="utf-8")
    lines = [ln.strip() for ln in script.splitlines() if re.match(r"\s*git add -f .*web_app/public/data/", ln)]
    assert len(lines) == 1, lines
    data = tmp_path / "web_app" / "public" / "data"
    (data / "census-map").mkdir(parents=True)
    (data / "census-map" / "manifest.json").write_text("{}", encoding="utf-8")
    (data / FILE).write_text("{}", encoding="utf-8")
    (tmp_path / ".gitignore").write_text("data/\n", encoding="utf-8")
    # A git hook runs the tests with GIT_DIR set; drop it so this stays in the throwaway repository.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def run(cmd: str) -> str:
        return subprocess.run(
            ["bash", "-c", cmd], cwd=tmp_path, env=env, check=True, capture_output=True, text=True
        ).stdout

    run("git init -q .")
    run(lines[0])
    assert run("git diff --cached --name-only").split() == ["web_app/public/data/census-map/manifest.json"]


def test_the_databricks_build_leaves_the_file_out() -> None:
    script = (ROOT / "apps/open-navigator-web/build.sh").read_text(encoding="utf-8")
    excl = re.search(r"^RSYNC_EXCL=\((.*)\)$", script, re.MULTILINE)
    assert excl and f"--exclude '{FILE}'" in excl.group(1)
