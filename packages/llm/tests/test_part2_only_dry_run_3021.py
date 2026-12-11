"""#3021: ``--part-2-only --dry-run`` lists the analyses it would report on, skips the key check,
makes no model call and writes no file.

Offline: the folder lookup, the key check and every LLM entry point are stubbed. No network, no key, no billing.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from llm.gemini import meeting_transcript_policy as mtp
from llm.gemini import transcript_cache_paths as tcp

JID = "tuscaloosa_0177256"


def _boom(*_a: object, **_k: object):
    raise AssertionError(
        "no model call, key check or report write may run in a dry run"
    )


@pytest.fixture
def analyses(tmp_path, monkeypatch):
    """Two Part 1 analyses on disk, one already reported; every LLM entry point fails loudly."""
    root = tmp_path / "jur"
    (root / "02_analysis").mkdir(parents=True)
    (root / "03_reports").mkdir()
    paths = []
    for name in (
        "2026-12-02_Council_AAAAAAAAAAA_x",
        "2026-12-01_Council_BBBBBBBBBBB_x",
    ):
        p = root / "02_analysis" / f"{name}.json"
        p.write_text(
            json.dumps({"meeting": {"title": "t"}, "decisions": []}), encoding="utf-8"
        )
        paths.append(p)
    done = tcp.report_path_for_analysis(paths[1])
    done.write_text("# old\n", encoding="utf-8")

    monkeypatch.setattr(mtp, "jurisdiction_root", lambda *a, **k: root)
    monkeypatch.setattr(tcp, "iter_analysis_files", lambda *a, **k: list(paths))
    monkeypatch.setattr(mtp, "uses_no_gemini_key", lambda *_a: False)
    monkeypatch.setattr(mtp, "ensure_valid_gemini_api_key", _boom)
    monkeypatch.setattr(mtp, "call_gemini_text", _boom)
    monkeypatch.setattr(mtp, "generate_part2_markdown", _boom)
    monkeypatch.setattr(mtp, "write_part2_report", _boom)
    monkeypatch.setattr(mtp, "run_part2_for_analysis_file", _boom)
    monkeypatch.setattr(mtp, "_db_events_enabled", lambda _args: False)
    return root, paths


def _run(tmp_path: Path, *extra: str) -> None:
    mtp.run_pipeline(
        mtp.build_parser().parse_args(
            [
                "--part-2-only",
                "--dry-run",
                "--jurisdiction-id",
                JID,
                "--state",
                "AL",
                "--output-dir",
                str(tmp_path),
                *extra,
            ]
        )
    )


def test_part2_only_dry_run_lists_work_and_makes_no_call(
    tmp_path, capsys, analyses
) -> None:
    root, paths = analyses
    before = sorted(p.relative_to(root) for p in root.rglob("*"))

    _run(tmp_path)

    out = capsys.readouterr().out
    assert "would report on 1 analysis file(s)" in out
    assert "AAAAAAAAAAA" in out and str(paths[0]) in out
    assert f"report file: {tcp.report_path_for_analysis(paths[0])}" in out
    # The analysis that already has a report is skipped, as a real run would.
    assert "BBBBBBBBBBB" not in out
    assert sorted(p.relative_to(root) for p in root.rglob("*")) == before, (
        "dry run must not write any file"
    )


def test_part2_only_dry_run_honours_limit_and_force_reports(
    tmp_path, capsys, analyses
) -> None:
    _run(tmp_path, "--force-reports", "--limit", "1")

    out = capsys.readouterr().out
    assert "would report on 1 analysis file(s)" in out
    assert "AAAAAAAAAAA" in out
    assert "BBBBBBBBBBB" not in out
