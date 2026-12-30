"""#4523: guard_no_lost_keys rolls a rebuild back when it would lose a key it had, unless the key left for a reason."""
from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MACRO_SQL = REPO_ROOT / "dbt_project/macros/guard_no_lost_keys.sql"

# Stand-ins for the warehouse: a transcript mart (ets), its bronze source, the junk-channel gate, a meeting list (mb)
# and the documents table it reads (docs).
SETUP = """
CREATE SCHEMA IF NOT EXISTS g4523;
DROP TABLE IF EXISTS g4523.ets, g4523.bronze_t, g4523.bronze_op_meeting, g4523.bronze_ia, g4523.gated, g4523.mb, g4523.mb__dbt_backup, g4523.docs;
CREATE TABLE g4523.bronze_t (video_id text, transcript_source text, raw_text text);
INSERT INTO g4523.bronze_t VALUES
  ('a', 'youtube_transcript_api', repeat('x', 120)),
  ('b', 'youtube_transcript_api', repeat('x', 120)),
  ('c', 'youtube_transcript_api', repeat('x', 120));
CREATE TABLE g4523.bronze_op_meeting (meeting_id text, video_id text);
INSERT INTO g4523.bronze_op_meeting VALUES
  ('op_promoted', 'a'),
  ('op_padded', ' a '),
  ('op_unpromoted', 'missing_yt'),
  ('op_blank', '   '),
  ('op_null', NULL),
  ('op_tombstone', 'yt_tomb'),
  ('op_excluded', 'yt_excl'),
  ('op_short', 'yt_short'),
  ('op_null_text', 'yt_null_text'),
  ('op_gated', 'z');
CREATE TABLE g4523.bronze_ia (identifier text);
INSERT INTO g4523.bronze_ia VALUES ('held');
CREATE TABLE g4523.gated (video_id text);
INSERT INTO g4523.gated VALUES ('z');
CREATE TABLE g4523.ets (video_id text);
INSERT INTO g4523.ets VALUES ('a'), ('b'), ('c'), ('z'), ('lost1');
CREATE TABLE g4523.docs (video_id text);
INSERT INTO g4523.docs VALUES ('v1'), ('v2');
CREATE TABLE g4523.mb (event_meeting_id bigint, video_id text);
INSERT INTO g4523.mb VALUES (1, 'v1'), (2, 'v2'), (3, 'v3');
"""


class _Rel:
    def __init__(self, schema: str, identifier: str) -> None:
        self.schema, self.identifier = schema, identifier

    def __str__(self) -> str:
        return f'"{self.schema}"."{self.identifier}"'


class _Exceptions:
    @staticmethod
    def raise_compiler_error(msg: str) -> None:
        raise ValueError(msg)


def _macros(identifier: str, allow: object = False):
    raw = re.sub(r"\{#.*?#\}", "", MACRO_SQL.read_text(encoding="utf-8"), flags=re.DOTALL)
    env = jinja2.Environment()
    env.globals.update(
        this=_Rel("g4523", identifier),
        var=lambda name, default=None: allow if name == "allow_lost_rows" else default,
        source=lambda _s, t: {
            "bronze_event_youtube_transcript": "g4523.bronze_t",
            "bronze_openpublica_meeting": "g4523.bronze_op_meeting",
            "bronze_internet_archive_transcript": "g4523.bronze_ia",
        }[t],
        ref=lambda name: {"int_youtube_gated_video": "g4523.gated", "event_documents": "g4523.docs"}[name],
        exceptions=_Exceptions,
    )
    return env.from_string(raw).module


def _incremental(allow: object = False) -> tuple[str, str]:
    m = _macros("ets", allow)
    check = m.guard_no_lost_keys("video_id", excused=str(m.guard_excused_transcripts()), snapshot=True)
    return str(m.guard_keys_snapshot("video_id")), str(check)


def _table_check() -> str:
    m = _macros("mb")
    return str(m.guard_no_lost_keys("event_meeting_id", excused=str(m.guard_excused_meetings()), excuse_col="video_id"))


@pytest.fixture()
def cur(seeded_db: str):
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as c:
            c.execute(SETUP)
            conn.commit()
            yield c
    finally:
        conn.rollback()
        conn.close()


def _rows(c, table: str) -> list[str]:
    c.connection.rollback()
    c.execute(f"SELECT string_agg(video_id, ',' ORDER BY video_id) FROM g4523.{table}")
    return c.fetchone()[0]


@pytest.mark.db
def test_a_lost_transcript_rolls_the_run_back(cur) -> None:
    snap, check = _incremental()
    cur.execute(snap)
    cur.execute("DELETE FROM g4523.ets WHERE video_id = 'lost1'")  # its bronze row is gone: the drop's loss
    with pytest.raises(psycopg2.errors.RaiseException) as err:
        cur.execute(check)
    assert "lost1" in str(err.value) and "allow_lost_rows: [ets]" in str(err.value)
    assert _rows(cur, "ets") == "a,b,c,lost1,z"


@pytest.mark.db
def test_recorded_removals_and_new_rows_pass(cur) -> None:
    snap, check = _incremental()
    cur.execute(snap)
    # 'b' still has its bronze row (excluded or out of scope); 'z' is a gated channel; 'd' is new.
    cur.execute("DELETE FROM g4523.ets WHERE video_id IN ('b', 'z'); INSERT INTO g4523.ets VALUES ('d')")
    cur.execute(check)


@pytest.mark.db
def test_a_missing_snapshot_raises_instead_of_passing(cur) -> None:
    _, check = _incremental()
    with pytest.raises(psycopg2.errors.RaiseException) as err:
        cur.execute(check)
    assert "no key snapshot" in str(err.value)


@pytest.mark.db
def test_a_first_build_passes(cur) -> None:
    m = _macros("ets_new")
    cur.execute(str(m.guard_keys_snapshot("video_id")))
    cur.execute("CREATE TABLE g4523.ets_new (video_id text); INSERT INTO g4523.ets_new VALUES ('a')")
    cur.execute(str(m.guard_no_lost_keys("video_id", snapshot=True)))


@pytest.mark.db
def test_the_meeting_list_keeps_a_meeting_whose_transcript_is_still_there(cur) -> None:
    # v3 left the documents table (excused); meeting 2 vanished although v2 is still a document (not excused).
    cur.execute("ALTER TABLE g4523.mb RENAME TO mb__dbt_backup")
    cur.execute("CREATE TABLE g4523.mb AS SELECT * FROM g4523.mb__dbt_backup WHERE event_meeting_id = 1")
    with pytest.raises(psycopg2.errors.RaiseException) as err:
        cur.execute(_table_check())
    assert "would lose 1 event_meeting_id" in str(err.value) and "(for example 2)" in str(err.value)


@pytest.mark.db
def test_the_meeting_list_lets_a_meeting_go_with_its_transcript(cur) -> None:
    cur.execute("ALTER TABLE g4523.mb RENAME TO mb__dbt_backup")
    cur.execute("CREATE TABLE g4523.mb AS SELECT * FROM g4523.mb__dbt_backup WHERE event_meeting_id <> 3")
    cur.execute(_table_check())


@pytest.mark.db
@pytest.mark.parametrize("video_id", ["openpublica:op_promoted", "openpublica:op_padded", "ia:held"])
def test_another_source_leaving_for_its_youtube_recording_is_excused(cur, video_id: str) -> None:
    cur.execute("INSERT INTO g4523.ets VALUES (%s)", (video_id,))
    cur.connection.commit()
    snap, check = _incremental()
    cur.execute(snap)
    cur.execute("DELETE FROM g4523.ets WHERE video_id = %s", (video_id,))
    cur.execute(check)


@pytest.mark.db
@pytest.mark.parametrize(
    "video_id",
    [
        "openpublica:op_unpromoted",
        "openpublica:op_blank",
        "openpublica:op_null",
        "openpublica:op_tombstone",
        "openpublica:op_excluded",
        "openpublica:op_short",
        "openpublica:op_null_text",
        "openpublica:op_gated",
        "ia:gone",
    ],
)
def test_unpromoted_openpublica_loss_rolls_the_run_back(cur, video_id: str) -> None:
    cur.execute(
        "INSERT INTO g4523.bronze_t VALUES"
        " ('', 'youtube_transcript_api', repeat('x', 120)),"
        " (NULL, 'youtube_transcript_api', repeat('x', 120)),"
        " ('yt_tomb', 'tombstone:no_captions', repeat('x', 120)),"
        " ('yt_excl', 'excluded:non_meeting', repeat('x', 120)),"
        " ('yt_short', 'youtube_transcript_api', 'too short'),"
        " ('yt_null_text', 'youtube_transcript_api', NULL),"
        " ('z', 'youtube_transcript_api', repeat('x', 120))"
    )
    cur.execute("INSERT INTO g4523.ets VALUES (%s)", (video_id,))
    cur.connection.commit()
    snap, check = _incremental()
    cur.execute(snap)
    cur.execute("DELETE FROM g4523.ets WHERE video_id = %s", (video_id,))
    with pytest.raises(psycopg2.errors.RaiseException) as err:
        cur.execute(check)
    assert video_id in str(err.value)
    assert video_id in _rows(cur, "ets")


@pytest.mark.parametrize(("allow", "off"), [(True, True), (["ets"], True), (["meeting_browse"], False)])
def test_allow_lost_rows_is_per_model(allow: object, off: bool) -> None:
    _, check = _incremental(allow)
    assert (check.strip() == "select 1") is off
