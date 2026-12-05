"""``--resume``, ``--lag-files`` and the https base URL of the GDELT bulk loader (#1682). No network, no database."""

from __future__ import annotations

import io
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import pytest
from ingestion.news import gdelt_gkg as g
from loguru import logger

FIXTURE = Path(__file__).parent / "fixtures" / "news" / "gkg_sample.tsv"
NEWEST = datetime(2026, 12, 4, 3, 0, tzinfo=UTC)


def name(steps_back: int) -> str:
    """The file ``steps_back`` quarter hours before ``NEWEST``."""
    return g.file_name_for(NEWEST - g.STEP * steps_back)


def landed_through(steps_back: int, *, depth: int = 200) -> set[str]:
    """Every file from ``depth`` steps back up to and including ``steps_back`` steps back."""
    return {name(i) for i in range(steps_back, depth)}


# --- which files a resume reads -------------------------------------------------------------

def test_resume_with_an_empty_log_reads_the_last_day():
    names = g.resume_file_names(set(), NEWEST)
    assert len(names) == 96
    assert names[0] == "20261203031500.gkg.csv.zip"
    assert names[-1] == "20261204030000.gkg.csv.zip"


def test_resume_reads_every_file_after_the_newest_landed_oldest_first():
    assert g.resume_file_names(landed_through(8), NEWEST) == [name(i) for i in range(7, -1, -1)]


def test_resume_asks_again_for_a_file_a_past_run_could_not_read():
    gap = name(20)
    names = g.resume_file_names(landed_through(8) - {gap}, NEWEST)
    assert names == [gap] + [name(i) for i in range(7, -1, -1)]


def test_resume_looks_back_one_day_from_the_newest_landed_and_no_further():
    inside, outside = name(8 + 96), name(8 + 97)  # the newest landed is 8 steps back; a day is 96 files
    names = g.resume_file_names(landed_through(8) - {inside, outside}, NEWEST)
    assert inside in names
    assert outside not in names


def test_resume_reads_nothing_when_the_log_is_already_past_the_newest():
    landed = {g.file_name_for(NEWEST + g.STEP * i) for i in range(-120, 3)}
    assert g.resume_file_names(landed, NEWEST) == []


def test_resume_with_the_log_past_the_newest_still_reads_an_older_unread_file():
    landed = {g.file_name_for(NEWEST + g.STEP * i) for i in range(-120, 3)} - {name(5)}
    assert g.resume_file_names(landed, NEWEST) == [name(5)]


def test_resume_ignores_a_log_entry_that_is_not_a_gkg_file_name():
    assert g.resume_file_names(landed_through(8) | {"not-a-file"}, NEWEST)[-1] == name(0)


# --- main(): what is asked for, in which order, and what is written ----------------------------

def _zip_of_fixture() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("x.gkg.csv", FIXTURE.read_text(encoding="utf-8"))
    return buf.getvalue()


class _Resp:
    def __init__(self, status_code: int = 200, content: bytes = b"", text: str = ""):
        self.status_code, self.content, self.text = status_code, content, text


def run_main(monkeypatch, argv, *, landed=frozenset(), listed="20261204040000", listing_text=None, file_status=200):
    """Run ``main(argv)`` with the fetcher and the store replaced. Returns ``(exit code, urls asked, store calls)``.

    GDELT lists ``listed`` as its newest file; with the default lag of four files the newest file read is
    ``NEWEST`` (03:00). ``landed`` is what the file log already holds.
    """
    from ingestion.data_centers import community_events

    urls: list[str] = []
    store_calls: list[str] = []
    payload = _zip_of_fixture()

    class FakeFetcher:
        def __init__(self, **kwargs):
            pass

        def get(self, url):
            urls.append(url)
            if url.endswith("lastupdate.txt"):
                if listing_text is not None:
                    return _Resp(text=listing_text)
                return _Resp(text=f"1 a http://data.gdeltproject.org/gdeltv2/{listed}.gkg.csv.zip\n")
            return _Resp(status_code=file_status, content=payload)

    class FakeConn:
        def commit(self):
            store_calls.append("commit")

        def close(self):
            store_calls.append("close")

    def record(call, result=None):
        def fn(*args, **kwargs):
            store_calls.append(call)
            return result
        return fn

    monkeypatch.setattr(community_events, "PoliteFetcher", FakeFetcher)
    monkeypatch.setattr(g.time, "sleep", lambda s: None)
    monkeypatch.setattr(g.store, "connect", lambda dsn=None: store_calls.append("connect") or FakeConn())
    monkeypatch.setattr(g.store, "processed_files", record("processed_files", set(landed)))
    for write in ("create_tables", "upsert_items", "upsert_links", "record_file"):
        monkeypatch.setattr(g.store, write, record(write, 0))
    code = g.main(argv)
    return code, urls, store_calls


def asked_files(urls: list[str]) -> list[str]:
    return [u.rsplit("/", 1)[-1] for u in urls if not u.endswith("lastupdate.txt")]


def test_every_request_goes_to_https(monkeypatch):
    code, urls, _ = run_main(monkeypatch, ["--last", "1", "--dry-run"])
    assert code == 0 and len(urls) == 2
    assert all(u.startswith("https://data.gdeltproject.org/gdeltv2/") for u in urls), urls


def test_last_stays_an_hour_behind_the_newest_listed(monkeypatch):
    _, urls, _ = run_main(monkeypatch, ["--last", "2", "--dry-run"])
    assert asked_files(urls) == ["20261204024500.gkg.csv.zip", "20261204030000.gkg.csv.zip"]


def test_lag_files_0_reads_up_to_the_newest_listed(monkeypatch):
    _, urls, _ = run_main(monkeypatch, ["--last", "1", "--lag-files", "0", "--dry-run"])
    assert asked_files(urls) == ["20261204040000.gkg.csv.zip"]


def test_since_also_stops_an_hour_behind(monkeypatch):
    _, urls, _ = run_main(monkeypatch, ["--since", "20261204024500", "--dry-run"])
    assert asked_files(urls) == ["20261204024500.gkg.csv.zip", "20261204030000.gkg.csv.zip"]


def test_resume_dry_run_reads_the_file_log_and_writes_nothing(monkeypatch):
    code, urls, store_calls = run_main(monkeypatch, ["--resume", "--dry-run"], landed=landed_through(4))
    assert code == 0
    assert asked_files(urls) == [name(3), name(2), name(1), name(0)]
    assert store_calls == ["connect", "processed_files", "close"]


def test_resume_lands_the_new_files_and_creates_the_tables_before_reading_the_log(monkeypatch):
    code, urls, store_calls = run_main(monkeypatch, ["--resume"], landed=landed_through(2))
    assert code == 0
    assert asked_files(urls) == [name(1), name(0)]
    assert store_calls.index("create_tables") < store_calls.index("processed_files")
    assert store_calls.count("record_file") == 2
    assert store_calls[-1] == "close"


def test_resume_is_capped_oldest_first_and_says_how_many_it_left(monkeypatch):
    lines: list[str] = []
    sink = logger.add(lambda message: lines.append(str(message)), level="WARNING", format="{message}")
    try:
        _, urls, _ = run_main(monkeypatch, ["--resume", "--max-files", "2", "--dry-run"])
    finally:
        logger.remove(sink)
    assert asked_files(urls) == ["20261203031500.gkg.csv.zip", "20261203033000.gkg.csv.zip"]
    assert any("94 file(s) left unread" in line for line in lines), lines


def test_resume_reads_at_most_four_days_by_default(monkeypatch):
    ten_days_back = landed_through(960, depth=1100)
    _, urls, _ = run_main(monkeypatch, ["--resume", "--dry-run"], landed=ten_days_back)
    files = asked_files(urls)
    assert len(files) == 384
    assert files[0] == name(959)  # the first file after the newest landed: it catches up from the old end


def test_resume_max_files_0_reads_everything(monkeypatch):
    _, urls, _ = run_main(monkeypatch, ["--resume", "--max-files", "0", "--dry-run"],
                          landed=landed_through(500, depth=700))
    assert len(asked_files(urls)) == 500


def test_last_and_since_keep_reading_everything_by_default(monkeypatch):
    _, urls, _ = run_main(monkeypatch, ["--last", "400", "--dry-run"])
    assert len(asked_files(urls)) == 400


@pytest.mark.parametrize("other", [["--last", "2"], ["--since", "20261204000000"]])
def test_resume_cannot_be_combined_with_last_or_since(monkeypatch, other):
    with pytest.raises(SystemExit) as stopped:
        run_main(monkeypatch, ["--resume", *other, "--dry-run"])
    assert stopped.value.code == 2


def test_lag_files_cannot_be_negative(monkeypatch):
    with pytest.raises(SystemExit) as stopped:
        run_main(monkeypatch, ["--last", "1", "--lag-files", "-1", "--dry-run"])
    assert stopped.value.code == 2


def test_max_files_cannot_be_negative(monkeypatch):
    with pytest.raises(SystemExit) as stopped:
        run_main(monkeypatch, ["--resume", "--max-files", "-1", "--dry-run"])
    assert stopped.value.code == 2


def test_last_with_max_files_keeps_the_newest(monkeypatch):
    _, urls, _ = run_main(monkeypatch, ["--last", "5", "--max-files", "2", "--dry-run"])
    assert asked_files(urls) == ["20261204024500.gkg.csv.zip", "20261204030000.gkg.csv.zip"]


def test_a_listing_with_no_gkg_file_ends_the_run_with_exit_code_2(monkeypatch):
    code, urls, _ = run_main(monkeypatch, ["--resume", "--dry-run"], listing_text="<html>temporarily unavailable</html>")
    assert code == 2
    assert asked_files(urls) == []


def test_resume_exits_2_and_closes_the_connection_when_gdelt_refuses_a_file(monkeypatch):
    code, urls, store_calls = run_main(monkeypatch, ["--resume"], landed=landed_through(2), file_status=403)
    assert code == 2
    assert asked_files(urls) == [name(1)]  # it stops at the refusal: the next file is not asked for
    assert "record_file" not in store_calls
    assert store_calls[-1] == "close"


# --- a file that cannot be read must not stop the run, or every later resume stops at it too ---------------

def _zip_with_broken_compressed_data() -> bytes:
    """A zip whose header is intact and whose deflate stream is not, so reading it raises ``zlib.error``."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("x.gkg.csv", FIXTURE.read_text(encoding="utf-8"))
    data = bytearray(buf.getvalue())
    with zipfile.ZipFile(io.BytesIO(bytes(data))) as zf:
        info = zf.infolist()[0]
    start = info.header_offset + 30 + len(info.filename.encode()) + len(info.extra)
    data[start:start + info.compress_size] = b"\xff" * info.compress_size
    return bytes(data)


def test_the_broken_zip_really_raises_something_other_than_badzipfile():
    import zlib

    with pytest.raises(zlib.error):
        g.read_zip_text(_zip_with_broken_compressed_data())


def test_a_file_with_broken_compressed_data_is_skipped_and_the_run_goes_on():
    answers = {name(1): _Resp(content=_zip_with_broken_compressed_data()), name(0): _Resp(content=_zip_of_fixture())}

    class Fetcher:
        def get(self, url):
            return answers[url.rsplit("/", 1)[-1]]

    totals = g.run([name(1), name(0)], fetcher=Fetcher(), patterns=g.keyword_regex(g.load_topics(None)), dry_run=True)
    assert totals["unreadable"] == 1
    assert totals["files"] == 1 and totals["rows_seen"] == 8


# --- the file log read ------------------------------------------------------------------------

class _Cursor:
    """Stands in for a psycopg2 cursor: answers ``to_regclass`` with ``exists`` and the file names after it."""

    def __init__(self, exists: bool, names: list[str]):
        self.exists, self.names, self.executed = exists, names, []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.executed.append(" ".join(sql.split()))

    def fetchone(self):
        return ("bronze.bronze_news_gdelt_file",) if self.exists else (None,)

    def fetchall(self):
        return [(n,) for n in self.names]


class _Conn:
    def __init__(self, cursor):
        self._cursor = cursor

    def cursor(self):
        return self._cursor


def test_processed_files_is_empty_and_asks_nothing_more_when_the_file_log_does_not_exist():
    cursor = _Cursor(exists=False, names=["never-read"])
    assert g.store.processed_files(_Conn(cursor)) == set()
    assert len(cursor.executed) == 1 and "to_regclass" in cursor.executed[0]


def test_processed_files_returns_the_landed_names():
    cursor = _Cursor(exists=True, names=[name(1), name(0)])
    assert g.store.processed_files(_Conn(cursor)) == {name(1), name(0)}

