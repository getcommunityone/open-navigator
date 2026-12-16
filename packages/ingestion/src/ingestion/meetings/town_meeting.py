"""Tell a town meeting recording from its title (#3100).

Town meetings (the annual, special and representative town meetings of mostly New England towns) are the owner's
top-priority kind of body (2026-12-10). Today the warehouse holds no body named as one, and their recordings, where we
have them, are typed by the old title rules as "Town Hall", "Special Meeting" or "Other". This module recognises them by
code rules, so discovery can tag what it loads and the existing bronze rows can be counted:

    from ingestion.meetings.town_meeting import town_meeting_form
    town_meeting_form("2025 Annual Town Meeting - Session 2")   # "open"
    town_meeting_form("Representative Town Meeting 3/4/25")     # "representative"
    town_meeting_form("Town Hall Meeting with Senator Smith")   # None

``town_meeting_form`` returns ``open`` (an annual, special or plain town meeting, where every voter may attend and vote),
``representative`` (a representative town meeting, "RTM", of elected town meeting members) or ``None``. It errs toward
None: a "town hall", a "town meeting room", a "town council" or a board meeting held at town hall is not a town meeting.
The title alone can't prove the form: an "Annual Town Meeting" in a town that has a representative town meeting reads
as ``open`` here, and the seed of town meeting towns (still to do, from a cited public source) decides.

List the bronze YouTube videos the rules tag (read-only, the local warehouse)::

    python -m ingestion.meetings.town_meeting --list [--state MA] [--limit 50]
"""

from __future__ import annotations

import argparse
import os
import re
from collections import Counter
from collections.abc import Sequence

from loguru import logger

OPEN = "open"
REPRESENTATIVE = "representative"

_TM = r"town\s+meeting"
# Representative: "Representative Town Meeting", "Rep. Town Meeting", an upper-case "RTM", "Town Meeting Members".
_REP_RE = re.compile(
    r"\b(?:representative|rep\.?)\s+" + _TM + r"\b|\b" + _TM + r"\s+members?\b",
    re.IGNORECASE,
)
_RTM_RE = re.compile(
    r"\bRTM\b"
)  # case-sensitive: "rtm" inside a slug or word is not one
# A qualified town meeting: "Annual Town Meeting", "Special Town Meeting", "Adjourned ...", "Fall ...", "Spring ...".
_STRONG_RE = re.compile(
    r"\b(?:annual|special|adjourned|fall|spring|regular|open)\s+" + _TM + r"\b",
    re.IGNORECASE,
)
_TM_RE = re.compile(r"\b" + _TM + r"\b", re.IGNORECASE)
# Next to the words "town meeting", these make it something else, however the title is qualified.
_ADJACENT_NOT_RE = re.compile(
    r"\b"
    + _TM
    + r"\s+(?:room|hall|house|center|centre|chambers?|tv|television|channel|association|day\s+budget)\b"
    r"|\b"
    + _TM
    + r"\s+(?:warrant\s+)?(?:review|preview|forum|hearing|briefing|information(?:al)?|info|"
    r"orientation|training|workshop|prep(?:aration)?)\b"
    r"|\b" + _TM + r"\s+members?\s+association\b"
    r"|\b(?:pre|post)[-\s]?" + _TM + r"\b"
    r"|\bvirtual\s+" + _TM + r"\b"
    # a politician's "town meeting": "Senator Markey Town Meeting", "Rep. Smith's town meeting"
    r"|\b(?:senator|sen\.|congressman|congresswoman|rep\.|representative|governor|gov\.|mayor)\s+"
    r"(?!town\b)[A-Z][\w'’.-]*(?:\s+[A-Z][\w'’.-]*)?(?:'s|’s)?\s+(?:virtual\s+)?"
    + _TM
    + r"\b",
    re.IGNORECASE,
)
# For a bare "town meeting" only (no qualifier): words that say the video is a different body or event.
_WEAK_NOT_RE = re.compile(
    r"\btown\s+hall\b(?!\s+streams?)|\bcommittee\b|\bforum\b|\bbriefing\b|\bhearing\b|\bcouncil\b"
    r"|\bsenator\b|\bcongress(?:man|woman)\b|\bgovernor\b|\bmayor\b",
    re.IGNORECASE,
)


def town_meeting_form(title: str | None) -> str | None:
    """``open``, ``representative`` or ``None`` for a recording's title.

    A qualified title ("Annual Town Meeting", "Representative Town Meeting", "RTM") is a town meeting unless the words
    right next to "town meeting" make it a room, a channel, a briefing or a politician's event. A bare "town meeting"
    also needs the rest of the title to name no other body or event (a town hall, a committee, a forum, a council)."""
    text = re.sub(r"\s+", " ", str(title or "")).strip()
    if not text or _ADJACENT_NOT_RE.search(text):
        return None
    if _REP_RE.search(text) or _RTM_RE.search(text):
        return REPRESENTATIVE
    if _STRONG_RE.search(text):
        return OPEN
    if _TM_RE.search(text) and not _WEAK_NOT_RE.search(text):
        return OPEN
    return None


def is_town_meeting(title: str | None) -> bool:
    return town_meeting_form(title) is not None


LIST_SQL = """
    SELECT video_id, state_code, title
    FROM bronze.bronze_event_youtube
    WHERE title ~* 'town\\s+meeting|\\mRTM\\M'
      AND (%(state)s = '' OR state_code = %(state)s)
    ORDER BY state_code NULLS LAST, title
"""


def _local_url() -> str:
    for var in ("OPEN_NAVIGATOR_DATABASE_URL", "NEON_DATABASE_URL_DEV"):
        url = (os.getenv(var) or "").strip()
        if url:
            return url
    raise SystemExit(
        "Set OPEN_NAVIGATOR_DATABASE_URL (the local warehouse). NEON_DATABASE_URL is never read."
    )


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    p.add_argument(
        "--list",
        action="store_true",
        help="list the bronze YouTube videos the rules tag (read-only)",
    )
    p.add_argument("--state", default="", help="only this state (2-letter code)")
    p.add_argument("--limit", type=int, default=50, help="most titles to print")
    p.add_argument(
        "title", nargs="*", help="titles to classify instead of reading the warehouse"
    )
    args = p.parse_args(argv)
    if args.title:
        for t in args.title:
            print(f"{town_meeting_form(t) or '-':<15} {t}")
        return 0
    if not args.list:
        p.error("give titles, or --list")
    import psycopg2

    with psycopg2.connect(_local_url()) as conn, conn.cursor() as cur:
        cur.execute(LIST_SQL, {"state": args.state.upper()})
        rows = cur.fetchall()
    tagged = [(vid, st, t, town_meeting_form(t)) for vid, st, t in rows]
    kept = [r for r in tagged if r[3]]
    logger.info(
        "{:,} titles mention a town meeting; the rules tag {:,}", len(rows), len(kept)
    )
    for (st, form), n in sorted(Counter((r[1] or "--", r[3]) for r in kept).items()):
        logger.info("  {} {:<15} {:,}", st, form, n)
    for vid, st, t, form in kept[: args.limit]:
        print(f"{st or '--'} {form:<15} {vid} {t}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
