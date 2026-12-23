"""Places we hold a meeting video for, from the tables the loaders write (#4228).

The Find channels (Discover) row and its list of places with no channel both use this, so a place counts as found as
soon as its video is loaded, without a dbt build. The sources are the Videos row's own (``_held_videos_by_state``) that
name a place: YouTube, Open Publica and hand-saved recordings. Meetings read from a platform count only with a video
link: many of those rows hold an agenda and no recording.

A place with meetings on 2 or more different dates in the last 45 days, from any source we hold (recorded meetings,
documents, Open Publica, or the Internet Archive's Community Media), counts as found too: for launch, a place whose
recent meetings we already have doesn't need a YouTube channel (owner, 2026-12-21, #5051).
"""

from __future__ import annotations

from typing import Any

# (tables the leg reads, SELECT of one jurisdiction_id column). A leg whose tables are absent is left out.
_LEGS: tuple[tuple[tuple[str, ...], str], ...] = (
    (
        ("bronze.bronze_event_youtube",),
        "SELECT jurisdiction_id FROM bronze.bronze_event_youtube",
    ),
    (
        ("gold.openpublica_jurisdiction_crosswalk", "bronze.bronze_openpublica_meeting"),
        (
            "SELECT x.jurisdiction_id FROM gold.openpublica_jurisdiction_crosswalk x"
            " WHERE EXISTS (SELECT 1 FROM bronze.bronze_openpublica_meeting m WHERE m.government_id = x.government_id)"
        ),
    ),
    (
        ("bronze.bronze_manual_recording",),
        "SELECT jurisdiction_id FROM bronze.bronze_manual_recording",
    ),
    (
        ("bronze.bronze_platform_meeting",),
        "SELECT jurisdiction_id FROM bronze.bronze_platform_meeting WHERE NULLIF(video_url, '') IS NOT NULL",
    ),
)


# Was 30. Councils meet less often around the holidays, so a working source showed one date (owner, 2026-12-23, #5170).
RECENT_MEETING_DAYS = 45
# A title that names a meeting; a parade, a podcast or a mural unveiling isn't one.
_MEETING_TITLE = r"title ~* '\y(council|commission|board|committee|meeting|hearing|session|planning|zoning)'"
# One government with two rows: meetings filed under the first count for the second too (#5110).
UNIFIED_GOVERNMENT_ROWS: dict[str, str] = {
    "clarke_13059": "athens_clarke_county_unified_government_balance__1303440",
}
RECENT_MEETING_MIN_DATES = 2

# (tables the leg reads, SELECT jurisdiction_id, meeting_date) for the recent-meetings rule (#5051).
_RECENT_LEGS: tuple[tuple[tuple[str, ...], str], ...] = (
    (
        ("intermediate.int_recorded_meeting",),
        "SELECT jurisdiction_id, meeting_date FROM intermediate.int_recorded_meeting",
    ),
    (
        ("intermediate.int_internet_archive_meeting",),
        # Only items a government made, or matched to a place's own meeting video (#4740): a station's or a school's
        # upload is not the place's meeting.
        (
            "SELECT jurisdiction_id, meeting_date FROM intermediate.int_internet_archive_meeting"
            " WHERE is_government_meeting OR in_meeting_video_jurisdiction"
        ),
    ),
    (
        ("bronze.bronze_event_youtube",),
        # A loaded video whose title names a meeting, by publish date, so a city counts without a dbt build (#5079).
        (
            "SELECT jurisdiction_id, published_at::date AS meeting_date FROM bronze.bronze_event_youtube"
            f" WHERE {_MEETING_TITLE}"
        ),
    ),
    (
        ("bronze.bronze_platform_meeting",),
        # A meeting platform's own video (Vimeo, Swagit, ...); an agenda with no video isn't a recording (#5110).
        (
            "SELECT jurisdiction_id, meeting_date FROM bronze.bronze_platform_meeting"
            f" WHERE NULLIF(video_url, '') IS NOT NULL AND {_MEETING_TITLE}"
        ),
    ),
)


_ANY_VIDEO_COUNTS = {"bronze.bronze_event_youtube", "bronze.bronze_platform_meeting"}


def recent_only_cohort(cohort: str | None) -> bool:
    """True when only recent meetings make a place found: a channel on file can be the wrong one (#5079)."""
    return (cohort or "").strip().lower() == "large_cities"


def recent_meetings_sql(present: set[str]) -> str | None:
    """A SELECT of ``jurisdiction_id`` with meetings on 2+ dates in the last 45 days, over ``present`` tables.

    The dates are counted within one source: a meeting held Tuesday in one source and published Wednesday in another
    is one meeting, not two (#5079).
    """
    legs = [sql for names, sql in _RECENT_LEGS if set(names) <= present]
    if not legs:
        return None
    found = " UNION ".join(
        f"SELECT jurisdiction_id FROM ({leg}) r"
        f" WHERE jurisdiction_id IS NOT NULL AND meeting_date >= CURRENT_DATE - {RECENT_MEETING_DAYS}"
        f" AND meeting_date <= CURRENT_DATE"
        f" GROUP BY jurisdiction_id HAVING COUNT(DISTINCT meeting_date) >= {RECENT_MEETING_MIN_DATES}"
        for leg in legs
    )
    rows = " ".join(f"WHEN '{a}' THEN ARRAY['{a}', '{b}']" for a, b in UNIFIED_GOVERNMENT_ROWS.items())
    return (
        f"SELECT DISTINCT unnest(CASE jurisdiction_id::text {rows} ELSE ARRAY[jurisdiction_id::text] END)"
        f" AS jurisdiction_id FROM ({found}) f"
    )


def held_places_sql(conn: Any, *, recent_only: bool = False) -> str:
    """Distinct ``jurisdiction_id`` values with a meeting video or recent meetings, over the tables that exist.

    ``recent_only`` (#5079) leaves out places that hold a video but no recent meetings.
    """
    tables = sorted({t for names, _ in (*_LEGS, *_RECENT_LEGS) for t in names})
    with conn.cursor() as cur:
        cur.execute("SELECT t FROM unnest(%s::text[]) t WHERE to_regclass(t) IS NOT NULL", (tables,))
        present = {str(r[0]) for r in cur.fetchall()}
    legs = [] if recent_only else [sql for names, sql in _LEGS if set(names) <= present]
    # Without recent_only any loaded or linked video already counts, so these recent-meetings legs add nothing.
    recent = recent_meetings_sql(present if recent_only else present - _ANY_VIDEO_COUNTS)
    if recent:
        legs.append(recent)
    if not legs:
        return "SELECT NULL::text AS jurisdiction_id WHERE false"
    union = " UNION ALL ".join(legs)
    return f"SELECT DISTINCT jurisdiction_id FROM ({union}) v WHERE jurisdiction_id IS NOT NULL"


def recent_meeting_jurisdiction_ids(conn: Any) -> set[str]:
    """Places with meetings on 2+ dates in the last 45 days (#5051); empty when no source table exists."""
    tables = sorted({t for names, _ in _RECENT_LEGS for t in names})
    with conn.cursor() as cur:
        cur.execute("SELECT t FROM unnest(%s::text[]) t WHERE to_regclass(t) IS NOT NULL", (tables,))
        present = {str(r[0]) for r in cur.fetchall()}
        sql = recent_meetings_sql(present)
        if not sql:
            return set()
        cur.execute(sql)
        return {str(r[0]) for r in cur.fetchall() if r and r[0]}
