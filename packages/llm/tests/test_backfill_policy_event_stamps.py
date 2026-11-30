"""Cache stamp backfill counts only reports with content (#1572)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from llm.gemini.backfill_policy_event_stamps import collect_stamps


def _write_run(root: Path, name: str, report: str, *, mtime: int) -> tuple[Path, Path]:
    analysis = root / "02_analysis" / f"{name}.json"
    analysis.parent.mkdir(parents=True, exist_ok=True)
    analysis.write_text(json.dumps({"video_id": "abcdefghijk"}), encoding="utf-8")
    markdown = root / "03_reports" / f"{name}.md"
    markdown.parent.mkdir(parents=True, exist_ok=True)
    markdown.write_text(report, encoding="utf-8")
    for path in (analysis, markdown):
        os.utime(path, (mtime, mtime))
    return analysis, markdown


def test_placeholder_report_leaves_report_stamp_empty(tmp_path):
    analysis, _ = _write_run(
        tmp_path, "council", "# Report unavailable\n\nPart 1 only.\n", mtime=2_000
    )

    stamps = collect_stamps(tmp_path)["abcdefghijk"]

    assert stamps["analysis_path"] == str(analysis)
    assert stamps["analysis_at"].timestamp() == 2_000
    assert stamps["report_at"] is None
    assert stamps["report_path"] is None


def test_newer_placeholder_does_not_supersede_a_completed_report(tmp_path):
    _, completed = _write_run(
        tmp_path,
        "completed",
        "# Council report\n\nThe council discussed the agenda.\n",
        mtime=1_000,
    )
    analysis, _ = _write_run(
        tmp_path, "placeholder", "# Report unavailable\n\nPart 1 only.\n", mtime=2_000
    )

    stamps = collect_stamps(tmp_path)["abcdefghijk"]

    assert stamps["analysis_path"] == str(analysis)
    assert stamps["report_path"] == str(completed)
    assert stamps["report_at"].timestamp() == 1_000
