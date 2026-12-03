"""#882: log tails served by the API never show a credential, and long-running entry points install redaction."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

import api.routes.batch_jobs as bj  # noqa: E402
import api.routes.deployments as dep  # noqa: E402

KEY = "AIza" + "B" * 30  # synthetic, shaped like a Google API key
URL_LINE = f"HTTPError 403 for url: https://www.googleapis.com/youtube/v3/search?part=id&key={KEY}"


def test_tail_lines_redacts_credentials(tmp_path: Path) -> None:
    log = tmp_path / "launch_catalog_1.log"
    log.write_text(f"ok line\n{URL_LINE}\nAuthorization: Bearer abcdefghijklmnop12345\n", encoding="utf-8")
    out = "\n".join(bj._tail_lines(log, 10))
    assert KEY not in out and "abcdefghijklmnop12345" not in out
    assert "key=***" in out and "ok line" in out


def test_launch_log_endpoint_redacts(monkeypatch, tmp_path: Path) -> None:
    log_dir = tmp_path / "data" / "cache" / "batch_jobs"
    log_dir.mkdir(parents=True)
    (log_dir / "launch_catalog_20260101_000000.log").write_text(URL_LINE + "\n", encoding="utf-8")
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    resp = asyncio.run(bj.launch_log(step="catalog", lines=50))
    assert resp.lines and all(KEY not in ln for ln in resp.lines)
    assert "key=***" in resp.lines[0]


def test_deployment_log_endpoint_redacts(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(dep, "_status_dir", lambda: tmp_path)
    monkeypatch.setattr(dep, "_repo_root", lambda: tmp_path)
    step = dep._STEP_KEYS[0]
    (tmp_path / f"job1_{step}.log").write_text(URL_LINE + "\n", encoding="utf-8")
    resp = asyncio.run(dep.deployment_log(job_id="job1", step=step, lines=50))
    assert resp.lines and all(KEY not in ln for ln in resp.lines)


ENTRY_POINTS = [
    "packages/llm/src/llm/gemini/meeting_transcript_policy.py",
    "packages/scrapers/src/scrapers/youtube/backfill_jurisdiction_transcripts.py",
    "packages/scrapers/src/scrapers/youtube/backfill_transcripts.py",
    "packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py",
    "api/batch_jobs/batch_job_status.py",
]


@pytest.mark.parametrize("rel", ENTRY_POINTS)
def test_entry_point_installs_redaction(rel: str) -> None:
    src = (Path(__file__).resolve().parents[1] / rel).read_text(encoding="utf-8")
    main = re.search(r"^def main\(.*?(?=^\S)", src + "\nX", re.S | re.M)
    assert main and "install_log_redaction()" in main.group(0), f"{rel}: main() must call install_log_redaction()"
