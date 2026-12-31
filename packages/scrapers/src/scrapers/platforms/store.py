"""Land platform meetings in bronze, idempotently (#536).

Tables (created if missing):

- ``bronze.bronze_platform_meeting`` — one row per meeting, PK ``(platform, meeting_uid)``.
- ``bronze.bronze_platform_meeting_caption`` — caption text a platform serves for a
  meeting's video, PK ``(platform, meeting_uid)``.
- ``bronze.bronze_platform_portal`` — one row per portal read or probed, PK
  ``(platform, portal)``, with its status (``ok``, ``robots_disallowed``,
  ``not_configured``, ...) so blocked portals are on record, not silently missing.

Every write is an ``INSERT ... ON CONFLICT DO UPDATE``: re-running a portal updates
its rows in place and never duplicates them. A meeting row is never deleted because a
later run didn't list it (Legistar drops cancelled meetings from listings). A held
``body_name`` or ``title`` is never replaced by an empty one (#5716).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Optional, Sequence

from loguru import logger

from scrapers.platforms.model import PlatformMeeting, PortalResult

MEETING_TABLE = "bronze.bronze_platform_meeting"
CAPTION_TABLE = "bronze.bronze_platform_meeting_caption"
PORTAL_TABLE = "bronze.bronze_platform_portal"

DDL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;

CREATE TABLE IF NOT EXISTS {MEETING_TABLE} (
    platform              text        NOT NULL,
    meeting_uid           text        NOT NULL,
    portal                text        NOT NULL,
    jurisdiction_id       text,
    state_code            varchar(2),
    body_name             text,
    title                 text,
    meeting_date          date,
    meeting_time          text,
    location              text,
    agenda_url            text,
    minutes_url           text,
    video_url             text,
    video_url_source      text,
    video_clip_id         text,
    detail_url            text,
    agenda_text           text,
    minutes_text          text,
    votes_json            jsonb,
    has_captions          boolean     NOT NULL DEFAULT false,
    transcription_status  text        NOT NULL,
    source_modified_at    timestamptz,
    raw                   jsonb,
    first_seen_at         timestamptz NOT NULL DEFAULT now(),
    fetched_at            timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT bronze_platform_meeting_pkey PRIMARY KEY (platform, meeting_uid),
    CONSTRAINT bronze_platform_meeting_status_chk CHECK (
        transcription_status IN ('captions', 'queued_whisper', 'video_url_unknown', 'no_video')
    )
);

-- Existing warehouses created before #633 lack votes_json.
ALTER TABLE {MEETING_TABLE} ADD COLUMN IF NOT EXISTS votes_json jsonb;

CREATE TABLE IF NOT EXISTS {CAPTION_TABLE} (
    platform        text        NOT NULL,
    meeting_uid     text        NOT NULL,
    caption_source  text        NOT NULL,
    caption_url     text,
    caption_format  text        NOT NULL,
    language        text,
    raw_text        text        NOT NULL,
    segments        jsonb,
    cue_count       integer,
    fetched_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT bronze_platform_meeting_caption_pkey PRIMARY KEY (platform, meeting_uid),
    CONSTRAINT bronze_platform_meeting_caption_meeting_fk FOREIGN KEY (platform, meeting_uid)
        REFERENCES {MEETING_TABLE} (platform, meeting_uid) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS {PORTAL_TABLE} (
    platform             text        NOT NULL,
    portal               text        NOT NULL,
    portal_url           text        NOT NULL,
    jurisdiction_id      text,
    state_code           varchar(2),
    found_via            text        NOT NULL,
    data_center          boolean     NOT NULL DEFAULT false,
    status               text        NOT NULL,
    detail               text,
    meetings_listed      integer     NOT NULL DEFAULT 0,
    newest_meeting_date  date,
    checked_at           timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT bronze_platform_portal_pkey PRIMARY KEY (platform, portal)
);
"""

#: Made one by one, and only when missing: an index on a table that is whole never brings the ``ALTER`` above with it.
INDEXES = {
    "bronze_platform_meeting_jurisdiction_idx": "(jurisdiction_id, meeting_date)",
    "bronze_platform_meeting_status_idx": "(transcription_status)",
    # #5725: each portal read counts what is held for the portal. Without this it read the whole table (2.3 s on
    # 2026-12-31) while every other portal waited.
    "bronze_platform_meeting_portal_idx": "(platform, portal)",
}

MEETING_COLS = (
    "platform", "meeting_uid", "portal", "jurisdiction_id", "state_code", "body_name", "title", "meeting_date",
    "meeting_time", "location", "agenda_url", "minutes_url", "video_url", "video_url_source", "video_clip_id",
    "detail_url", "agenda_text", "minutes_text", "votes_json", "has_captions", "transcription_status",
    "source_modified_at", "raw", "fetched_at",
)
# Text a later read may fill or change, but never clear (#5716).
MEETING_FILL = ("body_name", "title")
# A nightly re-read (``--due``, #5725) never takes away what a held row has: a page drops old links, and a second
# request for agenda items or votes can fail halfway. Text keeps the held value when the new one is empty, other values
# when it is null.
NEVER_BLANK_TEXT = (
    "meeting_time", "location", "agenda_url", "minutes_url", "video_url", "video_url_source", "video_clip_id",
    "detail_url", "agenda_text", "minutes_text",
)
NEVER_BLANK_OTHER = ("meeting_date", "votes_json", "source_modified_at")
#: ``transcription_status``, least to most: a re-read never moves a meeting down, which could queue captioned video for
#: paid transcription again.
TRANSCRIPTION_RANK = ("no_video", "video_url_unknown", "queued_whisper", "captions")
CAPTION_COLS = (
    "platform", "meeting_uid", "caption_source", "caption_url", "caption_format", "language", "raw_text",
    "segments", "cue_count", "fetched_at",
)
PORTAL_COLS = (
    "platform", "portal", "portal_url", "jurisdiction_id", "state_code", "found_via", "data_center", "status",
    "detail", "meetings_listed", "newest_meeting_date", "checked_at",
)


def _strip_nul(value: Optional[str]) -> Optional[str]:
    """Text Postgres will take: no NULs, and no lone UTF-16 surrogate (#3302).

    A page or JSON escape can split an emoji into two surrogates, or leave half of one; UTF-8 can't encode either, and
    one such character used to stop the whole crawl. A split pair is joined back into its character, a lone half
    becomes U+FFFD.
    """
    if not isinstance(value, str):
        return value
    value = value.replace("\x00", "")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        value = value.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    return value


def _drop_nul(value: Any) -> Any:
    """``value`` with NULs removed from every string in it, keys included (#3305).

    ``json.dumps`` always escapes a NUL as ``\\u0000``, which jsonb refuses, and ``_strip_nul`` on the dumped text can't
    see it any more; so NULs go before dumping.
    """
    if isinstance(value, str):
        return value.replace("\x00", "")
    if isinstance(value, dict):
        return {_drop_nul(k): _drop_nul(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_drop_nul(v) for v in value]
    return value


def _json(value: Any) -> str:
    """JSON text with real characters (so ``_strip_nul`` can repair them): an escaped lone surrogate fails jsonb, and so
    does an escaped NUL, so NULs are dropped from the values first (#3305)."""
    return _strip_nul(json.dumps(_drop_nul(value), default=str, ensure_ascii=False))


def meeting_row(m: PlatformMeeting, fetched_at: datetime) -> tuple[Any, ...]:
    return tuple(_strip_nul(v) for v in (
        m.platform, m.meeting_uid, m.portal, m.jurisdiction_id, m.state_code, _strip_nul(m.body_name),
        _strip_nul(m.title), m.meeting_date, m.meeting_time, _strip_nul(m.location), m.agenda_url, m.minutes_url,
        m.video_url, m.video_url_source, m.video_clip_id, m.detail_url, _strip_nul(m.agenda_text),
        _strip_nul(m.minutes_text),
        _json(m.votes_json) if m.votes_json is not None else None,
        m.transcription_status == "captions", m.transcription_status,
        m.source_modified_at, _json(m.raw), fetched_at,
    ))


def caption_row(m: PlatformMeeting, fetched_at: datetime) -> Optional[tuple[Any, ...]]:
    c = m.caption
    if c is None or not c.raw_text.strip():
        return None
    return tuple(_strip_nul(v) for v in (
        m.platform, m.meeting_uid, c.caption_source, c.caption_url, c.caption_format, c.language,
        c.raw_text, _json([cue.as_json() for cue in c.cues]) if c.cues else None,
        len(c.cues), fetched_at,
    ))


def portal_row(
    p: PortalResult, checked_at: datetime, meetings_listed: Optional[int] = None, newest: Optional[Any] = None
) -> tuple[Any, ...]:
    """``meetings_listed`` / ``newest`` default to this read's meetings (the store passes the landed totals)."""
    return (
        p.platform, p.portal, p.portal_url, p.jurisdiction_id, p.state_code, p.found_via, p.data_center, p.status,
        p.detail, len(p.meetings) if meetings_listed is None else meetings_listed,
        p.newest_meeting_date if newest is None else newest, checked_at,
    )


def _never_blank_rules(table: str) -> dict[str, str]:
    """How the columns that aren't plain text are merged into a held row by a ``never_blank`` write (#5725)."""
    held = table.rsplit(".", 1)[-1]
    rank = "ARRAY[" + ", ".join(f"'{status}'" for status in TRANSCRIPTION_RANK) + "]"
    return {
        **{c: f"COALESCE(EXCLUDED.{c}, {held}.{c})" for c in NEVER_BLANK_OTHER},
        "has_captions": f"{held}.has_captions OR EXCLUDED.has_captions",
        "transcription_status": (
            f"CASE WHEN array_position({rank}, EXCLUDED.transcription_status) > "
            f"array_position({rank}, {held}.transcription_status) "
            f"THEN EXCLUDED.transcription_status ELSE {held}.transcription_status END"
        ),
        # A key the page no longer gives stays; a key it gives, false included, is the new one.
        "raw": f"COALESCE({held}.raw, '{{}}'::jsonb) || jsonb_strip_nulls(COALESCE(EXCLUDED.raw, '{{}}'::jsonb))",
    }


def _upsert_sql(
    table: str, cols: Sequence[str], key: Sequence[str], keep: Iterable[str] = (), fill: Iterable[str] = (),
    rules: Mapping[str, str] | None = None,
) -> str:
    """Upsert on ``key``. ``keep`` columns of a held row are never changed; ``fill`` (text) columns change only when
    the new value isn't empty; ``rules`` gives a column its own expression."""
    keep, fill, rules = set(keep), set(fill), rules or {}
    held = table.rsplit(".", 1)[-1]

    def value(c: str) -> str:
        if c in rules:
            return rules[c]
        return f"COALESCE(NULLIF(EXCLUDED.{c}, ''), {held}.{c})" if c in fill else f"EXCLUDED.{c}"

    updates = ", ".join(f"{c} = {value(c)}" for c in cols if c not in key and c not in keep)
    return f"INSERT INTO {table} ({', '.join(cols)}) VALUES %s ON CONFLICT ({', '.join(key)}) DO UPDATE SET {updates}"


# A transcript we paid for has speaker letters, so a platform's own captions never replace it (#5919).
CAPTION_UPSERT = (
    _upsert_sql(CAPTION_TABLE, CAPTION_COLS, ("platform", "meeting_uid"))
    + " WHERE bronze_platform_meeting_caption.caption_source <> 'vidnavigator'"
)
# A read that didn't fetch a meeting's words says 'queued_whisper'. When we hold them already, it isn't queued again.
KEEP_CAPTIONS_STATUS = f"""
UPDATE {MEETING_TABLE} m SET has_captions = true, transcription_status = 'captions'
FROM {CAPTION_TABLE} c
WHERE c.platform = m.platform AND c.meeting_uid = m.meeting_uid AND btrim(c.raw_text) <> ''
  AND m.platform = %s AND m.meeting_uid = ANY(%s) AND m.transcription_status <> 'captions'
"""


class PlatformStore:
    """psycopg2 writer for the three bronze tables (the local warehouse; never Neon)."""

    def __init__(self, dsn: Optional[str] = None) -> None:
        import psycopg2

        from scrapers.discovery.survey_meeting_sources import warehouse_dsn

        self._conn = psycopg2.connect(dsn or warehouse_dsn())
        self._conn.autocommit = True

    def ensure_tables(self) -> bool:
        """Create what is missing; True when something was.

        The ``ALTER`` and ``CREATE INDEX`` in :data:`DDL` wait for every reader of the table even when there is nothing to
        add, and the readers after them wait too: on 2026-12-31 one waited behind a dbt build and the local site with it.
        So the catalog is read first, and any DDL gives up after a few seconds (#5725).
        """
        import psycopg2.errors

        from scrapers.youtube.schema_guard import create_if_missing

        made = create_if_missing(
            self._conn,
            DDL,
            {MEETING_TABLE: (*MEETING_COLS, "first_seen_at"), CAPTION_TABLE: CAPTION_COLS, PORTAL_TABLE: PORTAL_COLS},
        )
        for name, on in INDEXES.items():
            ddl = f"CREATE INDEX IF NOT EXISTS {name} ON {MEETING_TABLE} {on}"  # waits for writers only, not for readers
            try:
                made |= create_if_missing(self._conn, ddl, indexes=(f"bronze.{name}",))
            except psycopg2.errors.LockNotAvailable:  # it only makes the run faster
                logger.warning("Index {} not made: another job is writing to the table; the next run tries again", name)
        return made

    def known_modified(self, platform: str, portal: str) -> dict[str, Optional[datetime]]:
        """``meeting_uid -> source_modified_at`` already landed for a portal (for incremental reads)."""
        with self._conn.cursor() as cur:
            cur.execute(
                f"SELECT meeting_uid, source_modified_at FROM {MEETING_TABLE} WHERE platform = %s AND portal = %s",
                (platform, portal),
            )
            return {uid: ts for uid, ts in cur.fetchall()}

    def held_captions(self, platform: str, portal: str) -> set[str]:
        """The ``meeting_uid`` of each of a portal's meetings whose words we hold."""
        with self._conn.cursor() as cur:
            cur.execute(
                f"SELECT c.meeting_uid FROM {CAPTION_TABLE} c JOIN {MEETING_TABLE} m USING (platform, meeting_uid) "
                f"WHERE m.platform = %s AND m.portal = %s AND btrim(c.raw_text) <> ''",
                (platform, portal),
            )
            return {uid for (uid,) in cur.fetchall()}

    def board_counts(self, platform: str, portals: Sequence[str]) -> tuple[int, int]:
        """``(files, files with a board)`` held for these portals; a file is one agenda or minutes link."""
        with self._conn.cursor() as cur:
            cur.execute(
                f"SELECT count(agenda_url) + count(minutes_url), "
                f"count(agenda_url) FILTER (WHERE body_name IS NOT NULL) "
                f"+ count(minutes_url) FILTER (WHERE body_name IS NOT NULL) "
                f"FROM {MEETING_TABLE} WHERE platform = %s AND portal = ANY(%s)",
                (platform, list(portals)),
            )
            files, named = cur.fetchone()
        return int(files or 0), int(named or 0)

    def held_counts(self, platform: str, meeting_uids: Sequence[str]) -> tuple[int, int, int]:
        """``(rows, agenda links, minutes links)`` held for these meetings, to count what a write added (#5725)."""
        with self._conn.cursor() as cur:
            cur.execute(
                f"SELECT count(*), count(NULLIF(agenda_url, '')), count(NULLIF(minutes_url, '')) "
                f"FROM {MEETING_TABLE} WHERE platform = %s AND meeting_uid = ANY(%s)",
                (platform, list(meeting_uids)),
            )
            rows, agendas, minutes = cur.fetchone()
        return int(rows), int(agendas), int(minutes)

    def write_portal(
        self, result: PortalResult, *, keep: Sequence[str] = (), fill: Sequence[str] = (), never_blank: bool = False
    ) -> int:
        """Upsert one portal read: its meetings, their captions and the portal status, in one transaction.

        ``keep`` and ``fill`` add to :func:`_upsert_sql`'s rules for meeting rows already held. With ``never_blank``
        no column of a held row is emptied or moved back (#5725).
        """
        import psycopg2.extras

        now = datetime.now(timezone.utc)
        meetings = result.meetings
        self._conn.autocommit = False
        try:
            with self._conn.cursor() as cur:
                if meetings:
                    psycopg2.extras.execute_values(
                        cur,
                        _upsert_sql(
                            MEETING_TABLE, MEETING_COLS, ("platform", "meeting_uid"), keep=keep,
                            fill=(*MEETING_FILL, *fill, *(NEVER_BLANK_TEXT if never_blank else ())),
                            rules=_never_blank_rules(MEETING_TABLE) if never_blank else None,
                        ),
                        [meeting_row(m, now) for m in meetings],
                        page_size=200,
                    )
                    caps = [r for r in (caption_row(m, now) for m in meetings) if r]
                    if caps:
                        psycopg2.extras.execute_values(cur, CAPTION_UPSERT, caps)
                    cur.execute(KEEP_CAPTIONS_STATUS, (result.platform, [m.meeting_uid for m in meetings]))
                cur.execute(
                    f"SELECT count(*), max(meeting_date) FILTER (WHERE meeting_date <= current_date) "
                    f"FROM {MEETING_TABLE} WHERE platform = %s AND portal = %s",
                    (result.platform, result.portal),
                )
                listed, newest = cur.fetchone()
                psycopg2.extras.execute_values(
                    cur,
                    _upsert_sql(PORTAL_TABLE, PORTAL_COLS, ("platform", "portal")),
                    [portal_row(result, now, meetings_listed=int(listed or 0), newest=newest)],
                )
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        finally:
            self._conn.autocommit = True
        return len(meetings)

    def close(self) -> None:
        self._conn.close()
