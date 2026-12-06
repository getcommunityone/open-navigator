"""Student events kept out of served topic passages and counts (#2021).

A recording whose title marks a student event (a banquet, graduation, awards night, honors night ...) never serves a
passage or counts as a meeting: AGENTS.md, "Minors and students". The rule is ``core_lib.privacy.student_passages``;
the dbt mart ``student_event_video`` (one row per such video) applies the same pattern, and a test compares the two.
The API applies the pattern to ``event_title`` inline rather than joining the mart, so a serving copy that has not
published ``student_event_video`` filters the same way and no query can fail on a missing relation.
"""

from __future__ import annotations

from core_lib.privacy.student_passages import student_event_sql_predicate


def not_student_event(alias: str) -> str:
    """SQL: true when ``<alias>.event_title`` is not a student event. ``alias`` is a topic_transcript_link alias."""
    return student_event_sql_predicate(f"{alias}.event_title")
