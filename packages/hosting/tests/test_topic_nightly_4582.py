"""hosting.topic_nightly (#4582): named builds, skip when busy, alert on failure, never another target."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from hosting import dbt_guard
from hosting import topic_nightly as tn


def _checkout(tmp_path: Path) -> Path:
    (tmp_path / "dbt_project").mkdir()
    (tmp_path / "dbt_project" / "dbt_project.yml").write_text("name: test\n")
    return tmp_path


class Fakes:
    def __init__(
        self, codes=None, protected=None, before=None, after=None, parse_code=0
    ):
        self.codes = list(codes or [0, 0])
        self.calls: list[list[str]] = []
        self.waits: list[float] = []
        self.alerts: list[tuple[str, str]] = []
        self.records: list[tn.RunRecord] = []
        self.cleared = 0
        self._protected = protected or []
        self._counts = [before or {}, after or {}]
        self._parse_code = parse_code

    def run_guarded(self, args, *, cwd, wait_minutes):
        self.calls.append(list(args))
        self.waits.append(wait_minutes)
        return self.codes.pop(0)

    def kwargs(self):
        return {
            "run_guarded": self.run_guarded,
            "parse": lambda project: self._parse_code,
            "protected": lambda project, names: list(self._protected),
            "count": lambda project, names: self._counts.pop(0),
            "clear_cache": self._clear,
            "alert": lambda title, text: self.alerts.append((title, text)),
            "write_record": lambda root, record: self.records.append(record),
            "database_started": lambda: "the same start",
            "now": lambda: datetime(2026, 12, 19, 11, 30, tzinfo=UTC),
        }

    def _clear(self):
        self.cleared += 1
        return True


def test_named_list_no_plus_and_in_build_order():
    assert all("+" not in m and "*" not in m for m in tn.NIGHTLY_MODELS)
    assert len(set(tn.NIGHTLY_MODELS)) == len(tn.NIGHTLY_MODELS)
    order = tn.NIGHTLY_MODELS.index
    assert (
        order("int_transcript_keyword_topic")
        < order("int_transcript_keyword_scan")
        < order("topic_transcript_link")
    )
    assert (
        order("topic_transcript_link")
        < order("int_weekly_edition__source")
        < order("weekly_edition")
    )
    assert (
        order("int_event_youtube__jurisdiction_resolved")
        < order("int_recorded_meeting")
    )
    assert (
        order("int_event_youtube__jurisdiction_resolved")
        < order("meeting_video_jurisdiction")
    )
    assert (
        order("meeting_video_jurisdiction")
        < order("int_civic__decision_place")
        < order("int_weekly_edition__meeting")
    )
    assert (
        "weekly_edition_live_item" in tn.NIGHTLY_MODELS
    )  # the town page's week so far (#4600)


def test_the_clips_of_reels_come_after_what_they_read():
    """A recording with no row in meeting_body_type makes no clip, so its view and the lists come first (#5698)."""
    order = tn.NIGHTLY_MODELS.index
    assert order("stg_jev__meeting_body") < order("meeting_body_type") < order("int_reel_topic_clip")
    assert order("meeting_source_map") < order("int_topic_busiest_minute") < order("int_reel_topic_clip")
    assert order("topic_transcript_link") < order("int_topic_busiest_minute") < order("int_reel_topic_clip")
    for read in ("stg_jev__reel_minute", "int_school_board_recording", "int_not_a_meeting_recording", "int_meeting_copy__youtube", "meeting_video_jurisdiction"):
        assert order(read) < order("int_reel_topic_clip")
    assert order("int_reel_topic_clip") < order("reel") < order("reel_topic")
    assert order("stg_youtube__video_gone") < order("reel")
    assert order("stg_youtube__embed_blocked") < order("reel")
    assert "assert_school_board_recording_held_out_of_data_center" in tn.TOPICS_EXCLUDED_TESTS


def test_topic_and_recorded_meeting_counts_are_rebuilt_after_what_they_read():
    """Nothing refreshed these, so the maps showed 7,685 data center meetings when the record held 9,590 (#5103)."""
    order = tn.NIGHTLY_MODELS.index
    assert (
        order("topic_transcript_link")
        < order("int_recorded_meeting")
        < order("int_meeting_copy__youtube_group")  # two videos of one meeting (#3272)
        < order("int_meeting_copy__youtube_pair")
        < order("int_youtube_transcript_fingerprint")  # under any titles (#3010)
        < order("int_meeting_copy__youtube_overlap")
        < order("int_meeting_copy__youtube")
        < order("meeting_source_map")
        < order("topic_meeting")
        < order("topic_meeting_year")
        < order("topic_outcome_count")
    )
    assert (
        order("meeting_source_map")
        < order("recorded_meeting_year")
        < order("recorded_meeting_county")
    )


def test_topics_step_leaves_out_only_checks_against_tables_it_does_not_rebuild():
    topics = dict(tn.build_steps(10))["topics"]
    excluded = topics[topics.index("--exclude") + 1 : topics.index("--vars")]
    not_rebuilt = {
        "assert_trending_meeting_base_matches_recorded_year": "int_trending_term__meeting",
        "assert_topic_meeting_lean_within_topic_meeting_year": "topic_meeting_lean",
        "assert_school_board_recording_held_out_of_data_center": "trending_term_evidence",
    }
    assert set(excluded) == set(not_rebuilt)
    tests = Path(tn.__file__).resolve().parents[4] / "dbt_project" / "tests"
    for test, model in not_rebuilt.items():
        assert f"ref('{model}')" in (tests / f"{test}.sql").read_text()
        # Once the nightly job rebuilds the other side, the check has to run again.
        assert model not in tn.NIGHTLY_MODELS


def test_per_government_counts_are_checked_and_current_each_morning():
    """#5155: the question maps count topic_meeting by meeting_video_jurisdiction, so both are rebuilt and checked."""
    check = "assert_topic_place_meeting_within_topic_meeting_year"
    assert check not in tn.TOPICS_EXCLUDED_TESTS
    sql = (Path(tn.__file__).resolve().parents[4] / "dbt_project" / "tests" / f"{check}.sql").read_text()
    for model in ("topic_meeting", "meeting_video_jurisdiction", "topic_meeting_year"):
        assert f"ref('{model}')" in sql
        assert model in tn.NIGHTLY_MODELS


def test_topic_definitions_are_not_rebuilt_nightly():
    # An edit would remove a topic's links on every transcript while a batch re-scans only part of them.
    assert not set(tn.TOPIC_DEFINITION_MODELS) & set(tn.NIGHTLY_MODELS)


def test_str_alliance_is_rebuilt_after_the_links_it_counts():
    """Its count test compares it with topic_transcript_link, so rebuilding only the links fails the run (#5127)."""
    order = tn.NIGHTLY_MODELS.index
    assert order("topic_transcript_link") < order("str_alliance")


def test_meetings_selector_leaves_out_the_topic_tests():
    import yaml

    selectors = Path(tn.__file__).resolve().parents[4] / "dbt_project" / "selectors.yml"
    by_name = {s["name"]: s for s in yaml.safe_load(selectors.read_text())["selectors"]}
    union = by_name[tn.MEETINGS_SELECTOR]["definition"]["union"]
    assert {"method": "selector", "value": "nightly_meetings"} in union
    excluded = {e["value"] for u in union if "exclude" in u for e in u["exclude"]}
    assert "assert_keyword_scan_covers_every_transcript" in excluded


def test_recap_videos_are_known_before_the_recent_meetings_list():
    """A recap posted today was listed as a meeting until the next night, and failed the topics step (#6006)."""
    import yaml

    selectors = Path(tn.__file__).resolve().parents[4] / "dbt_project" / "selectors.yml"
    by_name = {s["name"]: s for s in yaml.safe_load(selectors.read_text())["selectors"]}
    union = by_name[tn.MEETINGS_SELECTOR]["definition"]["union"]
    assert {"method": "fqn", "value": "int_not_a_meeting_recording"} in union


def test_meetings_step_leaves_out_checks_on_tables_the_topics_step_builds():
    """A test reading event_documents and a topics-step table would compare tonight's rows with last night's (#5067)."""
    import re

    import yaml

    dbt = Path(tn.__file__).resolve().parents[4] / "dbt_project"
    by_name = {
        s["name"]: s
        for s in yaml.safe_load((dbt / "selectors.yml").read_text())["selectors"]
    }
    excluded = {
        e["value"]
        for u in by_name[tn.MEETINGS_SELECTOR]["definition"]["union"]
        if "exclude" in u
        for e in u["exclude"]
    }
    early = {
        path.stem
        for path in (dbt / "tests").rglob("*.sql")
        if (refs := set(re.findall(r"ref\('(\w+)'\)", path.read_text())))
        and "event_documents" in refs
        and refs & set(tn.NIGHTLY_MODELS)
    }
    assert "assert_recorded_meeting_places_same_named_cities_4660" in early
    assert early <= excluded


def test_a_stop_asks_dbt_to_cancel_before_killing(tmp_path, monkeypatch):
    sent = []

    class FakeProc:
        def __init__(self, *a, **k):
            self.waits = 0

        def wait(self, timeout=None):
            self.waits += 1
            if self.waits == 1:
                raise tn.Stopped("signal 15")
            return -2

        def send_signal(self, sig):
            sent.append(sig)

        def kill(self):
            sent.append("kill")

    monkeypatch.setattr(tn.subprocess, "Popen", FakeProc)
    with pytest.raises(tn.Stopped):
        tn._run_guarded(["build"], cwd=tmp_path)
    assert sent == [tn.signal.SIGINT]


def test_steps_run_meetings_then_topics_with_the_batch():
    steps = tn.build_steps(30000)
    assert [name for name, _ in steps] == ["meetings", "topics"]
    assert steps[0][1] == ["build", "--selector", "nightly_meetings_topic_nightly"]
    topics = steps[1][1]
    assert topics[:2] == ["build", "--select"]
    assert json.loads(topics[topics.index("--vars") + 1]) == {
        "keyword_scan_batch": 30000
    }


def test_never_names_a_target_or_materializes_public():
    for _, args in tn.build_steps(5):
        text = " ".join(args)
        assert "--target" not in args and "-t" not in args
        assert (
            "neon" not in text and "lakebase" not in text and "materialize" not in text
        )


def test_ok_run_builds_counts_clears_cache_and_records(tmp_path):
    f = Fakes(before={"gold.weekly_edition": 10}, after={"gold.weekly_edition": 12})
    assert (
        tn.run_topic_nightly(root=_checkout(tmp_path), batch=500, **f.kwargs())
        == tn.EXIT_OK
    )
    assert [c[:2] for c in f.calls] == [["build", "--selector"], ["build", "--select"]]
    assert f.waits == [
        0.0,
        tn.TOPICS_WAIT_MINUTES,
    ]  # skip when busy at the start, wait between the steps
    assert f.cleared == 1 and not f.alerts
    (record,) = f.records
    assert record.status == "ok" and record.batch == 500
    assert record.counts_after == {"gold.weekly_edition": 12}


def test_busy_lock_skips_the_night_without_an_alert(tmp_path):
    f = Fakes(codes=[dbt_guard.EXIT_BUSY])
    assert tn.run_topic_nightly(root=_checkout(tmp_path), **f.kwargs()) == tn.EXIT_OK
    assert len(f.calls) == 1 and not f.alerts and f.cleared == 0
    assert f.records[0].status == "skipped" and f.records[0].failed_step == "meetings"


def test_meetings_guard_failure_stops_before_topics_and_alerts(tmp_path):
    f = Fakes(codes=[1])
    assert tn.run_topic_nightly(root=_checkout(tmp_path), **f.kwargs()) == tn.EXIT_FAIL
    assert len(f.calls) == 1 and f.cleared == 0
    ((title, text),) = f.alerts
    assert title == "topic-nightly failed" and "meetings" in text and "exit 1" in text
    assert f.records[0].failed_step == "meetings"


def test_topic_failure_alerts_with_step_and_time_only(tmp_path):
    f = Fakes(codes=[0, 2])
    assert tn.run_topic_nightly(root=_checkout(tmp_path), **f.kwargs()) == tn.EXIT_FAIL
    ((_, text),) = f.alerts
    assert "topics" in text and "exit 2" in text
    assert "\n" not in text and len(text) < 120  # names and times only, never log text


def test_a_protected_model_in_the_list_is_refused_before_any_build(tmp_path):
    f = Fakes(protected=["topic_transcript_link"])
    assert tn.run_topic_nightly(root=_checkout(tmp_path), **f.kwargs()) == tn.EXIT_FAIL
    assert f.calls == [] and f.alerts and f.records[0].failed_step == "check"


def test_parse_failure_is_a_failure(tmp_path):
    f = Fakes(parse_code=2)
    assert tn.run_topic_nightly(root=_checkout(tmp_path), **f.kwargs()) == tn.EXIT_FAIL
    assert f.calls == [] and f.records[0].failed_step == "parse"


def test_a_table_that_shrank_fails_and_alerts_after_clearing_the_cache(tmp_path):
    f = Fakes(
        before={"gold.meeting_source_map": 1000}, after={"gold.meeting_source_map": 100}
    )
    assert tn.run_topic_nightly(root=_checkout(tmp_path), **f.kwargs()) == tn.EXIT_FAIL
    assert f.cleared == 1 and f.alerts
    assert f.records[0].failed_step == "counts" and f.records[0].shrunk


def test_no_build_without_the_counts_before(tmp_path):
    f = Fakes()

    def broken(project, names):
        raise LookupError("no LOCAL_DATABASE_URL")

    kwargs = f.kwargs() | {"count": broken}
    assert tn.run_topic_nightly(root=_checkout(tmp_path), **kwargs) == tn.EXIT_FAIL
    assert f.calls == [] and f.alerts
    assert f.records[0].failed_step == "counts" and not f.records[0].shrunk


def test_counts_after_failing_is_its_own_failure_not_a_shrink(tmp_path):
    f = Fakes()
    results = [{"gold.weekly_edition_item": 2_670_000}]

    def count(project, names):
        if results:
            return results.pop()
        raise OSError("connection refused")

    kwargs = f.kwargs() | {"count": count}
    assert tn.run_topic_nightly(root=_checkout(tmp_path), **kwargs) == tn.EXIT_FAIL
    assert len(f.calls) == 2 and f.cleared == 1
    (record,) = f.records
    assert record.failed_step == "counts" and record.shrunk == []


def test_the_live_week_may_empty_on_monday(tmp_path):
    f = Fakes(
        before={"gold.weekly_edition_live_item": 5000, "gold.weekly_edition": 40},
        after={"gold.weekly_edition_live_item": 40, "gold.weekly_edition": 41},
    )
    assert tn.run_topic_nightly(root=_checkout(tmp_path), **f.kwargs()) == tn.EXIT_OK
    assert (
        not f.alerts
        and f.records[0].counts_after["gold.weekly_edition_live_item"] == 40
    )


def test_busy_between_the_steps_is_a_failure_not_a_skip(tmp_path):
    f = Fakes(codes=[0, dbt_guard.EXIT_BUSY])
    assert tn.run_topic_nightly(root=_checkout(tmp_path), **f.kwargs()) == tn.EXIT_FAIL
    assert f.alerts and f.records[0].failed_step == "topics"


def test_a_broken_alert_still_records_the_failure(tmp_path):
    f = Fakes(codes=[1])
    order: list[str] = []

    def alert(title, text):
        order.append("alert")
        raise ValueError("unknown url type")

    def write(root, record):
        order.append("record")
        f.records.append(record)

    kwargs = f.kwargs() | {"alert": alert, "write_record": write}
    with pytest.raises(ValueError):
        tn.run_topic_nightly(root=_checkout(tmp_path), **kwargs)
    assert order == ["record", "alert"] and f.records[0].status == "failed"


def test_the_real_alert_never_raises(monkeypatch):
    import core_lib.job_watch as jw

    def boom(*a, **k):
        raise ValueError("unknown url type")

    monkeypatch.setattr(jw, "send_ntfy", boom)
    tn._alert("topic-nightly failed", "Step topics failed at 05:31.")


def test_a_stop_signal_records_the_step_and_alerts(tmp_path):
    f = Fakes()

    def stopped(args, *, cwd, wait_minutes):
        raise tn.Stopped("signal 15")

    kwargs = f.kwargs() | {"run_guarded": stopped}
    assert tn.run_topic_nightly(root=_checkout(tmp_path), **kwargs) == tn.EXIT_FAIL
    assert f.records[0].failed_step == "meetings" and f.alerts


def test_load_env_reads_dot_env_without_overriding(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text(
        "LOCAL_DATABASE_URL=postgresql://x\nJOB_WATCH_NTFY_TOPIC=from-file\n"
    )
    monkeypatch.delenv("LOCAL_DATABASE_URL", raising=False)
    monkeypatch.setenv("JOB_WATCH_NTFY_TOPIC", "already-set")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    tn.load_env(tmp_path)
    import os

    assert os.environ["LOCAL_DATABASE_URL"] == "postgresql://x"
    assert os.environ["JOB_WATCH_NTFY_TOPIC"] == "already-set"


def test_dry_run_runs_nothing(tmp_path):
    f = Fakes()
    assert (
        tn.run_topic_nightly(root=_checkout(tmp_path), dry_run=True, **f.kwargs())
        == tn.EXIT_OK
    )
    assert f.calls == [] and f.records == [] and f.cleared == 0


@pytest.mark.parametrize("batch", [0, -5])
def test_batch_must_be_positive(tmp_path, batch):
    f = Fakes()
    assert (
        tn.run_topic_nightly(root=_checkout(tmp_path), batch=batch, **f.kwargs())
        == tn.EXIT_FAIL
    )
    assert f.calls == []


def test_missing_project_fails(tmp_path):
    assert tn.run_topic_nightly(root=tmp_path, **Fakes().kwargs()) == tn.EXIT_FAIL


def test_main_dry_run(tmp_path):
    assert tn.main(["--dry-run", "--root", str(_checkout(tmp_path))]) == tn.EXIT_OK


def test_record_is_one_json_line(tmp_path):
    record = tn.RunRecord(started_at="2026-12-19T11:30:00+00:00", status="ok")
    tn._write_record(tmp_path, record)
    tn._write_record(tmp_path, record)
    lines = (tmp_path / tn.RUNS_FILE).read_text().splitlines()
    assert len(lines) == 2 and json.loads(lines[0])["status"] == "ok"


def test_units_run_the_module_and_skip_nothing_else():
    systemd = Path(tn.__file__).resolve().parents[2] / "systemd"
    service = (systemd / "topic-nightly.service").read_text()
    timer = (systemd / "topic-nightly.timer").read_text()
    assert "-m hosting.topic_nightly" in service and "Type=oneshot" in service
    assert "EnvironmentFile=-%h/.config/open-navigator/job-watch.env" in service
    assert (
        "OnCalendar=*-*-* 05:30:00 America/Chicago" in timer
        and "Persistent=true" in timer
    )
