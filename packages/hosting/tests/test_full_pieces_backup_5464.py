"""The nightly warehouse backup carries on where it stopped, checks every copy and deletes nothing on Drive (#5464)."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from hosting.backup import full_pieces as fp

MB = 1024**2
GB = 1024**3
NOW = datetime(2026, 12, 30, 22, 0, tzinfo=fp.CENTRAL)
URL = "postgresql://user:secret@localhost:5433/open_navigator"


class FakeDrive:
    """rclone against a dict: ``{path: bytes}``. ``drop`` makes the next uploads fail, ``spoil`` changes what is stored."""

    def __init__(self, permissions=None, owner="owner@communityone.com"):
        self.files: dict[str, bytes] = {}
        self.calls: list[list[str]] = []
        self.drop = 0
        self.spoil = False
        self.shared = ""
        self.meta = {
            "owner": owner,
            "permissions": json.dumps(permissions or [{"type": "user", "role": "owner"}]),
        }

    def __call__(self, args, timeout=None):
        self.calls.append(list(args))
        if args[0] == "copyto":
            if self.drop:
                self.drop -= 1
                return 1, ""
            data = Path(args[1]).read_bytes()
            self.files[args[2]] = data + b"x" if self.spoil else data
            return 0, ""
        if "--dirs-only" in args:
            here = [{"Name": n, "Metadata": self.meta} for n in ("open-navigator-backups", "db")]
            if self.shared:
                people = [{"type": "user", "role": "owner"}, {"type": "anyone", "role": "reader"}]
                here.append({"Name": self.shared, "Metadata": {**self.meta, "permissions": json.dumps(people)}})
            return 0, json.dumps(here)
        folder, name = args[3], args[5].lstrip("/")
        data = self.files.get(f"{folder}/{name}")
        if data is None:
            return 0, "[]"
        return 0, json.dumps(
            [{"Name": name, "Size": len(data), "Hashes": {"sha256": hashlib.sha256(data).hexdigest()}}]
        )


@pytest.fixture
def lock(tmp_path, monkeypatch):
    monkeypatch.setenv("DBT_BUILD_LOCK", str(tmp_path / "dbt.lock"))


@pytest.fixture
def pg_bin(tmp_path):
    """A stand-in ``pg_dump`` that writes COPY text, and a ``pg_restore`` that gives it back."""
    folder = tmp_path / "bin"
    folder.mkdir()
    (folder / "pg_dump").write_text(
        f"#!{sys.executable}\n"
        "import os, sys, time\n"
        "names = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == '-t']\n"
        "if any('broken' in n for n in names): sys.exit(1)\n"
        "if any('slow' in n for n in names): time.sleep(30)\n"
        "assert os.environ['PGPASSWORD'] == 'secret' and 'secret' not in ' '.join(sys.argv)\n"
        "assert not names or '--strict-names' in sys.argv\n"
        "for n in names:\n"
        "  if 'lost' not in n: sys.stdout.write(f'COPY {n} (a) FROM stdin;\\n' + 'row\\n' * 1000 + '\\\\.\\n')\n"
    )
    (folder / "pg_restore").write_text("#!/bin/sh\nexec cat\n")
    for f in folder.iterdir():
        f.chmod(0o755)
    return folder


def a_round(tmp_path, *names: str) -> fp.Round:
    rnd = fp.Round(tmp_path / "source_data_20261230")
    rnd.folder.mkdir()
    rnd.state = {
        "started_at": NOW.isoformat(),
        "pieces": [fp.blank(n, ["-a", "-t", f"bronze.{n}"], [f"bronze.{n}"]) for n in names],
    }
    rnd.save()
    return rnd


def night(rnd, drive, pg_bin, seconds=20.0, **kw):
    return fp.run_night(
        rnd,
        URL,
        "gdrive:open-navigator-backups/db",
        deadline=time.time() + seconds,
        part_bytes=kw.pop("part_bytes", 1500),
        uploads=2,
        min_free=0,
        private=kw.pop("private", lambda: None),
        run=drive,
        pg_bin=pg_bin,
        exists=kw.pop("exists", lambda url, tables: set(tables)),
    )


def test_the_plan_takes_every_table_once_and_the_most_changed_big_ones_first():
    tables = [
        fp.Table("bronze", "big_still", 9 * GB, 0),
        fp.Table("bronze", "big_busy", 2 * GB, 500),
        *(fp.Table("bronze", f"small_{i}", 400 * MB, 9) for i in range(5)),
        fp.Table("seeds", "tiny", MB, 1),
        fp.Table("gold", "protected_and_busy", 30 * GB, 10**6),
        fp.Table("gold", "a_history", MB, 1),
    ]
    plan = fp.make_plan(tables, [("bronze", "a_id_seq")])
    names = [p["name"] for p in plan]
    assert names[:2] == ["00_structure", "01_sequences"]
    assert names[-2:] == ["98_structure_at_the_end", "99_indexes_and_keys"]
    assert names.index("bronze__big_busy") < names.index("bronze__big_still")
    assert names.index("seeds__bundle_01") < names.index("bronze__big_busy")
    assert names.index("bronze__big_still") < names.index("gold__bundle_01") < names.index("gold__protected_and_busy")
    held = [t for p in plan for t in p.get("tables", [])]
    assert sorted(held) == sorted(t.pattern for t in tables)


def test_a_night_copies_every_piece_checks_it_and_clears_the_local_parts(tmp_path, pg_bin, lock):
    rnd, drive = a_round(tmp_path, "one", "two"), FakeDrive()
    assert night(rnd, drive, pg_bin) is True
    for piece in fp.Round(rnd.folder).pieces():
        assert piece["status"] == "done" and piece["rows"] == {f"bronze.{piece['name']}": 1000}
        assert len(piece["parts"]) > 1
        whole = b"".join(drive.files[f"gdrive:open-navigator-backups/db/{rnd.name}/{p['name']}"] for p in piece["parts"])
        assert hashlib.sha256(whole).hexdigest() == piece["sha256"] and len(whole) == piece["bytes"]
    assert not list(rnd.folder.glob("*.dump.*"))


def test_nothing_is_ever_deleted_on_drive(tmp_path, pg_bin, lock):
    rnd, drive = a_round(tmp_path, "one"), FakeDrive()
    night(rnd, drive, pg_bin)
    fp.finish(rnd, "gdrive:open-navigator-backups/db", drive)
    assert {c[0] for c in drive.calls} == {"lsjson", "copyto"}
    assert all("--immutable" in c for c in drive.calls if c[0] == "copyto" and ".dump." in c[2])
    assert fp.Round(rnd.folder).finished


def test_the_next_night_uploads_only_the_parts_that_are_missing(tmp_path, pg_bin, lock):
    rnd, drive = a_round(tmp_path, "one"), FakeDrive()
    drive.drop = 2  # both workers' first upload fails, and the night is over before another try
    assert night(rnd, drive, pg_bin, seconds=5) is False
    again = fp.Round(rnd.folder)
    piece = again.pieces("dumped")[0]
    left = [p for p in piece["parts"] if not p["uploaded"]]
    assert left and all((rnd.folder / p["name"]).exists() for p in left)
    drive.calls.clear()
    assert night(again, drive, pg_bin) is True
    sent = [c[2].rsplit("/", 1)[1] for c in drive.calls if c[0] == "copyto"]
    assert sorted(sent) == sorted(p["name"] for p in left)


def test_a_part_already_on_drive_is_not_sent_again(tmp_path):
    local = tmp_path / "a.dump.0000"
    local.write_bytes(b"abc")
    drive = FakeDrive()
    drive.files["gdrive:open-navigator-backups/db/r/a.dump.0000"] = b"abc"
    part = {"name": local.name, "bytes": 3, "sha256": hashlib.sha256(b"abc").hexdigest(), "uploaded": False}
    assert fp.upload_part(local, "gdrive:open-navigator-backups/db/r/a.dump.0000", part, drive)
    assert part["uploaded"] and not local.exists() and all(c[0] != "copyto" for c in drive.calls)


def test_a_copy_that_differs_on_drive_stops_the_run_and_keeps_ours(tmp_path, pg_bin, lock):
    rnd, drive = a_round(tmp_path, "one"), FakeDrive()
    drive.spoil = True
    with pytest.raises(SystemExit, match="differs from ours"):
        night(rnd, drive, pg_bin)
    assert list(rnd.folder.glob("one.dump.*"))
    assert not fp.Round(rnd.folder).pieces("done")


def test_a_piece_that_fails_does_not_hold_up_the_others(tmp_path, pg_bin, lock):
    rnd, drive = a_round(tmp_path, "broken", "good"), FakeDrive()
    with pytest.raises(RuntimeError, match="1 piece.s. could not be copied: broken"):
        night(rnd, drive, pg_bin)
    state = {p["name"]: p for p in fp.Round(rnd.folder).pieces()}
    assert state["good"]["status"] == "done"
    assert state["broken"]["status"] == "pending" and state["broken"]["failed"] == 1


def test_a_dump_still_running_when_the_night_ends_is_dropped_and_waits(tmp_path, pg_bin, lock):
    rnd = a_round(tmp_path, "slow")
    began = time.time()
    assert night(rnd, FakeDrive(), pg_bin, seconds=2) is False
    assert time.time() - began < 15
    assert fp.Round(rnd.folder).pieces()[0]["status"] == "pending"
    assert not list(rnd.folder.glob("slow.dump.*"))


def test_a_table_dropped_since_the_plan_is_left_out(tmp_path, pg_bin, lock):
    rnd, drive = a_round(tmp_path, "gone", "here"), FakeDrive()
    assert night(rnd, drive, pg_bin, exists=lambda url, tables: {t for t in tables if "gone" not in t}) is True
    assert {p["name"]: p["parts"] == [] for p in rnd.pieces("done")} == {"gone": True, "here": False}


def test_the_dbt_lock_is_free_while_a_piece_uploads(tmp_path, pg_bin, lock):
    seen = []
    drive = FakeDrive()

    def run(args, timeout=None):
        if args[0] == "copyto":
            fd = fp.acquire(fp.lock_path(), ["test"], 5)
            seen.append(fd is not None)
            if fd is not None:
                fp.os.close(fd)
        return drive(args, timeout)

    assert night(a_round(tmp_path, "one"), run, pg_bin, part_bytes=10**6) is True
    assert seen == [True]


@pytest.mark.parametrize(
    ("permissions", "owner"),
    [
        ([{"type": "user", "role": "owner"}, {"type": "anyone", "role": "reader"}], "owner@communityone.com"),
        ([{"type": "user", "role": "owner"}, {"type": "user", "role": "reader"}], "owner@communityone.com"),
        ([{"type": "user", "role": "owner"}], "owner@example.com"),
    ],
)
def test_a_shared_folder_or_another_account_stops_the_run(permissions, owner):
    with pytest.raises(SystemExit, match="not private"):
        fp.check_private("gdrive:open-navigator-backups/db", "communityone.com", FakeDrive(permissions, owner))


def test_a_private_folder_passes_and_a_missing_one_stops():
    fp.check_private("gdrive:open-navigator-backups/db", "communityone.com", FakeDrive())
    with pytest.raises(SystemExit, match="no folder CommunityOne"):
        fp.check_private("gdrive:CommunityOne/db", "communityone.com", FakeDrive())


def test_the_rounds_own_folder_may_be_missing_but_never_shared():
    drive, dest = FakeDrive(), "gdrive:open-navigator-backups/db"
    fp.check_private(dest, "communityone.com", drive, "source_data_20261230")
    drive.shared = "source_data_20261230"
    with pytest.raises(SystemExit, match="source_data_20261230 is not private"):
        fp.check_private(dest, "communityone.com", drive, "source_data_20261230")


def test_a_dropped_line_is_asked_again_and_then_given_up():
    waits = []
    with pytest.raises(RuntimeError, match="could not be reached"):
        fp.ask_until_private("gdrive:open-navigator-backups/db", "x", lambda *a, **k: (1, ""), waits.append)
    assert waits == [30, 120, 300]


def test_a_new_round_starts_a_week_after_the_last_and_an_unfinished_one_goes_on(tmp_path):
    first = fp.pick_round(tmp_path, NOW, 7)
    assert first.name == "source_data_20261230"
    first.folder.mkdir()
    first.state = {"pieces": [], "started_at": NOW.isoformat()}
    first.save()
    assert fp.pick_round(tmp_path, NOW + timedelta(days=3), 7).name == first.name
    first.state["finished_at"] = (NOW + timedelta(days=2)).isoformat()
    first.save()
    assert fp.pick_round(tmp_path, NOW + timedelta(days=8), 7) is None
    assert fp.pick_round(tmp_path, NOW + timedelta(days=9), 7).name == "source_data_20270108"


def test_rows_are_counted_per_table_and_a_line_of_data_that_says_copy_is_a_row():
    text = b'SET x;\nCOPY bronze.a (t) FROM stdin;\nCOPY me\nb\n\\.\n\nCOPY "b".c (t) FROM stdin;\n\\.\n'
    assert fp.count_rows(iter(text.splitlines(keepends=True))) == {"bronze.a": 2, '"b".c': 0}


@pytest.mark.parametrize("url", ["", "postgresql://db.example.com/open_navigator"])
def test_only_the_local_warehouse_is_copied(url):
    with pytest.raises(SystemExit, match="must be the local warehouse"):
        fp.local_url({"NEON_DATABASE_URL_DEV": url})


def test_the_night_ends_at_the_next_ten_to_two():
    assert fp.end_of_window("01:50", NOW) == datetime(2026, 12, 31, 1, 50, tzinfo=fp.CENTRAL)
    late = datetime(2026, 12, 31, 0, 30, tzinfo=fp.CENTRAL)
    assert fp.end_of_window("01:50", late) == datetime(2026, 12, 31, 1, 50, tzinfo=fp.CENTRAL)


def test_a_failure_sends_one_alert_without_the_error_text(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(fp, "alert", lambda *a: sent.append(a))
    monkeypatch.setenv("NEON_DATABASE_URL_DEV", URL)

    def boom(*a):
        raise RuntimeError("password secret")

    monkeypatch.setattr(fp, "read_tables", boom)
    assert fp.main(["--home", str(tmp_path / "h"), "--alert", "--max-hours", "24"]) == 1
    assert len(sent) == 1 and sent[0][2] is True and "secret" not in " ".join(map(str, sent[0]))


def test_the_timer_runs_in_the_quiet_hours_and_ends_before_the_nightly_jobs():
    units = Path(fp.__file__).resolve().parents[3] / "systemd"
    service = (units / "warehouse-backup.service").read_text()
    assert "-m hosting.backup.full_pieces --until 01:50 --alert" in service
    timer = (units / "warehouse-backup.timer").read_text()
    assert "OnCalendar=*-*-* 22:00:00 America/Chicago" in timer and "Persistent=false" in timer


PROJECT = """
models:
  my_project:
    marts:
      +materialized: incremental
      event_documents: {+tags: [protected_after_drop]}
      switched_off: {+enabled: false}
      old_feeds: {+tags: [protected_after_drop]}
"""


def test_a_table_is_left_out_only_when_dbt_makes_it_again_whole(tmp_path):
    models = tmp_path / "dbt_project" / "models"
    (models / "marts" / "old_feeds").mkdir(parents=True)
    (models / "staging").mkdir()
    (models.parent / "dbt_project.yml").write_text(PROJECT)
    whole = "{{ config(materialized='table') }} select 1"
    for name, text in {
        "meeting": whole,
        "short": "{{ config(materialized='table', alias='long_name') }} select 1",
        "said_in_yaml": "select 1",
        "indexed": "{{ config(materialized='table', post_hook=\"create index on {{ this }} (a)\") }} select 1",
        "says_nothing": "select 1",
        "weekly_edition": "{{ config(materialized='incremental') }} select 1",
        "off": "{{ config(enabled=false, materialized='table') }} select 1",
        "switched_off": whole,
        "event_documents": whole,
        "old_feeds/one_feed": whole,
        "tagged_here": "{{ config(materialized='table', tags=['protected_after_drop']) }} select 1",
        "carries_rows": "{{ config(materialized='table') }} select 1 union all select * from {{ this }}",
        "twice": whole,
    }.items():
        (models / "marts" / f"{name}.sql").write_text(text)
    (models / "staging" / "twice.sql").write_text(whole)
    (models / "marts" / "_schema.yml").write_text("models: [{name: said_in_yaml, config: {materialized: table}}, {name: meeting}]")
    rebuilt = fp.rebuilt_by_dbt(models)
    assert rebuilt == {"meeting", "long_name", "said_in_yaml", "indexed"}

    def copied(schema, name, everything=False):
        return fp.worth_copying(fp.Table(schema, name, 1, 0), rebuilt, everything)

    assert not copied("gold", "meeting") and copied("gold", "meeting", everything=True)
    assert copied("bronze", "meeting") and copied("snapshots", "meeting") and copied("a_new_schema", "meeting")
    assert copied("gold", "civic_event") and copied("gold", "weekly_edition")


def test_the_real_models_leave_out_no_table_that_would_lose_rows():
    project = Path(__file__).resolve().parents[3] / "dbt_project"
    rebuilt = fp.rebuilt_by_dbt(project / "models")
    loaders = {"civic_event", "civic_person", "int_localview_youtube_video_channels", "civic_jurisdiction", "meeting_document"}
    history = {"weekly_edition", "weekly_edition_item", "coverage_daily", "int_jurisdiction_websites"}
    protected = set(re.findall(r"^\s+(\w+): \{\+tags: \[protected_after_drop\]\}", (project / "dbt_project.yml").read_text(), re.MULTILINE))
    assert len(protected) > 200 and "event_documents" in protected
    assert not rebuilt & (loaders | history | protected)
    assert "topic_place_reason" in rebuilt or len(rebuilt) > 50


def test_a_name_in_two_dbt_schemas_is_copied_because_one_may_be_a_loaders():
    found = [fp.Table("gold", "place", 1, 0), fp.Table("staging", "place", 1, 0), fp.Table("gold", "score", 1, 0), fp.Table("bronze", "score", 1, 0)]
    assert fp.one_of_a_kind(found, {"place", "score"}) == {"score"}


def test_a_model_whose_table_can_be_the_only_copy_is_copied(tmp_path):
    models = tmp_path / "dbt_project" / "models"
    models.mkdir(parents=True)
    (models.parent / "dbt_project.yml").write_text(PROJECT)
    for name, hook in {"plain": "", "loaded": "{{ bootstrap_loader_bronze() }}", "guarded": "{{ guard_no_shrink(this) }}"}.items():
        (models / f"{name}.sql").write_text("{{ config(materialized='table') }} " + hook + " select 1")
    assert fp.rebuilt_by_dbt(models) == {"plain"}


def test_no_models_folder_copies_nothing_rather_than_guessing(tmp_path):
    models = tmp_path / "models"
    models.mkdir()
    with pytest.raises(SystemExit, match="dbt_project.yml was not found"):
        fp.rebuilt_by_dbt(models)
    (tmp_path / "dbt_project.yml").write_text(PROJECT)
    with pytest.raises(SystemExit, match="No dbt model"):
        fp.rebuilt_by_dbt(models)


def test_a_table_made_during_the_round_is_added_before_the_last_pieces(tmp_path):
    rnd = a_round(tmp_path, "one")
    rnd.state["pieces"] = fp.make_plan([fp.Table("bronze", "one", MB, 0)])
    rnd.pieces()[1]["status"] = "done"
    now = [fp.Table("bronze", "one", MB, 0), fp.Table("bronze", "new", MB, 0), fp.Table("bronze", "huge", 2 * GB, 0)]
    assert fp.add_missing(rnd, now) == 2 and fp.add_missing(rnd, now) == 0
    assert [p["name"] for p in rnd.pieces()] == [
        "00_structure", "bronze__bundle_01", "bronze__bundle_02", "bronze__huge", "98_structure_at_the_end", "99_indexes_and_keys",
    ]  # fmt: skip


def test_no_table_is_added_once_the_last_structure_is_copied(tmp_path):
    rnd = a_round(tmp_path, "one")
    rnd.state["pieces"] = fp.make_plan([fp.Table("bronze", "one", MB, 0)])
    rnd.pieces()[-2]["status"] = "done"
    assert fp.add_missing(rnd, [fp.Table("bronze", "new", MB, 0)]) == 0 and len(rnd.pieces()) == 4


def test_a_piece_too_big_for_the_disk_does_not_hold_up_the_others(tmp_path, pg_bin, lock, monkeypatch):
    rnd = a_round(tmp_path, "huge", "small")
    rnd.pieces()[0]["raw"] = 10 * GB
    monkeypatch.setattr(fp, "enough_room", lambda folder, need, floor: need < GB)
    with pytest.raises(RuntimeError, match="could not be copied: huge"):
        night(rnd, FakeDrive(), pg_bin)
    assert [p["name"] for p in rnd.pieces("done")] == ["small"]


def test_a_stop_during_an_upload_ends_the_night_at_once(tmp_path, pg_bin, lock):
    drive = FakeDrive()
    drive.drop = 10**6

    def private():
        if any(c[0] == "copyto" for c in drive.calls):  # an upload failed and waits 30 seconds to try again
            raise SystemExit("Stopped before the night was over.")

    began = time.time()
    with pytest.raises(SystemExit, match="Stopped"):
        night(a_round(tmp_path, "one", "two", "three"), drive, pg_bin, seconds=3600, private=private)
    assert time.time() - began < 20


def test_the_last_pieces_wait_until_every_other_piece_is_copied(tmp_path, pg_bin, lock):
    rnd, drive = a_round(tmp_path, "broken", "good"), FakeDrive()
    rnd.state["pieces"] += [fp.blank(n, a) for n, a in fp.LAST.items()]
    with pytest.raises(RuntimeError, match="broken"):
        night(rnd, drive, pg_bin)
    assert {p["name"] for p in rnd.pieces("pending")} == {"broken", *fp.LAST}


def test_a_table_that_is_not_in_the_archive_fails_its_piece(tmp_path, pg_bin, lock):
    rnd = a_round(tmp_path, "one")
    piece = rnd.pieces()[0]
    piece["tables"].append('"bronze"."lost"')
    piece["args"] += ["-t", '"bronze"."lost"']
    with pytest.raises(RuntimeError, match="could not be copied"):
        night(rnd, FakeDrive(), pg_bin)
    assert fp.Round(rnd.folder).pieces()[0]["status"] == "pending"


def test_drive_refusing_every_upload_is_a_failure_not_the_end_of_the_night(tmp_path, pg_bin, lock, monkeypatch):
    monkeypatch.setattr(fp, "UPLOAD_WAITS", (0, 0.01, 0.01, 0.01))
    drive = FakeDrive()
    drive.drop = 10**6
    with pytest.raises(RuntimeError, match="failed four times"):
        night(a_round(tmp_path, "one"), drive, pg_bin, seconds=3600)


def test_a_late_start_does_nothing_and_a_late_round_still_sends_its_alert(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(fp, "alert", lambda *a: sent.append(a))
    monkeypatch.setenv("NEON_DATABASE_URL_DEV", URL)
    monkeypatch.setattr(fp, "read_tables", lambda *a: pytest.fail("it started"))
    two_hours_ago = (datetime.now(fp.CENTRAL) - timedelta(hours=2)).strftime("%H:%M")
    assert fp.main(["--home", str(tmp_path), "--alert", "--until", two_hours_ago]) == 0
    assert not sent
    rnd = a_round(tmp_path, "one")
    rnd.state["started_at"] = (datetime.now(fp.CENTRAL) - timedelta(days=11)).isoformat()
    rnd.save()
    assert fp.main(["--home", str(tmp_path), "--alert", "--until", two_hours_ago]) == 0
    assert [s[0] for s in sent] == ["Warehouse backup is late"]


def test_a_stop_from_systemd_sends_the_alert(tmp_path, monkeypatch):
    sent = []
    before = fp.signal.getsignal(fp.signal.SIGTERM)
    monkeypatch.setattr(fp, "alert", lambda *a: sent.append(a))

    def stopped(*_):
        fp.os.kill(fp.os.getpid(), fp.signal.SIGTERM)
        time.sleep(5)

    monkeypatch.setattr(fp, "one_night", stopped)
    try:
        with pytest.raises(SystemExit):
            fp.main(["--home", str(tmp_path), "--alert"])
    finally:
        fp.signal.signal(fp.signal.SIGTERM, before)
    assert [s[0] for s in sent] == ["Warehouse backup failed"]


def test_a_downloaded_round_is_whole_only_with_every_part_unchanged(tmp_path, pg_bin, lock):
    rnd, drive = a_round(tmp_path, "one"), FakeDrive()
    night(rnd, drive, pg_bin)
    fp.finish(rnd, "gdrive:open-navigator-backups/db", drive)
    down = tmp_path / "down"
    down.mkdir()
    assert "missing" in fp.check_copy(down)[0]
    for path, data in drive.files.items():
        (down / path.rsplit("/", 1)[1]).write_bytes(data)
    assert fp.check_copy(down) == []
    first, second = sorted(down.glob("one.dump.*"))[:2]
    first.write_bytes(b"spoiled")
    second.rename(tmp_path / "elsewhere")
    assert fp.check_copy(down) == [f"{first.name} differs from what was copied", f"{second.name} is missing"]


def test_the_record_that_does_not_reach_drive_leaves_the_round_unfinished(tmp_path, pg_bin, lock):
    rnd, drive = a_round(tmp_path, "one"), FakeDrive()
    night(rnd, drive, pg_bin)
    drive.spoil = True
    with pytest.raises(RuntimeError, match="record could not be copied"):
        fp.finish(rnd, "gdrive:open-navigator-backups/db", drive)
    assert not rnd.finished and not fp.Round(rnd.folder).finished


def test_a_second_try_sends_the_same_record_and_never_writes_over_one(tmp_path, pg_bin, lock):
    rnd, drive = a_round(tmp_path, "one"), FakeDrive()
    night(rnd, drive, pg_bin)
    fp.finish(rnd, "gdrive:open-navigator-backups/db", drive)
    first = dict(drive.files)
    again = fp.Round(rnd.folder)
    again.state.pop("finished_at")  # as if the machine stopped before the last save
    time.sleep(1.1)
    fp.finish(again, "gdrive:open-navigator-backups/db", drive)
    assert drive.files == first and again.finished
    assert all("--immutable" in c for c in drive.calls if c[0] == "copyto")


def test_the_newest_rclone_is_used_and_an_old_one_stops_the_run(monkeypatch):
    fp.rclone_bin.cache_clear()
    monkeypatch.setattr(fp, "rclone_version", lambda b: (1, 76) if "local" in b else (1, 60))
    assert fp.rclone_bin().endswith("/.local/bin/rclone")
    fp.rclone_bin.cache_clear()
    monkeypatch.setattr(fp, "rclone_version", lambda b: (1, 60))
    with pytest.raises(SystemExit, match="or newer is needed"):
        fp.rclone_bin()
    fp.rclone_bin.cache_clear()


def test_the_indexes_wait_for_the_last_structure(tmp_path, pg_bin, lock, monkeypatch):
    rnd = a_round(tmp_path, "one")
    structure, indexes = fp.LAST
    rnd.state["pieces"] += [fp.blank(n, fp.LAST[n]) for n in (indexes, structure)]
    assert fp.add_missing(rnd, []) == 0
    assert [p["name"] for p in rnd.pieces()][-2:] == [structure, indexes]
    assert fp.before_last("one", structure) and fp.before_last(structure, indexes) and not fp.before_last(indexes, structure)
    rnd.pieces()[-2]["raw"] = 10 * GB  # the structure can't be copied tonight
    monkeypatch.setattr(fp, "enough_room", lambda folder, need, floor: need < GB)
    with pytest.raises(RuntimeError, match=structure):
        night(rnd, FakeDrive(), pg_bin)
    assert [p["name"] for p in rnd.pieces("pending")] == [structure, indexes]


def cut_short(tmp_path, pg_bin, on_drive: int):
    """A round stopped after its dump, with ``on_drive`` parts uploaded and the last part here left short."""
    rnd, drive = a_round(tmp_path, "one"), FakeDrive()
    drive.drop = 10**6
    assert not night(rnd, drive, pg_bin, seconds=3)
    drive.drop = 0
    piece = rnd.pieces("dumped")[0]
    assert len(piece["parts"]) > on_drive
    for part in piece["parts"][:on_drive]:
        assert fp.upload_part(rnd.folder / part["name"], f"gdrive:open-navigator-backups/db/{rnd.name}/{part['name']}", part, drive)
    last = rnd.folder / piece["parts"][-1]["name"]
    last.write_bytes(last.read_bytes()[:-1])
    rnd.save()
    return fp.Round(rnd.folder), drive


def test_a_damaged_part_is_dumped_again_when_none_is_on_drive(tmp_path, pg_bin, lock):
    rnd, drive = cut_short(tmp_path, pg_bin, on_drive=0)
    # part 0 may reach Drive before the damaged one is read, so only the damaged one is left to send
    for part in rnd.pieces()[0]["parts"][:-1]:
        (rnd.folder / part["name"]).write_bytes(b"")
    with pytest.raises(RuntimeError, match="could not be copied: one"):
        night(rnd, drive, pg_bin)
    assert not drive.files and fp.Round(rnd.folder).pieces()[0]["status"] == "pending"
    assert night(fp.Round(rnd.folder), drive, pg_bin) and drive.files


def test_a_damaged_part_is_left_for_a_person_when_others_are_on_drive(tmp_path, pg_bin, lock):
    rnd, drive = cut_short(tmp_path, pg_bin, on_drive=1)
    sent = dict(drive.files)
    with pytest.raises(RuntimeError, match="could not be copied: one"):
        night(rnd, drive, pg_bin)
    piece = fp.Round(rnd.folder).pieces()[0]
    assert piece["status"] == "dumped" and piece["parts"][0]["uploaded"] and not piece["parts"][-1]["uploaded"]
    assert sent.items() <= drive.files.items()


def test_a_round_from_before_removed_tables_were_noted_can_be_checked(tmp_path):
    part = b"rows"
    (tmp_path / "one.dump.0000").write_bytes(part)
    piece = {"name": "one", "status": "done", "rows": {}, "parts": [{"name": "one.dump.0000", "bytes": 4, "sha256": hashlib.sha256(part).hexdigest()}]}
    (tmp_path / "state.json").write_text(json.dumps({"finished_at": NOW.isoformat(), "pieces": [piece]}))
    assert fp.prove(tmp_path, None) == 0


@pytest.mark.parametrize(
    ("linux", "windows", "need", "fits"),
    [
        (400, 21, 6, True),  # C: on 31 December 2026, and the largest piece left out that night (#5866)
        (400, 17, 6, False),  # with no Linux disk file found, the whole dump is counted as new on C:
        (25, 100, 6, False),  # the Linux disk keeps its own, higher floor
        (26, 18, 6, True),
    ],
)
def test_each_disk_has_its_own_floor(monkeypatch, tmp_path, linux, windows, need, fits):
    c_drive = tmp_path / "c"
    c_drive.mkdir()
    free = {tmp_path: linux * GB, c_drive: windows * GB}
    monkeypatch.setattr(fp.shutil, "disk_usage", lambda d: SimpleNamespace(free=free[d]))
    assert fp.enough_room(tmp_path, need * GB, 20 * GB, windows=c_drive) is fits


def test_with_no_windows_disk_only_the_linux_floor_counts(monkeypatch, tmp_path):
    monkeypatch.setattr(fp.shutil, "disk_usage", lambda d: SimpleNamespace(free=26 * GB))
    assert fp.enough_room(tmp_path, 6 * GB, 20 * GB, windows=tmp_path / "none")


def a_c_drive(monkeypatch, tmp_path, *, file_gb: int, used_gb: int, free_gb: int, on_disk_gb: int | None = None) -> Path:
    """A C: drive whose Linux disk file is ``file_gb`` big, of which Linux uses ``used_gb``."""
    windows = tmp_path / "c"
    windows.mkdir()
    blocks = (file_gb if on_disk_gb is None else on_disk_gb) * GB // 512
    disk = SimpleNamespace(stat=lambda: SimpleNamespace(st_size=file_gb * GB, st_blocks=blocks))
    sizes = {tmp_path: SimpleNamespace(free=400 * GB, used=used_gb * GB), windows: SimpleNamespace(free=free_gb * GB)}
    monkeypatch.setattr(fp.shutil, "disk_usage", lambda d: sizes[d])
    monkeypatch.setattr(fp, "wsl_disk_file", lambda w: disk)
    return windows


@pytest.mark.parametrize(
    ("used", "free", "need", "fits"),
    [
        (556, 21, 16, True),  # 1 January 2027: 85 GB spare, half is counted, so nothing is new on C: (#6016)
        (556, 12, 16, True),
        (556, 11, 16, False),  # C: is under its floor already
        (621, 21, 19, True),  # 10 GB counted, so 9 of the 19 are new
        (621, 21, 20, False),
        (641, 21, 10, False),  # the file has no spare room, so all of it is new
        (650, 21, 9, True),
    ],
)
def test_room_the_linux_disk_file_already_has_is_not_new_on_c(monkeypatch, tmp_path, used, free, need, fits):
    windows = a_c_drive(monkeypatch, tmp_path, file_gb=641, used_gb=used, free_gb=free)
    assert fp.enough_room(tmp_path, need * GB, 20 * GB, windows=windows) is fits


def test_only_what_the_disk_file_really_takes_on_c_is_counted(monkeypatch, tmp_path):
    windows = a_c_drive(monkeypatch, tmp_path, file_gb=641, used_gb=556, free_gb=21, on_disk_gb=560)
    assert fp.reserved_room(tmp_path, windows) == 2 * GB


def test_the_linux_disk_file_is_found_only_when_there_is_one(tmp_path):
    first = tmp_path / "Users/me/AppData/Local/Packages/Ubuntu/LocalState/ext4.vhdx"
    second = tmp_path / "Users/me/AppData/Local/wsl/{1}/ext4.vhdx"
    assert fp.wsl_disk_file(tmp_path) is None and fp.reserved_room(tmp_path, tmp_path) == 0
    for disk, found in ((first, first), (second, None)):
        disk.parent.mkdir(parents=True)
        disk.write_bytes(b"x")
        fp.wsl_disk_file.cache_clear()
        assert fp.wsl_disk_file(tmp_path) == found
    assert fp.reserved_room(tmp_path, tmp_path) == 0


def test_a_dump_stops_and_gives_its_room_back_when_a_disk_falls_under_its_floor(tmp_path, pg_bin, lock, monkeypatch):
    rnd, drive = a_round(tmp_path, "one", "two"), FakeDrive()
    for piece in rnd.pieces():
        piece["raw"] = 2 * MB
    checks = []

    def room(folder, need, floor):
        if need == 0:  # asked while a dump is written
            checks.append(sorted(p.name for p in folder.glob("*.dump.*")))
            return len(checks) != 1
        return True

    monkeypatch.setattr(fp, "ROOM_CHECK_BYTES", 1)
    monkeypatch.setattr(fp, "enough_room", room)
    with pytest.raises(RuntimeError, match="could not be copied: one"):
        night(rnd, drive, pg_bin)
    assert len(checks) > 1 and [p["name"] for p in rnd.pieces("done")] == ["two"]
    assert rnd.pieces("pending")[0]["failed"] == 1
    assert not list(rnd.folder.glob("one.dump.*")) and all("one.dump" not in f for f in drive.files)
