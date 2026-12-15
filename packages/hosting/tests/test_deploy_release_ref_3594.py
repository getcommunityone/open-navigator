"""Deploy by release tag and bake the version into the build (#3594)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from hosting.deploy import run_deployment as rd

ROOT = Path(__file__).resolve().parents[3]
DEPLOY = ROOT / "packages" / "hosting" / "scripts" / "huggingface" / "deploy-huggingface.sh"


def test_web_step_gets_ref_and_other_steps_do_not() -> None:
    assert rd._step_argv("web", None, "v1.0.0")[-2:] == ["--ref", "v1.0.0"]
    assert "--ref" not in rd._step_argv("web", None, None)
    assert "--ref" not in rd._step_argv("database", None, "v1.0.0")


def test_job_json_records_ref(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rd, "_repo_root", lambda: tmp_path)
    job = rd.DeploymentJob(
        job_id="j1", steps=["web"], dry_run=True, status_dir=tmp_path, log_dir=tmp_path, ref="v1.0.0-rc.1"
    )
    job.flush()
    assert json.loads((tmp_path / "j1.json").read_text())["ref"] == "v1.0.0-rc.1"


def test_main_rejects_a_ref_that_is_not_a_release_tag() -> None:
    with pytest.raises(SystemExit):
        rd.main(["--job-id", "x", "--steps", "web", "--ref", "main; rm -rf /"])


def test_deploy_script_builds_the_ref_and_bakes_the_version() -> None:
    src = DEPLOY.read_text()
    assert "--ref)" in src
    assert 'git checkout "$DEPLOY_REF"' in src and "\ngit checkout main\n" not in src
    assert 'APP_VERSION=$(git describe --tags --always "${DEPLOY_REF}")' in src
    assert "s|^ARG APP_VERSION=.*|ARG APP_VERSION=${APP_VERSION}|" in src
    # The version is written into the copied Space Dockerfile, after the copy, not before it.
    assert src.index("cp Dockerfile.huggingface Dockerfile") < src.index("ARG APP_VERSION=${APP_VERSION}")


def test_space_dockerfile_passes_version_to_api_and_vite() -> None:
    df = (ROOT / "Dockerfile.huggingface").read_text()
    assert "ARG APP_VERSION=dev" in df and "ARG APP_COMMIT=" in df
    assert "VITE_APP_VERSION=${APP_VERSION}" in df and "APP_VERSION=${APP_VERSION}" in df
    # Set before the frontend build reads it.
    assert df.index("VITE_APP_VERSION=${APP_VERSION}") < df.index("npm run build\n", df.index("CACHE_BUST_FRONTEND"))
