"""Places we hold a meeting video for, from the tables the loaders write (#4228).

The Find channels (Discover) row and its list of places with no channel both use this, so a place counts as found as
soon as its video is loaded, without a dbt build. The sources are the Videos row's own (``_held_videos_by_state``) that
name a place: YouTube, Open Publica and hand-saved recordings. Meetings read from a platform count only with a video
link: many of those rows hold an agenda and no recording.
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


def held_places_sql(conn: Any) -> str:
    """A SELECT of the distinct ``jurisdiction_id`` values with a meeting video, over the tables that exist."""
    tables = sorted({t for names, _ in _LEGS for t in names})
    with conn.cursor() as cur:
        cur.execute("SELECT t FROM unnest(%s::text[]) t WHERE to_regclass(t) IS NOT NULL", (tables,))
        present = {str(r[0]) for r in cur.fetchall()}
    legs = [sql for names, sql in _LEGS if set(names) <= present]
    if not legs:
        return "SELECT NULL::text AS jurisdiction_id WHERE false"
    union = " UNION ALL ".join(legs)
    return f"SELECT DISTINCT jurisdiction_id FROM ({union}) v WHERE jurisdiction_id IS NOT NULL"
