"""``--part-2-only`` must not re-bill a report that already exists on disk (#1634)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from llm.gemini import meeting_transcript_policy as mtp
from llm.gemini import transcript_cache_paths as tcp


def _args(tmp_path: Path, **kw) -> argparse.Namespace:
    base = dict(
        jurisdiction_id="municipality_0000001",
        output_dir=str(tmp_path),
        state=None,
        analysis_tier="light",
        video_id="",
        limit=None,
        latest_only=True,
        stop_on_error=True,
        no_db_events=True,
        no_validate_mermaid=True,
        force_reports=False,
    )
    base.update(kw)
    return argparse.Namespace(**base)


def _setup(tmp_path: Path, monkeypatch, names):
    root = tmp_path / "jur"
    (root / "02_analysis").mkdir(parents=True)
    (root / "03_reports").mkdir()
    paths = []
    for n in names:
        p = root / "02_analysis" / f"{n}.json"
        p.write_text(json.dumps({"meeting": {"title": "t"}, "decisions": []}), encoding="utf-8")
        paths.append(p)
    monkeypatch.setattr(mtp, "jurisdiction_root", lambda *a, **k: root)
    monkeypatch.setattr(tcp, "iter_analysis_files", lambda *a, **k: list(paths))
    calls = []

    def fake(data, args, api_key, analysis_path=None):
        calls.append(analysis_path.name)
        return "# report"

    monkeypatch.setattr(mtp, "generate_part2_markdown", fake)
    return root, paths, calls


def test_existing_report_is_skipped_without_a_model_call(tmp_path, monkeypatch):
    root, paths, calls = _setup(tmp_path, monkeypatch, ["a_AAAAAAAAAAA_analysis"])
    tcp.report_path_for_analysis(paths[0]).write_text("# old\n", encoding="utf-8")
    mtp.run_part2_only_batch(_args(tmp_path), "key")
    assert calls == []
    assert tcp.report_path_for_analysis(paths[0]).read_text() == "# old\n"


def test_force_reports_regenerates(tmp_path, monkeypatch):
    root, paths, calls = _setup(tmp_path, monkeypatch, ["a_AAAAAAAAAAA_analysis"])
    tcp.report_path_for_analysis(paths[0]).write_text("# old\n", encoding="utf-8")
    mtp.run_part2_only_batch(_args(tmp_path, force_reports=True), "key")
    assert calls == ["a_AAAAAAAAAAA_analysis.json"]


def test_empty_report_counts_as_missing(tmp_path, monkeypatch):
    root, paths, calls = _setup(tmp_path, monkeypatch, ["a_AAAAAAAAAAA_analysis"])
    tcp.report_path_for_analysis(paths[0]).write_text("", encoding="utf-8")
    mtp.run_part2_only_batch(_args(tmp_path), "key")
    assert calls == ["a_AAAAAAAAAAA_analysis.json"]


def test_limit_counts_only_files_that_still_need_a_report(tmp_path, monkeypatch):
    names = [f"m_{c * 11}_analysis" for c in "ABC"]
    root, paths, calls = _setup(tmp_path, monkeypatch, names)
    tcp.report_path_for_analysis(paths[0]).write_text("# old\n", encoding="utf-8")
    mtp.run_part2_only_batch(_args(tmp_path, limit=1), "key")
    assert calls == [paths[1].name]
