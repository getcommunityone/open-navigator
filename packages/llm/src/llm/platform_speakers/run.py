"""Name the lettered voices in a portal's transcripts and save the names in bronze (#5903). Free: no model is called.

    python -m llm.platform_speakers.run --portal stockbridgega.portal.civicclerk.com            # count only
    python -m llm.platform_speakers.run --portal stockbridgega.portal.civicclerk.com --apply

Reads each transcript that has voice labels (``bronze.bronze_platform_meeting_caption``) and the text of that meeting's
own agenda (``bronze.bronze_meeting_document_text``; ``scrapers.platforms.doctext`` reads it). All of a government's
meetings are read together, so run it again when more arrive. A name a later run no longer stands behind is kept with
``is_current = false``; nothing is removed.

Bronze keeps full names and is never served. dbt's ``platform_meeting_speaker`` shows officials in full and everyone else
as "First L.". The log holds counts only.
"""

from __future__ import annotations

import argparse
import os
from collections import Counter, defaultdict
from collections.abc import Sequence
from typing import Any

from dotenv import load_dotenv
from loguru import logger

from llm.openpublica.rewrite import _connect
from llm.openpublica.speaker_names.rules import Meeting
from llm.openpublica.speaker_names.run import load_lists
from llm.platform_speakers.agenda_officials import Official, agenda_officials
from llm.platform_speakers.naming import (
    NAMING_VERSION,
    VoiceName,
    letters,
    name_place,
    turns_of,
)

OFFICIAL_TABLE = "bronze.bronze_platform_meeting_official"
NAME_TABLE = "bronze.bronze_platform_speaker_name"

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {OFFICIAL_TABLE} (
    platform     text NOT NULL,
    meeting_uid  text NOT NULL,
    full_name    text NOT NULL,
    title        text NOT NULL,
    is_elected   boolean NOT NULL,
    source_url   text NOT NULL,
    read_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (platform, meeting_uid, full_name),
    FOREIGN KEY (platform, meeting_uid) REFERENCES bronze.bronze_platform_meeting (platform, meeting_uid)
);
CREATE TABLE IF NOT EXISTS {NAME_TABLE} (
    platform           text NOT NULL,
    meeting_uid        text NOT NULL,
    speaker_label      text NOT NULL,
    first_name         text,
    last_name          text,
    speaker_role       text NOT NULL,
    name_basis         text NOT NULL,
    first_heard_second integer NOT NULL,
    word_count         integer NOT NULL,
    official_name      text,
    official_title     text,
    rule_version       text NOT NULL,
    is_current         boolean NOT NULL DEFAULT true,
    named_at           timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (platform, meeting_uid, speaker_label),
    FOREIGN KEY (platform, meeting_uid) REFERENCES bronze.bronze_platform_meeting (platform, meeting_uid),
    CHECK (first_name IS NOT NULL OR last_name IS NOT NULL)
);
"""

MEETING_SQL = """
SELECT m.platform, m.meeting_uid, m.jurisdiction_id, j.name, j.jurisdiction_type, m.state_code, coalesce(m.title, ''),
       coalesce(m.body_name, ''), c.segments, m.agenda_url,
       (SELECT t.content FROM bronze.bronze_meeting_document_text t
        WHERE t.jurisdiction_id = m.jurisdiction_id AND t.url = btrim(m.agenda_url) LIMIT 1)
FROM bronze.bronze_platform_meeting m
JOIN bronze.bronze_platform_meeting_caption c USING (platform, meeting_uid)
JOIN gold.jurisdictions j ON j.jurisdiction_id = m.jurisdiction_id
WHERE m.portal = %s AND jsonb_path_exists(c.segments, '$[*].speaker')
ORDER BY m.meeting_date, m.meeting_uid
"""

OFFICIAL_SQL = f"""
INSERT INTO {OFFICIAL_TABLE} (platform, meeting_uid, full_name, title, is_elected, source_url) VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (platform, meeting_uid, full_name) DO UPDATE SET
    title = EXCLUDED.title, is_elected = EXCLUDED.is_elected, source_url = EXCLUDED.source_url, read_at = now()
"""

STALE_SQL = f"UPDATE {NAME_TABLE} SET is_current = false WHERE platform = %s AND meeting_uid = %s AND is_current"

NAME_SQL = f"""
INSERT INTO {NAME_TABLE} (platform, meeting_uid, speaker_label, first_name, last_name, speaker_role, name_basis,
                          first_heard_second, word_count, official_name, official_title, rule_version)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (platform, meeting_uid, speaker_label) DO UPDATE SET
    first_name = EXCLUDED.first_name, last_name = EXCLUDED.last_name, speaker_role = EXCLUDED.speaker_role,
    name_basis = EXCLUDED.name_basis, first_heard_second = EXCLUDED.first_heard_second, word_count = EXCLUDED.word_count,
    official_name = EXCLUDED.official_name, official_title = EXCLUDED.official_title, rule_version = EXCLUDED.rule_version,
    is_current = true, named_at = now()
"""


def first_heard(cues: Sequence[dict[str, Any]]) -> dict[str, int]:
    """The second each voice is first heard."""
    out: dict[str, int] = {}
    for c in cues:
        if c.get("speaker") not in (None, ""):
            out.setdefault(str(c["speaker"]), int(float(c.get("start") or 0)))
    return out


def save(cur: Any, key: tuple[str, str], agenda_url: str | None, officials: Sequence[Official],
         names: Sequence[VoiceName], heard: dict[str, int]) -> None:
    for o in officials:
        cur.execute(OFFICIAL_SQL, [*key, o.full_name, o.title, o.is_elected, agenda_url])
    cur.execute(STALE_SQL, key)
    for n in names:
        o = n.official
        cur.execute(NAME_SQL, [*key, n.speaker_label, n.first, n.last, n.role, n.basis, heard.get(n.speaker_label, 0),
                               n.word_count, o.full_name if o else None, o.title if o else None, NAMING_VERSION])


def run(conn: Any, portal: str, *, apply: bool) -> dict[str, int]:
    """Name every labelled transcript of the portal. Returns the counts, never a name."""
    with conn.cursor() as cur:
        cur.execute(MEETING_SQL, [portal])
        rows = cur.fetchall()
        lists = load_lists(cur) if rows else None
    count: Counter[str] = Counter(meetings=len(rows))
    places: dict[str, list[Meeting]] = defaultdict(list)
    labels: dict[str, dict[str, int]] = {}
    officials: dict[str, list[Official]] = {}
    source: dict[str, tuple[tuple[str, str], str | None, dict[str, int]]] = {}
    for platform, uid, place_id, place, kind, state, title, body, cues, agenda_url, agenda in rows:
        mid = f"{platform}|{uid}"
        labels[mid], officials[mid] = letters(cues), agenda_officials(agenda or "")
        source[mid] = ((platform, uid), agenda_url, first_heard(cues))
        places[place_id].append(Meeting(mid, place_id, place, kind or "", state or "", title, body, turns_of(cues)))
        count["voices"] += len(labels[mid])
        count["meetings_with_an_agenda_list"] += bool(officials[mid])
    for meetings in places.values():
        assert lists is not None
        named, refused = name_place(meetings, labels, officials, lists)
        for reason, n in refused.items():
            count[f"refused: {reason}"] += n
        for mid, names in named.items():
            count["officials_named"] += sum(n.official is not None for n in names)
            count["others_named"] += sum(n.official is None and n.display is not None for n in names)
            count["surname_only_not_shown"] += sum(n.display is None for n in names)
            if apply:
                key, agenda_url, heard = source[mid]
                with conn.cursor() as cur:
                    save(cur, key, agenda_url, officials[mid], names, heard)
                conn.commit()
    return dict(count)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m llm.platform_speakers.run", description="Name the voices in a portal's transcripts.")
    ap.add_argument("--portal", required=True, help="the portal's host, as in bronze_platform_meeting.portal")
    ap.add_argument("--apply", action="store_true", help="save to bronze (default: count only)")
    ap.add_argument("--dsn", help="local Postgres URL (default OPEN_NAVIGATOR_DATABASE_URL)")
    args = ap.parse_args(argv)
    load_dotenv()
    conn = _connect(args.dsn or os.environ["OPEN_NAVIGATOR_DATABASE_URL"])
    try:
        if args.apply:
            with conn.cursor() as cur:
                cur.execute(CREATE_SQL)
            conn.commit()
        counts = run(conn, args.portal, apply=args.apply)
        logger.success("{}{}", counts, "" if args.apply else " (nothing saved)")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
