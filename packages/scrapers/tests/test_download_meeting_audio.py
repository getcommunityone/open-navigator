"""Unit tests for scrapers.youtube.download_meeting_audio (#1255): no network, no database."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from scrapers.youtube import download_meeting_audio as dma


def _row(**kw):
    base = {
        "video_id": "Am_yPVh-Rik",
        "video_url": "https://www.youtube.com/watch?v=Am_yPVh-Rik",
        "title": "GFPS School Board Meeting (January 5th, 2026)",
        "meeting_date": date(2026, 1, 5),
        "event_date": None,
        "channel_id": "UCabc123",
        "channel_title": "Grand Forks Public Schools",
        "jurisdiction_name": "Grand Forks",
        "state_code": "ND",
        "duration_minutes": 60,
        "audio_file_path": None,
        "audio_downloaded_at": None,
    }
    base.update(kw)
    return base


def test_target_relpath_keeps_legacy_layout_and_adds_video_id():
    rel = dma.target_relpath(_row())
    assert rel.startswith(
        "nd/grand_forks_public_schools_ucabc123/2026-01-05_GFPS School Board"
    )
    assert rel.endswith(" [Am_yPVh-Rik].opus")


def test_block_errors_detected():
    assert dma.is_block_error(
        "ERROR: unable to download: HTTP Error 429: Too Many Requests"
    )
    assert dma.is_block_error("Sign in to confirm you're not a bot")
    assert dma.is_block_error("HTTP Error 403: Forbidden")
    assert not dma.is_block_error("This video is not available")


def test_estimate_fills_unknown_durations_with_average():
    est = dma.estimate(
        [
            _row(duration_minutes=60),
            _row(duration_minutes=120),
            _row(duration_minutes=None),
        ],
        64,
    )
    assert est["videos"] == 3
    assert est["hours"] == 4.5  # 60 + 120 + 90 minutes
    assert est["gb"] == pytest.approx(4.5 * 3600 * 8000 / 1e9, abs=0.1)


def test_scope_sql_excludes_non_meetings():
    sql = dma.scope_sql("data-centers")
    assert "data_center_meeting_mention" in sql and "data_center_meeting_lean" in sql
    assert "COALESCE(k.is_public_meeting, true)" in sql
    with pytest.raises(ValueError):
        dma.scope_sql("everything")


def _inv(target=(), local=()):
    inv = dma.Inventory()
    for rel in target:
        inv.add(dma.Location("target", "gdrive:CommunityOne/youtube_audio", rel, 10))
    for rel in local:
        inv.add(dma.Location("local", "/data/cache/youtube_audio", rel, 10))
    return inv


def test_video_id_in_any_filename_counts_as_held():
    inv = _inv(target=["misc/whatever_Am_yPVh-Rik.m4a"])
    p = dma.plan([_row()], inv)
    assert len(p.on_target) == 1 and not p.download


def test_legacy_name_and_tracked_path_match():
    legacy = (
        "nd/x_ucabc123/2026-01-05_GFPS School Board Meeting (January 5th, 2026).opus"
    )
    assert dma.plan([_row()], _inv(target=[legacy])).on_target
    tracked = _row(title=None, audio_file_path="al/mobile_uc/2026-05-05_x.opus")
    assert dma.plan(
        [tracked], _inv(local=["al/mobile_uc/2026-05-05_x.opus"])
    ).upload_local


def test_tracked_without_file_is_skipped_not_downloaded():
    p = dma.plan([_row(audio_file_path="gone/elsewhere.opus")], _inv())
    assert p.tracked_only and not p.download


def test_local_only_is_uploaded_not_downloaded(tmp_path: Path):
    src_root = tmp_path / "cache"
    (src_root / "nd" / "gfps_ucabc123").mkdir(parents=True)
    src = (
        src_root
        / "nd"
        / "gfps_ucabc123"
        / "2026-01-05_GFPS School Board Meeting (January 5th, 2026).opus"
    )
    src.write_bytes(b"x" * 100)
    out = tmp_path / "out"
    inv = dma.build_inventory(None, {}, [src_root])
    p = dma.plan([_row()], inv)
    called = []
    stats = dma.run(
        p,
        dma.LocalTarget(out),
        None,
        limit=None,
        kbps=64,
        cookies=None,
        sleep_seconds=0,
        max_blocks=3,
        temp_root=tmp_path,
        downloader=lambda *a: called.append(a),
        sleeper=lambda s: None,
    )
    assert stats.uploaded_existing == 1 and not called
    assert src.exists()  # the original is never deleted
    assert any(out.rglob("*Am_yPVh-Rik*.opus"))


def test_run_stops_after_repeated_blocks(tmp_path: Path):
    rows = [_row(video_id=f"vid{i:08d}") for i in range(5)]
    p = dma.plan(rows, dma.Inventory())

    def blocked(*_a):
        raise dma.Blocked("HTTP Error 429")

    pauses = []
    with pytest.raises(SystemExit) as exc:
        dma.run(
            p,
            dma.LocalTarget(tmp_path / "out"),
            None,
            limit=None,
            kbps=64,
            cookies=None,
            sleep_seconds=5,
            max_blocks=3,
            temp_root=tmp_path,
            downloader=blocked,
            sleeper=pauses.append,
        )
    assert exc.value.code == dma.EXIT_BLOCKED
    assert len(pauses) == 2 and pauses[1] > pauses[0]  # backs off, then stops
    assert not list(tmp_path.glob("audio_*"))  # temp dirs cleaned


def test_successful_download_moves_temp_file_and_cleans_up(tmp_path: Path):
    def fake(url, stem, kbps, cookies):
        out = stem.with_suffix(".opus")
        out.write_bytes(b"y" * 50)
        return out

    p = dma.plan([_row()], dma.Inventory())
    stats = dma.run(
        p,
        dma.LocalTarget(tmp_path / "out"),
        None,
        limit=1,
        kbps=64,
        cookies=None,
        sleep_seconds=0,
        max_blocks=3,
        temp_root=tmp_path,
        downloader=fake,
        sleeper=lambda s: None,
    )
    assert stats.done == 1 and stats.bytes_uploaded == 50
    assert not list(tmp_path.glob("audio_*"))


def test_legacy_name_in_another_channel_is_not_held():
    other = "va/some_town_ucother999/2026-01-05_GFPS School Board Meeting (January 5th, 2026).opus"
    p = dma.plan([_row()], _inv(local=[other]))
    assert p.download and not p.upload_local


def test_legacy_name_in_same_channel_folder_is_held():
    same = "nd/whatever_slug_ucabc123/2026-01-05_GFPS School Board Meeting (January 5th, 2026).opus"
    assert dma.plan([_row()], _inv(local=[same])).upload_local


class _ShortTarget(dma.LocalTarget):
    """Reports one byte fewer than written, to exercise the size check."""

    def put(self, local, relpath, *, move):
        return super().put(local, relpath, move=move) - 1


def test_size_mismatch_removes_our_copy(tmp_path: Path):
    def fake(url, stem, kbps, cookies):
        out = stem.with_suffix(".opus")
        out.write_bytes(b"z" * 40)
        return out

    out_dir = tmp_path / "out"
    stats = dma.run(
        dma.plan([_row()], dma.Inventory()),
        _ShortTarget(out_dir),
        None,
        limit=1,
        kbps=64,
        cookies=None,
        sleep_seconds=0,
        max_blocks=3,
        temp_root=tmp_path,
        downloader=fake,
        sleeper=lambda s: None,
    )
    assert stats.failed == 1 and stats.done == 0
    assert not list(out_dir.rglob("*.opus"))  # a bad copy never counts as held next run


class _FailingConn:
    def __init__(self):
        self.rolled_back = 0

    def cursor(self):
        raise RuntimeError("permission denied")

    def rollback(self):
        self.rolled_back += 1


def test_db_failure_after_upload_rolls_back_and_continues(tmp_path: Path):
    def fake(url, stem, kbps, cookies):
        out = stem.with_suffix(".opus")
        out.write_bytes(b"q" * 10)
        return out

    conn = _FailingConn()
    rows = [_row(video_id="aaaaaaaaaaa"), _row(video_id="bbbbbbbbbbb")]
    stats = dma.run(
        dma.plan(rows, dma.Inventory()),
        dma.LocalTarget(tmp_path / "out"),
        conn,
        limit=None,
        kbps=64,
        cookies=None,
        sleep_seconds=0,
        max_blocks=3,
        temp_root=tmp_path,
        downloader=fake,
        sleeper=lambda s: None,
    )
    assert stats.done == 2 and stats.not_recorded == 2 and conn.rolled_back == 2


def test_rclone_listing_parses_rclone_output(monkeypatch):
    class P:
        returncode = 0
        stdout = "123\tva/x_uc1/2026-01-05_a [abcdefghijk].opus\n9\tnotes.txt\n"
        stderr = ""

    monkeypatch.setattr(dma.subprocess, "run", lambda *a, **k: P())
    files = dma.RcloneTarget(
        remote="gdrive", root="CommunityOne/youtube_audio"
    ).listing()
    assert files == {"va/x_uc1/2026-01-05_a [abcdefghijk].opus": 123}


def test_rclone_listing_missing_folder_is_empty(monkeypatch):
    class P:
        returncode = 3
        stdout = ""
        stderr = "error listing: directory not found"

    monkeypatch.setattr(dma.subprocess, "run", lambda *a, **k: P())
    assert dma.RcloneTarget().listing() == {}


def test_default_storage_is_azure(monkeypatch):
    """#3633: with no flag and no STORAGE_TARGET, audio goes to the Azure meeting-audio container."""
    monkeypatch.delenv("STORAGE_TARGET", raising=False)
    target = dma.build_target(dma.parse_args(["--data-centers-2026"]))
    assert isinstance(target, dma.AzureAudioTarget) and dma.target_layout(target) == "jurisdiction"
    assert target.display("al/x.opus") == "https://stopennavprodeus001.blob.core.windows.net/meeting-audio/al/x.opus"


def test_storage_gdrive_keeps_the_old_google_drive_path(monkeypatch):
    monkeypatch.delenv("STORAGE_TARGET", raising=False)
    target = dma.build_target(dma.parse_args(["--data-centers-2026", "--storage", "gdrive"]))
    assert isinstance(target, dma.RcloneTarget)
    assert target.display("") == "gdrive:CommunityOne/youtube_audio"
    other = dma.build_target(dma.parse_args(["--storage", "gdrive", "--source", "suiteone"]))
    assert other.display("") == "gdrive:CommunityOne/suiteone_audio"
    # The older --target flag still means the same and wins over the setting.
    monkeypatch.setenv("STORAGE_TARGET", "azure")
    assert isinstance(dma.build_target(dma.parse_args(["--target", "gdrive"])), dma.RcloneTarget)


def test_storage_target_setting_and_local(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("STORAGE_TARGET", "local")
    monkeypatch.setenv("STORAGE_LOCAL_ROOT", str(tmp_path))
    target = dma.build_target(dma.parse_args([]))
    assert isinstance(target, dma.LocalTarget) and target.output_dir == tmp_path / "meeting-audio"


class _FakeStore:
    def __init__(self):
        self.blobs: dict[str, bytes] = {}

    def put(self, path, local_file):
        self.blobs[path] = Path(local_file).read_bytes()
        return len(self.blobs[path])

    def list(self, prefix):
        return {p: len(b) for p, b in self.blobs.items() if p.startswith(prefix)}

    def remove(self, path):
        self.blobs.pop(path, None)

    def display(self, path):
        return f"az://{path}"


def test_azure_target_uploads_to_state_jurisdiction_path_checks_size_and_deletes_temp(tmp_path: Path):
    store = _FakeStore()
    target = dma.AzureAudioTarget(store=store)
    row = _row(jurisdiction_id="grand_forks_3832060")
    rel = dma.target_relpath(row, dma.target_layout(target))
    assert rel.startswith("nd/grand_forks_3832060/2026-01-05_GFPS")
    assert rel.endswith(" [Am_yPVh-Rik].opus") and rel.count("/") == 2
    local = tmp_path / "a.opus"
    local.write_bytes(b"x" * 1000)
    assert dma.store_verified(target, local, rel, move=True) == 1000
    assert not local.exists()  # the temp copy goes only after the size check
    assert store.blobs[f"meeting-audio/{rel}"] == b"x" * 1000
    assert target.listing() == {rel: 1000}


def test_azure_size_mismatch_removes_the_blob_and_keeps_the_local_file(tmp_path: Path):
    class Short(_FakeStore):
        def put(self, path, local_file):
            super().put(path, local_file)
            return 1

    store = Short()
    target = dma.AzureAudioTarget(store=store)
    local = tmp_path / "a.opus"
    local.write_bytes(b"x" * 10)
    with pytest.raises(RuntimeError, match="size mismatch"):
        dma.store_verified(target, local, "nd/x/a.opus", move=True)
    assert store.blobs == {} and local.exists()


def test_local_target_still_works(tmp_path: Path):
    args = dma.parse_args(["--target", "local", "--output-dir", str(tmp_path)])
    assert isinstance(dma.build_target(args), dma.LocalTarget)


# --- all-meetings scope (#2970) ---


def test_all_meetings_scope_reads_every_catalogued_government_video():
    sql = dma.scope_sql("all-meetings")
    assert "FROM bronze.bronze_event_youtube" in sql.split("),")[0]
    assert "jurisdiction_id IS NOT NULL" in sql
    assert "data_center_meeting" not in sql
    # Same tail as the data-centers scope: non-meetings drop out, tracking aggregated per video.
    assert "COALESCE(k.is_public_meeting, true)" in sql
    assert sql.split("y0 AS")[1] == dma.scope_sql("data-centers").split("y0 AS")[1]


def test_scope_flag_accepts_all_meetings_and_picks_its_bitrate():
    args = dma.parse_args(["--scope", "all-meetings", "--year", "2025", "--dry-run"])
    assert args.scope == "all-meetings" and args.year == 2025
    assert args.opus_bitrate == 24
    assert 16 <= args.opus_bitrate <= 24


def test_transcode_is_mono_at_the_scope_bitrate(tmp_path: Path, monkeypatch):
    src = tmp_path / "a.opus"
    src.write_bytes(b"x")
    calls = []

    def fake_run(argv, check):
        calls.append(argv)
        Path(argv[-1]).write_bytes(b"y")

    monkeypatch.setattr(dma, "audio_bitrate_kbps", lambda p: 120.0)
    monkeypatch.setattr(dma.subprocess, "run", fake_run)
    dma.transcode_if_needed(src, 24)
    argv = calls[0]
    assert argv[argv.index("-ac") + 1] == "1"
    assert argv[argv.index("-b:a") + 1] == "24k"


def test_default_bitrate_is_24_kbps_mono_on_every_scope():
    """#3898: 64 kbps made files about three times the 16-24 kbps plan (#2970)."""
    assert dma.DEFAULT_OPUS_KBPS == 24
    assert dma.parse_args(["--data-centers-2026"]).opus_bitrate == 24
    for scope in dma.SCOPES:
        assert dma.parse_args(["--scope", scope]).opus_bitrate == 24
    assert dma.parse_args(["--data-centers-2026", "--opus-bitrate", "16"]).opus_bitrate == 16


# --- Open Publica meetings on archive.org (#4127) ---

ARCHIVE = "https://archive.org/download/openpublica-x-abc/abc.mp4"


def test_scope_sql_reads_open_publicas_own_link():
    for scope in dma.SCOPES:
        sql = dma.scope_sql(scope)
        assert "public.meeting_openpublica" in sql
        # An Open Publica id never becomes a YouTube watch link.
        assert "NOT LIKE 'openpublica:%%'" in sql
    assert "openpublica" in dma.SCOPES


def test_pick_host_splits_archive_from_youtube_and_leaves_other_hosts_out():
    youtube = _row()
    archive = _row(video_id="openpublica:1", video_url=None, media_url=ARCHIVE)
    portal = _row(video_id="openpublica:2", video_url=None, other_host=True)
    rows = [youtube, archive, portal]
    assert dma.pick_host(rows, "all") == ([youtube, archive], 1)
    assert dma.pick_host(rows, "archive") == ([archive], 1)
    assert dma.pick_host(rows, "youtube") == ([youtube], 1)


def test_archive_audio_is_encoded_and_never_asks_youtube(tmp_path: Path, monkeypatch):
    from llm.gemini import openpublica_audio

    def fake_fetch(url, dest_dir, **kw):
        assert url == ARCHIVE
        src = dest_dir / "source.mp3"
        src.write_bytes(b"mp3")
        return src

    def fake_encode(src, dest, kbps):
        assert kbps == 24
        dest.write_bytes(b"opus")

    def no_ytdlp(*args):
        raise AssertionError("yt-dlp must not run for an archive.org link")

    monkeypatch.setattr(openpublica_audio, "download_audio", fake_fetch)
    monkeypatch.setattr(dma, "encode_opus", fake_encode)
    monkeypatch.setattr(dma, "ydl_options", no_ytdlp)
    out = dma.download_audio(ARCHIVE, tmp_path / "openpublica:1", 24, None)
    assert out == tmp_path / "openpublica:1.opus"
    assert [p.name for p in tmp_path.iterdir()] == ["openpublica:1.opus"]


def test_an_archive_refusal_counts_as_a_block(tmp_path: Path, monkeypatch):
    from llm.gemini import openpublica_audio

    def refuse(url, dest_dir, **kw):
        raise openpublica_audio.DownloadRefused("403 from archive.org: stopping")

    monkeypatch.setattr(openpublica_audio, "download_audio", refuse)
    with pytest.raises(dma.Blocked):
        dma.download_audio(ARCHIVE, tmp_path / "openpublica:1", 24, None)


def test_a_recording_over_the_limit_is_left_for_later_not_failed(tmp_path: Path):
    from llm.gemini.openpublica_audio import TooLarge

    def too_large(url, out_stem, kbps, cookies):
        raise TooLarge("5,180 MB is over the 300 MB limit")

    p = dma.Plan(download=[_row(video_id="openpublica:1", media_url=ARCHIVE)])
    stats = dma.run(
        p, None, None, limit=None, kbps=24, cookies=None, sleep_seconds=0, max_blocks=3,
        temp_root=tmp_path, downloader=too_large, sleeper=lambda s: None,
    )  # fmt: skip
    assert (stats.done, stats.failed, stats.too_large) == (0, 0, 1)


def test_the_scope_read_ends_its_transaction_before_the_run():
    """An open read blocked a dbt table swap for as long as the run lasted (2026-12-16)."""
    from unittest.mock import MagicMock

    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value.fetchall.return_value = [{"video_id": "a"}]
    assert dma.fetch_scope(conn, "data-centers", 2026) == [{"video_id": "a"}]
    conn.rollback.assert_called_once_with()


def _fake_youtube(monkeypatch, answers: list[str | None]) -> list[bool]:
    """Stand-in for yt-dlp: each call takes the next answer (None = it worked); returns whether cookies were sent."""
    import yt_dlp
    from scrapers.youtube import vpn_guard

    sent: list[bool] = []

    class FakeYdl:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def download(self, urls):
            sent.append("cookiefile" in self.opts)
            answer = answers[len(sent) - 1]
            if answer:
                raise RuntimeError(answer)
            Path(self.opts["outtmpl"]).with_suffix(".opus").write_bytes(b"opus")

    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYdl)
    monkeypatch.setattr(vpn_guard, "require_vpn", lambda *a, **k: None)
    return sent


SIGN_IN = "ERROR: [youtube] abc403x: Sign in to confirm you're not a bot"
REFUSED = "ERROR: unable to download video data: HTTP Error 403: Forbidden"


@pytest.mark.parametrize(
    ("answers", "expected", "blocked"),
    [
        ([None], [False], False),  # the usual case: no cookies at all
        ([SIGN_IN, None], [False, True], False),  # asked to sign in: the cookies file, once
        ([SIGN_IN, SIGN_IN], [False, True], True),  # still refused: stop
        ([REFUSED], [False], True),  # a 403 is never retried signed in
    ],
)
def test_cookies_are_sent_only_when_youtube_asks_for_a_sign_in(tmp_path, monkeypatch, answers, expected, blocked):
    """#4149: sending the file every time got every sound file refused."""
    cookies = tmp_path / "cookies.txt"
    cookies.write_text("# Netscape HTTP Cookie File\n")
    sent = _fake_youtube(monkeypatch, answers)
    call = lambda: dma.download_audio("https://www.youtube.com/watch?v=x", tmp_path / "x", 24, cookies, transcode=False)
    if blocked:
        with pytest.raises(dma.Blocked):
            call()
    else:
        assert call().name == "x.opus"
    assert sent == expected


def test_no_cookies_file_means_no_second_try(tmp_path, monkeypatch):
    sent = _fake_youtube(monkeypatch, [SIGN_IN])
    with pytest.raises(dma.Blocked):
        dma.download_audio("https://www.youtube.com/watch?v=x", tmp_path / "x", 24, None, transcode=False)
    assert sent == [False]


class _RecordingCursor:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.log.append((sql, params))


class _RecordingConn:
    def __init__(self):
        self.log = []

    def cursor(self):
        return _RecordingCursor(self.log)

    def commit(self):
        pass


def test_a_stored_recording_is_upserted_into_bronze_meeting_audio():
    conn = _RecordingConn()
    dma._write_audio_row(conn, "aaaaaaaaaaa", "azure://meeting-audio/x.opus", 1234, kbps=24)
    inserts = [p for sql, p in conn.log if "INSERT INTO bronze.bronze_meeting_audio" in sql]
    assert inserts == [("youtube", "aaaaaaaaaaa", "aaaaaaaaaaa", "azure://meeting-audio/x.opus", 1234, 24)]
    sql = next(s for s, _ in conn.log if "INSERT INTO bronze.bronze_meeting_audio" in s)
    assert "ON CONFLICT (source, source_id)" in sql
    assert "PRIMARY KEY (source, source_id)" in dma.AUDIO_DDL


def test_open_publica_ids_are_recorded_under_their_own_source():
    assert dma.audio_source("openpublica:123") == "openpublica"
    assert dma.audio_source("aaaaaaaaaaa") == "youtube"
