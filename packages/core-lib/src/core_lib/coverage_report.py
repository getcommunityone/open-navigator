"""The owner's daily email on how complete our record is (#4445).

``python -m core_lib.coverage_report [--send | --summary] [--date YYYY-MM-DD] [--no-build]``

1. Builds today's snapshot: ``dbt run --select coverage_metro coverage_daily`` (the SQL is in dbt; this module has none beyond reading
   the result). ``--no-build`` skips it.
2. Reads the day's rows from ``gold.coverage_daily`` and those of the last earlier day, so the change is a subtraction of
   two stored days rather than something remembered.
3. Prints the plain-text email, or with ``--send`` mails it to ``COVERAGE_REPORT_TO`` through the transport in
   ``core_lib.email`` (``EMAIL_TRANSPORT``, ``SMTP_*``). No address is in the code. ``--summary`` prints the short form
   the owner reads (#6014): a line for each measure of counties, cities, towns and school districts.

The email gives the national table first (city, town and county, with the change since the last snapshot), then what the
crawls added in the last 24 hours and any job that stalled or failed, then a compact table for each state. A figure we
cannot read says "not available", never 0.

How to install the daily timer and what each measure counts: ``web_docs/docs/development/coverage-daily-report.md``.
"""

from __future__ import annotations

import argparse
import html
import os
import smtplib
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

from loguru import logger

from core_lib import job_watch
from core_lib.email.settings import EmailConfigError, EmailSettings
from core_lib.email.transports import get_transport
from core_lib.paths import repo_root

COVERAGE_KINDS = ("county", "city", "town", "school_district")
SPECIAL = "special_district"
KINDS = COVERAGE_KINDS + (SPECIAL,)
KIND_LABELS = {
    "county": "Counties",
    "city": "Cities",
    "town": "Towns and townships",
    "school_district": "School districts",
    SPECIAL: "Special districts",
}
NATION = "US"
UNAVAILABLE = "not available"
STOPPED_ON_PURPOSE = (
    "0",
    "130",
    "143",
)  # finished, or stopped by hand (see job_watch.ended)
HISTORY_DAYS = 7
STATE_NOTE = (
    "Each state: county / city / town / school district. A change in brackets is the total over those four, "
    "since the last snapshot."
)
SLOWDOWN_BELOW = 0.5  # a crawl day under this share of its average is a slowdown

# (measure, what the reader sees). The order is the order of the email.
GOVERNMENT_MEASURES: tuple[tuple[str, str], ...] = (
    ("governments", "Governments"),
    ("with_website", "With a website"),
    ("with_meeting_page", "With a meeting page"),
    ("with_youtube_channel", "With a YouTube channel"),
    ("with_video", "With meeting video"),
    ("with_transcript", "With a meeting transcript"),
    ("any_meeting_on_record", "With any meeting on record"),
    ("meeting_last_30_days", "With a meeting in the last 30 days"),
    ("upcoming_meeting", "With an upcoming meeting"),
    ("with_officials", "With officials listed"),
    ("with_local_events", "With local events"),
)
# #6014: who sits in the seats, and how far the meetings have been read. In each kind's own section of the email; the
# state tables keep to GOVERNMENT_MEASURES so they stay readable on a phone.
SEAT_MEASURES: tuple[tuple[str, str], ...] = (
    ("with_mayor", "With a mayor listed"),
    ("with_council_members", "With council members listed"),
)
READING_MEASURES: tuple[tuple[str, str], ...] = (
    ("with_speaker_labels", "With speakers told apart"),
    ("with_topics", "With topics tagged"),
    ("with_decisions", "With decisions on record"),
    ("with_policy_frames", "With frame analysis"),
)
SECTION_MEASURES = GOVERNMENT_MEASURES + SEAT_MEASURES + READING_MEASURES
SEAT_LABELS = {
    "county": "With commissioners or supervisors listed",
    "town": "With select board or council listed",
    "school_district": "With school board members listed",
}
SECTION_NOTE = (
    "Speakers told apart: at least one meeting where the voices are separated (diarization). Frame analysis: at least "
    "one speaker's reason sorted into a frame such as money, fairness or safety. Most counties and all school districts "
    "have no mayor, so those two sections have no mayor line."
)
# special districts are in their own section: only what their sources can carry
SPECIAL_MEASURES = GOVERNMENT_MEASURES[:5]
DOCUMENT_MEASURES: tuple[tuple[str, str], ...] = (
    ("with_agenda", "With an agenda on record"),
    ("with_minutes", "With minutes on record"),
    ("with_agenda_last_90_days", "With an agenda in the last 90 days"),
)
BODY_MEASURES: tuple[tuple[str, str], ...] = (
    ("with_governing_body", "With a governing body"),
    ("with_current_members", "With current members"),
    ("with_members_by_district", "With members mapped to a district"),
    ("with_council_district_map", "With a district map"),
)
LEADER_MEASURES: tuple[tuple[str, str], ...] = (
    ("officials_local", "Local officials"),
    ("officials_linked_to_government", "Linked to a government"),
    ("officials_not_linked_to_government", "Not linked to a government"),
    ("officials_on_a_body", "On a governing body"),
    ("officials_with_district", "With a district"),
    ("officials_with_email", "With an email address"),
    ("officials_with_photo", "With a photo"),
)
CRAWL_MEASURES: tuple[tuple[str, str], ...] = (
    ("youtube_videos_added_24h", "YouTube meeting videos added"),
    ("platform_meetings_added_24h", "Meeting-portal meetings added"),
    ("openpublica_meetings_added_24h", "Open Publica meetings added"),
    ("meeting_pages_surveyed_24h", "Websites and portals checked"),
)

# Metro view (#4468): metropolitan statistical areas, national only (jurisdiction_kind 'metro' and 'outside_metro').
METRO = "metro"
OUTSIDE_METRO = "outside_metro"
METRO_MEASURES: tuple[tuple[str, str], ...] = (
    ("metros_principal_city_meeting_page", "Principal city with a meeting page"),
    ("metros_principal_city_video", "Principal city with meeting video"),
    ("metros_central_county_meeting_page", "A central county with a meeting page"),
)
METRO_NOTE = (
    "A metro area is one of the Census Bureau's metropolitan statistical areas (July 2023). Its principal city is "
    "the first in its title. People covered: those living in a metro area whose principal city has a meeting page. "
    "Outside metro areas: counties in no metropolitan area (micropolitan areas and rural counties)."
)
METRO_GAPS = 10  # how many of the largest metro areas without a principal-city meeting page the email lists

Key = tuple[str, str, str]  # state_code, jurisdiction_kind, measure
Snapshot = dict[Key, int | None]
History = Sequence[tuple[date, Snapshot]]  # the earlier stored days, newest first


# --- reading --------------------------------------------------------------------------------------------------------


def read_history(
    conn, day: date, days: int = HISTORY_DAYS
) -> list[tuple[date, Snapshot]]:
    """The last ``days`` stored snapshots before ``day``, newest first. A NULL value stays ``None``."""
    with conn.cursor() as cur:
        cur.execute(
            "select report_date, state_code, jurisdiction_kind, measure, value from gold.coverage_daily "
            "where report_date in (select distinct report_date from gold.coverage_daily "
            "where report_date < %s order by report_date desc limit %s)",
            (day, days),
        )
        by_day: dict[date, Snapshot] = {}
        for d, s, k, m, v in cur.fetchall():
            by_day.setdefault(d, {})[(s, k, m)] = v
    return sorted(by_day.items(), reverse=True)


def read_snapshot(conn, day: date) -> Snapshot:
    """One day's rows. A NULL value stays ``None``: it is "not available", never 0."""
    with conn.cursor() as cur:
        cur.execute(
            "select state_code, jurisdiction_kind, measure, value from gold.coverage_daily where report_date = %s",
            (day,),
        )
        return {(s, k, m): v for s, k, m, v in cur.fetchall()}


def metro_gaps(conn, limit: int = METRO_GAPS) -> list[tuple[str, int | None]]:
    """The largest metropolitan areas whose principal city has no meeting page: (title, population), biggest first."""
    with conn.cursor() as cur:
        cur.execute(
            "select cbsa_title, population from gold.coverage_metro "
            "where cbsa_type = 'metropolitan' and not principal_city_meeting_page "
            "order by population desc nulls last, cbsa_title limit %s",
            (limit,),
        )
        return [(title, pop) for title, pop in cur.fetchall()]


def state_names(conn) -> dict[str, str]:
    with conn.cursor() as cur:
        cur.execute(
            "select state_code, max(state_name) from public.jurisdictions "
            "where state_code is not null and state_name is not null group by state_code"
        )
        return {code: name for code, name in cur.fetchall()}


# --- jobs -----------------------------------------------------------------------------------------------------------


def job_problems(root: Path, now: float | None = None) -> list[str]:
    """Jobs that stalled, or ended with an error, in the last 24 hours. Names and codes only: a log line stays local.

    Reuses ``core_lib.job_watch``: its saved state says which running jobs are stalled, and the ``.exit`` file the
    launcher writes beside a log says how a job ended.
    """
    now = time.time() if now is None else now
    out: list[str] = []
    state = job_watch.load_state(root / "job_watch" / "state.json")
    for log, job in state.jobs.items():
        if job.stalled:
            quiet = job_watch.span(now - job.quiet_since)
            out.append(
                f"Stalled: {job_watch.job_name(log)} has done nothing for {quiet}"
            )
    running = set(job_watch.running_jobs(root))
    batch = root / "batch_jobs"
    if batch.is_dir():
        for path in sorted(batch.glob("launch_*.log")):
            try:
                recent = now - path.stat().st_mtime <= 86400
            except OSError:
                continue
            if not recent or str(path) in running:
                continue
            code = job_watch.exit_status(str(path))
            name = job_watch.job_name(str(path))
            if code is None:
                out.append(f"Crashed: {name} stopped without an exit code")
            elif code not in STOPPED_ON_PURPOSE:
                out.append(f"Failed: {name} ended with error {code}")
    return out


# --- benchmarks -----------------------------------------------------------------------------------------------------


def average(history: History, key: Key) -> tuple[float | None, int]:
    """The mean of ``key`` over the earlier stored days that hold a figure, and how many days that was.

    A day with no row, or a NULL, is left out: it is never counted as 0. No such day gives ``(None, 0)``.
    """
    values = [snap[key] for _, snap in history if snap.get(key) is not None]
    return (sum(values) / len(values), len(values)) if values else (None, 0)


def is_slowdown(today: int | None, avg: float | None) -> bool:
    """A crawl day that added less than half its average."""
    return (
        today is not None
        and avg is not None
        and avg > 0
        and today < SLOWDOWN_BELOW * avg
    )


def average_label(days: int) -> str:
    """How many days an average covers, when that is fewer than a week."""
    if days == 0:
        return "no history yet"
    return (
        "" if days >= HISTORY_DAYS else f"avg of {days} day{'' if days == 1 else 's'}"
    )


def versus_average(today: int | None, avg: float | None, days: int) -> str:
    """Today against the earlier average: ``+45``, ``-45``, ``same``; ``no history yet`` when there is none."""
    if today is None:
        return ""
    if avg is None:
        return "no history yet"
    diff = round(today - avg)
    text = "same" if diff == 0 else f"{diff:+,}"
    note = average_label(days)
    return f"{text} ({note})" if note else text


def slowdowns(today: Snapshot, history: History) -> list[str]:
    """One plain sentence for each crawl that added less than half its average."""
    out = []
    for measure, label in CRAWL_MEASURES:
        key = (NATION, "all", measure)
        avg, days = average(history, key)
        value = today.get(key)
        if is_slowdown(value, avg):
            span_text = (
                f"{HISTORY_DAYS}-day average"
                if days >= HISTORY_DAYS
                else f"average of the last {days} day{'' if days == 1 else 's'}"
            )
            out.append(f"{label}: {value:,}, well below the {span_text} of {avg:,.0f}")
    return out


# --- rendering ------------------------------------------------------------------------------------------------------


def number(value: int | None) -> str:
    return UNAVAILABLE if value is None else f"{value:,}"


def change_text(today: int | None, before: int | None, *, had_before: bool) -> str:
    """The change since the last snapshot: ``+12``, ``-3``, ``no change``, ``new`` (nothing to compare with) or ``''``."""
    if today is None:
        return ""
    if not had_before or before is None:
        return "new"
    diff = today - before
    if diff == 0:
        return "no change"
    return f"{diff:+,}"


def _arrow(change: str) -> str:
    if change.startswith("+"):
        return "▲ " + change
    if change.startswith("-"):
        return "▼ " + change
    return change


def cell(today: Snapshot, before: Snapshot, key: Key) -> tuple[str, str]:
    """The figure and its change since the last snapshot for one key. A key missing today has no figure."""
    if key not in today:
        return UNAVAILABLE, ""
    value = today[key]
    return number(value), change_text(value, before.get(key), had_before=key in before)


def benchmarked(today: Snapshot, history: History, key: Key) -> tuple[str, str, str]:
    """Today's figure, the change since the prior stored day, and the difference from the earlier average."""
    before = history[0][1] if history else {}
    value, change = cell(today, before, key)
    if not history:
        change = "" if today.get(key) is None else "new"
    avg, days = average(history, key)
    return value, change, versus_average(today.get(key), avg, days)


@dataclass(frozen=True)
class Report:
    subject: str
    text: str
    html: str


def _state_value(snap: Snapshot, state: str, kind: str, measure: str) -> int | None:
    """One figure of a state. A state with no government of that kind (no towns in Alaska) has 0, not "unavailable"."""
    key = (state, kind, measure)
    if key in snap:
        return snap[key]
    return 0 if (state, kind, "governments") not in snap else None


def _state_line_values(
    today: Snapshot, state: str, measure: str, kinds: Sequence[str] = COVERAGE_KINDS
) -> str:
    """``county/city/town/school`` figures for one state and measure, ``–`` for one we cannot read."""
    values = [_state_value(today, state, kind, measure) for kind in kinds]
    return "/".join("–" if v is None else f"{v:,}" for v in values)


def _state_change(
    today: Snapshot,
    before: Snapshot,
    state: str,
    measure: str,
    kinds: Sequence[str] = COVERAGE_KINDS,
) -> int | None:
    """Total change over the kinds, or None when any figure is missing on either day."""
    if not before:
        return None
    total = 0
    for kind in kinds:
        now, then = (
            _state_value(today, state, kind, measure),
            _state_value(before, state, kind, measure),
        )
        if now is None or then is None:
            return None
        total += now - then
    return total


OVERLAP_NOTE = (
    "A person lives in one county, often one city or town, and one school district, so these rows overlap and are "
    "not added up."
)
LEADERS_NOTE = (
    "Local officials (people, not governments): school boards, councils, county offices and the like. Left out: "
    "the state legislature's committee rows, state executives and anyone linked to a state."
)
POP_NOTE = (
    "People: the share of the kind's population that lives in a government with it. Special districts have no "
    "population, so their shares are not available. A government with no known population (a town or school "
    "district the Census figures miss) is left out of both sides of its share."
)


def population_share(snap: Snapshot, kind: str, measure: str) -> float | None:
    """The share of a kind's people living in a government with ``measure``, 0 to 1.

    None ("not available") when either figure is NULL or missing, or when the kind's population is 0 or less: an
    unknown population is never read as 0 people.
    """
    num = snap.get((NATION, kind, f"{measure}_pop"))
    den = snap.get((NATION, kind, "governments_pop"))
    if num is None or den is None or den <= 0:
        return None
    return num / den


def people_text(today: Snapshot, history: History, kind: str, measure: str) -> str:
    """The people column: the share, with its change in points since the prior stored day. The Governments row gives
    the population itself, in millions."""
    if measure == "governments":
        pop = today.get((NATION, kind, "governments_pop"))
        return UNAVAILABLE if pop is None or pop <= 0 else f"{pop / 1e6:,.1f} million"
    share = population_share(today, kind, measure)
    if share is None:
        return UNAVAILABLE
    text = f"{share * 100:.1f}%"
    if history:
        prev = population_share(history[0][1], kind, measure)
        if prev is not None:
            pts = round((share - prev) * 100, 1)
            text += " (same)" if pts == 0 else f" ({pts:+.1f} pts)"
    return text


def count_text(today: Snapshot, kind: str, measure: str, value: str) -> str:
    """The government count with its share of the kind's governments, e.g. ``1,237 (39.3%)``."""
    total = today.get((NATION, kind, "governments"))
    n = today.get((NATION, kind, measure))
    if measure == "governments" or n is None or not total:
        return value
    return f"{value} ({n / total * 100:.1f}%)"


def section_measures(kind: str) -> list[tuple[str, str]]:
    """The lines of one kind's section: its own word for its members, and no mayor where the kind has none."""
    return [
        (m, SEAT_LABELS.get(kind, label) if m == "with_council_members" else label)
        for m, label in SECTION_MEASURES
        if m != "with_mayor" or kind in ("city", "town")
    ]


def summary_text(
    day: date, today: Snapshot, history: History, problems: Sequence[str] = ()
) -> str:
    """The short form (#6014): for each measure the share of people, then the governments and their share, then what
    changed since the last stored day. The layers overlap, so nothing is added up."""
    before = history[0][1] if history else {}
    since = f"{history[0][0]:%b} {history[0][0].day}" if history else None
    L = [f"How complete our record is, {day:%A %B} {day.day}, {day.year}", ""]
    L += [f"Changes are since {since}." if since else "No earlier day is stored yet."]
    for heading, lines in (
        ("Slowdowns: a crawl added less than half its average", slowdowns(today, history)),
        ("Jobs that stalled or failed in the last 24 hours", problems),
    ):
        if lines:
            L += ["", heading, *(f"  {x}" for x in lines)]
    L += ["", "Share of people (number of governments, share of governments), change"]
    for kind in COVERAGE_KINDS:
        total = today.get((NATION, kind, "governments"))
        people = today.get((NATION, kind, "governments_pop"))
        L += ["", f"{KIND_LABELS[kind]} ({millions(people or None)} people, {number(total)} governments)"]
        for measure, label in section_measures(kind):
            if measure == "governments":
                continue
            key = (NATION, kind, measure)
            n = today.get(key)
            if n is None or not total:
                L.append(f"  {label}: {UNAVAILABLE}")
                continue
            share = population_share(today, kind, measure)
            line = f"  {label}: {'people ' + UNAVAILABLE if share is None else f'{share * 100:.1f}% of people'}"
            line += f" ({n:,} government{'' if n == 1 else 's'}, {n / total * 100:.1f}%)"
            change = change_text(n, before.get(key), had_before=key in before)
            L.append(line if change in ("", "no change") else f"{line}, {change}")
    return "\n".join([*L, "", SECTION_NOTE, "", OVERLAP_NOTE, ""])


def millions(n: int | None) -> str:
    return UNAVAILABLE if n is None else f"{n / 1e6:,.1f} million"


def metro_lines(
    today: Snapshot, history: History
) -> tuple[list[tuple[str, str, str, str]], list[str]]:
    """The metro table (label, value with its share of metro areas, vs yesterday, vs average) and the people lines.

    Every figure comes from today's snapshot; a missing one says "not available", never 0.
    """
    total = today.get((NATION, METRO, "metros"))
    rows = [("Metro areas", *benchmarked(today, history, (NATION, METRO, "metros")))]
    for m, label in METRO_MEASURES:
        value, change, avg = benchmarked(today, history, (NATION, METRO, m))
        n = today.get((NATION, METRO, m))
        if n is not None and total:
            value = f"{value} ({n / total * 100:.1f}%)"
        rows.append((label, value, change, avg))
    people: list[str] = []
    covered = today.get((NATION, METRO, "metro_population_covered"))
    in_metros = today.get((NATION, METRO, "metro_population"))
    if covered is None or not in_metros:
        people.append(f"People covered in metro areas: {UNAVAILABLE}")
    else:
        people.append(
            f"People covered in metro areas: {millions(covered)} of {millions(in_metros)} "
            f"({covered / in_metros * 100:.1f}%)"
        )
    counties = today.get((NATION, OUTSIDE_METRO, "counties"))
    with_page = today.get((NATION, OUTSIDE_METRO, "counties_meeting_page"))
    out_pop = today.get((NATION, OUTSIDE_METRO, "population"))
    out_cov = today.get((NATION, OUTSIDE_METRO, "population_covered"))
    if counties is None or with_page is None:
        people.append(f"Outside metro areas: {UNAVAILABLE}")
    else:
        line = f"Outside metro areas: {with_page:,} of {counties:,} counties have a meeting page"
        if out_cov is not None and out_pop:
            line += f"; {millions(out_cov)} of their {millions(out_pop)} people ({out_cov / out_pop * 100:.1f}%)"
        people.append(line)
    return rows, people


def _signed(n: int) -> str:
    return "0" if n == 0 else f"{n:+,}"


def accounted_rows(
    today: Snapshot, before: Snapshot
) -> tuple[list[list[str]], list[str]]:
    """The "Accounted for" table: a row for each kind, then the total. Cells are figures, ``–`` when unavailable."""
    measures = (
        "census_governments",
        "in_our_list",
        "matched_to_census",
        "not_governments",
    )
    rows: list[list[str]] = []
    totals: list[int | None] = [0, 0, 0, 0]
    gap_total: int | None = 0
    for kind in KINDS:
        figs = [today.get((NATION, kind, m)) for m in measures]
        cells = []
        for m, v in zip(measures, figs, strict=True):
            c = (
                change_text(
                    v,
                    before.get((NATION, kind, m)),
                    had_before=(NATION, kind, m) in before,
                )
                if before
                else ""
            )
            cells.append(
                "–"
                if v is None
                else f"{v:,}" + (f" ({c})" if c not in ("", "no change", "new") else "")
            )
        gap = None if figs[0] is None or figs[1] is None else figs[1] - figs[0]
        cells.insert(3, "–" if gap is None else _signed(gap))
        rows.append([KIND_LABELS[kind], *cells])
        for i, v in enumerate(figs):
            totals[i] = None if totals[i] is None or v is None else totals[i] + v
        gap_total = None if gap_total is None or gap is None else gap_total + gap
    total_cells = ["–" if v is None else f"{v:,}" for v in totals]
    total_cells.insert(3, "–" if gap_total is None else _signed(gap_total))
    return rows, ["Total", *total_cells]


ACCOUNT_HEADS = ("", "Census", "Ours", "Matched", "Ours − Census", "Not govts")


def render(
    day: date,
    today: Snapshot,
    history: History,
    names: Mapping[str, str],
    problems: Sequence[str],
    gaps: Sequence[tuple[str, int | None]] = (),
) -> Report:
    """The email: slowdowns first, the accounting, a table for each kind, crawls and jobs, then each state."""
    before = history[0][1] if history else {}
    before_day = history[0][0] if history else None
    since = (
        f"since {before_day:%b} {before_day.day}"
        if before_day
        else "no earlier snapshot yet"
    )
    days = len(history)
    avg_note = (
        "no history for an average yet"
        if not days
        else f"the average of the last {days} stored day{'' if days == 1 else 's'}"
        + (" (fewer than 7 so far)" if days < HISTORY_DAYS else "")
    )
    states = sorted(
        {s for s, _, _ in today if s != NATION},
        key=lambda s: (names.get(s, s).lower(), s),
    )
    slow = slowdowns(today, history)
    acc_rows, acc_total = accounted_rows(today, before)
    n_states = today.get((NATION, "state", "in_our_list"))
    title = f"How complete our record is, {day:%A %B} {day.day}, {day.year}"
    benchmark_note = (
        "No earlier day is stored yet, so there is nothing to compare with."
        if not days
        else f"Change is {since}. The comparison with the average is against {avg_note}."
    )

    def leaders_table() -> list[tuple[str, str, str, str]]:
        total = today.get((NATION, "all", "officials_local"))
        rows = []
        for m, label in LEADER_MEASURES:
            value, change, avg = benchmarked(today, history, (NATION, "all", m))
            n = today.get((NATION, "all", m))
            if m != "officials_local" and n is not None and total:
                value = f"{value} ({n / total * 100:.1f}%)"
            rows.append((label, value, change, avg))
        return rows

    def kind_table(kind: str, measures) -> list[tuple[str, str, str, str]]:
        return [
            (label, *benchmarked(today, history, (NATION, kind, m)))
            for m, label in measures
        ]

    def people_table(kind: str, measures) -> list[tuple[str, str, str, str, str]]:
        """label, people share, governments (count and share), vs yesterday, vs average."""
        out = []
        for m, label in measures:
            value, change, avg = benchmarked(today, history, (NATION, kind, m))
            out.append(
                (
                    label,
                    people_text(today, history, kind, m),
                    count_text(today, kind, m, value),
                    change,
                    avg,
                )
            )
        return out

    crawl = [
        (label, *benchmarked(today, history, (NATION, "all", m)))
        for m, label in CRAWL_MEASURES
    ]
    has_metro = (NATION, METRO, "metros") in today
    metro_rows, metro_people = metro_lines(today, history) if has_metro else ([], [])
    gap_lines = [f"{title} ({millions(pop)})" for title, pop in gaps]

    # ---- plain text
    L = [title, "", benchmark_note, ""]
    if slow:
        L += (
            ["Slowdowns: a crawl added less than half its average", ""]
            + [f"  {x}" for x in slow]
            + [""]
        )
    L += ["Accounted for: every government in the Census of Governments 2022", ""]
    L.append(f"{ACCOUNT_HEADS[0]:20}" + "".join(f"{h:>15}" for h in ACCOUNT_HEADS[1:]))
    for row in [*acc_rows, acc_total]:
        L.append(f"{row[0]:20}" + "".join(f"{c:>15}" for c in row[1:]))
    if n_states is not None:
        L.append(f"Also in our list: {n_states:,} states (not in the Census count).")
    L.append(
        "Matched: Census units tied to our rows by their codes. School districts carry no Census code in our list."
    )
    L.append("")
    for kind in COVERAGE_KINDS:
        L += [
            KIND_LABELS[kind],
            f"  {'':36}{'People':>16}{'Governments':>20}{'vs yesterday':>14}{'vs average':>24}",
        ]
        for label, ppl, value, change, avg in people_table(kind, section_measures(kind)):
            L.append(f"  {label:36}{ppl:>16}{value:>20}{change:>14}{avg:>24}")
        L.append("")
    L += [SECTION_NOTE, OVERLAP_NOTE, POP_NOTE, ""]
    if has_metro:
        L += [
            "Metro areas",
            "",
            f"  {'':36}{'Today':>22}{'vs yesterday':>14}{'vs average':>24}",
        ]
        for label, value, change, avg in metro_rows:
            L.append(f"  {label:36}{value:>22}{change:>14}{avg:>24}")
        L += [""] + [f"  {x}" for x in metro_people] + [""]
        if gap_lines:
            L += ["  The largest metro areas whose principal city has no meeting page:"]
            L += [f"    {x}" for x in gap_lines] + [""]
        L += [METRO_NOTE, ""]
    for title_, measures in (
        ("Documents", DOCUMENT_MEASURES),
        ("Leaders and bodies", BODY_MEASURES),
    ):
        L += [title_, ""]
        for kind in COVERAGE_KINDS:
            L += [
                f"{KIND_LABELS[kind]}",
                f"  {'':36}{'People':>16}{'Governments':>20}{'vs yesterday':>14}{'vs average':>24}",
            ]
            for label, ppl, value, change, avg in people_table(kind, measures):
                L.append(f"  {label:36}{ppl:>16}{value:>20}{change:>14}{avg:>24}")
            L.append("")
        L += [OVERLAP_NOTE, ""]
    L += [
        LEADERS_NOTE,
        "",
        f"  {'':36}{'Today':>22}{'vs yesterday':>14}{'vs average':>24}",
    ]
    for label, value, change, avg in leaders_table():
        L.append(f"  {label:36}{value:>22}{change:>14}{avg:>24}")
    L.append("")
    L += [
        f"{KIND_LABELS[SPECIAL]} (lower priority: most sources do not carry them yet)",
        "",
    ]
    L.append(f"  {'':36}{'Today':>12}{'vs yesterday':>16}{'vs average':>26}")
    for label, value, change, avg in kind_table(SPECIAL, SPECIAL_MEASURES):
        L.append(f"  {label:36}{value:>12}{change:>16}{avg:>26}")
    L += ["", "Added by the crawls in the last 24 hours", ""]
    L.append(f"  {'':36}{'Today':>12}{'vs yesterday':>16}{'vs average':>26}")
    for label, value, change, avg in crawl:
        L.append(f"  {label:36}{value:>12}{change:>16}{avg:>26}")
    L += ["", "Jobs that stalled or failed in the last 24 hours", ""]
    L += [f"  {p}" for p in problems] or ["  None."]
    L += [
        "",
        STATE_NOTE,
        "",
    ]
    for state in states:
        L.append(f"{names.get(state, state)} ({state})")
        for measure, label in GOVERNMENT_MEASURES:
            change = _state_change(today, before, state, measure)
            tail = f" ({change:+,})" if change else ""
            L.append(f"    {label:38}{_state_line_values(today, state, measure)}{tail}")
        for measure, label in (
            ("census_governments", "Census count"),
            ("in_our_list", "In our list"),
        ):
            L.append(
                f"    {label:38}{_state_line_values(today, state, measure, KINDS)}"
            )
        L.append(
            f"    {'Special districts: govts / website':38}{_state_line_values(today, state, 'governments', (SPECIAL,))}"
            f" / {_state_line_values(today, state, 'with_website', (SPECIAL,))}"
        )
    text = "\n".join(L) + "\n"

    # ---- HTML (narrow tables, so a phone can read them)
    esc = html.escape
    th = "padding:3px 6px;text-align:right;border-bottom:1px solid #ccc"
    td = "padding:2px 6px;text-align:right;border-bottom:1px solid #eee"

    def left(style: str) -> str:
        return style.replace("right", "left")

    def arrowed(c: str) -> str:
        return f'<span style="color:#555">{esc(_arrow(c))}</span>' if c else ""

    def table(heads: Sequence[str], rows: Sequence[Sequence[str]], *, arrows=()) -> str:
        out = ['<table style="border-collapse:collapse;font-size:13px"><tr>']
        out += [
            f'<th style="{left(th) if i == 0 else th}">{esc(h)}</th>'
            for i, h in enumerate(heads)
        ]
        out.append("</tr>")
        for row in rows:
            out.append("<tr>")
            for i, c in enumerate(row):
                shown = arrowed(c) if i in arrows else esc(c)
                out.append(f'<td style="{left(td) if i == 0 else td}">{shown}</td>')
            out.append("</tr>")
        return "".join(out) + "</table>"

    H = [
        f'<div style="font-family:Arial,sans-serif;font-size:14px;color:#222;max-width:640px"><h2>{esc(title)}</h2>'
    ]
    H.append(f"<p>{esc(benchmark_note)}</p>")
    if slow:
        H.append(
            '<h3 style="color:#a33">Slowdowns: a crawl added less than half its average</h3><ul>'
        )
        H += [f"<li>{esc(x)}</li>" for x in slow]
        H.append("</ul>")
    H.append(
        "<h3>Accounted for: every government in the Census of Governments 2022</h3>"
    )
    H.append(table(ACCOUNT_HEADS, [*acc_rows, acc_total]))
    if n_states is not None:
        H.append(
            f"<p>Also in our list: {n_states:,} states (not in the Census count).</p>"
        )
    H.append(
        "<p>Matched: Census units tied to our rows by their codes. School districts carry no Census code in our list.</p>"
    )
    for kind in COVERAGE_KINDS:
        H.append(f"<h3>{esc(KIND_LABELS[kind])}</h3>")
        H.append(
            table(
                ("", "People", "Governments", "vs yesterday", "vs average"),
                people_table(kind, section_measures(kind)),
                arrows=(3, 4),
            )
        )
    H.append(
        f"<p>{esc(SECTION_NOTE)}</p><p>{esc(OVERLAP_NOTE)}</p><p>{esc(POP_NOTE)}</p>"
    )
    if has_metro:
        H.append("<h3>Metro areas</h3>")
        H.append(
            table(
                ("", "Today", "vs yesterday", "vs average"), metro_rows, arrows=(2, 3)
            )
        )
        H.append("<p>" + "<br>".join(esc(x) for x in metro_people) + "</p>")
        if gap_lines:
            H.append(
                "<p>The largest metro areas whose principal city has no meeting page:</p><ul>"
            )
            H += [f"<li>{esc(x)}</li>" for x in gap_lines]
            H.append("</ul>")
        H.append(f"<p>{esc(METRO_NOTE)}</p>")
    for title_, measures in (
        ("Documents", DOCUMENT_MEASURES),
        ("Leaders and bodies", BODY_MEASURES),
    ):
        H.append(f"<h3>{esc(title_)}</h3>")
        for kind in COVERAGE_KINDS:
            H.append(f"<h4>{esc(KIND_LABELS[kind])}</h4>")
            H.append(
                table(
                    ("", "People", "Governments", "vs yesterday", "vs average"),
                    people_table(kind, measures),
                    arrows=(3, 4),
                )
            )
        H.append(f"<p>{esc(OVERLAP_NOTE)}</p>")
    H.append(f"<h3>Leaders</h3><p>{esc(LEADERS_NOTE)}</p>")
    H.append(
        table(
            ("", "Today", "vs yesterday", "vs average"), leaders_table(), arrows=(2, 3)
        )
    )
    H.append(
        f"<h3>{esc(KIND_LABELS[SPECIAL])}</h3><p>Lower priority: most sources do not carry them yet.</p>"
    )
    H.append(
        table(
            ("", "Today", "vs yesterday", "vs average"),
            kind_table(SPECIAL, SPECIAL_MEASURES),
            arrows=(2, 3),
        )
    )
    H.append("<h3>Added by the crawls in the last 24 hours</h3>")
    H.append(table(("", "Today", "vs yesterday", "vs average"), crawl, arrows=(2, 3)))
    H.append("<h3>Jobs that stalled or failed in the last 24 hours</h3>")
    H.append(
        "<ul>" + "".join(f"<li>{esc(p)}</li>" for p in problems) + "</ul>"
        if problems
        else "<p>None.</p>"
    )
    H.append(f"<h3>Each state</h3><p>{STATE_NOTE}</p>")
    heads = [
        "State",
        *[label for _, label in GOVERNMENT_MEASURES],
        "Census count",
        "In our list",
    ]
    rows = []
    for state in states:
        row = [names.get(state, state)]
        for measure, _ in GOVERNMENT_MEASURES:
            change = _state_change(today, before, state, measure)
            row.append(
                _state_line_values(today, state, measure)
                + (f" ({change:+,})" if change else "")
            )
        row.append(_state_line_values(today, state, "census_governments", KINDS))
        row.append(_state_line_values(today, state, "in_our_list", KINDS))
        rows.append(row)
    H.append(
        '<div style="overflow-x:auto">'
        + table(heads, rows).replace("font-size:13px", "font-size:11px")
        + "</div></div>"
    )
    return Report(f"Coverage report {day.isoformat()}", text, "".join(H))


# --- building and sending -------------------------------------------------------------------------------------------


def build_snapshot(root: Path | None = None) -> None:
    """``dbt run --select coverage_metro coverage_daily`` through the one-build-at-a-time guard (``hosting.dbt_guard``).

    dbt is its own uv project, so it runs as a subprocess; the guard finds dbt (the main checkout's when this is a
    worktree). Raises ``RuntimeError`` when the build fails.
    """
    root = root or repo_root(__file__)
    cmd = [
        sys.executable,
        "-m",
        "hosting.dbt_guard",
        "--",
        "run",
        "--select",
        "coverage_metro",
        "coverage_daily",
    ]
    logger.info(
        "building today's snapshot: dbt run --select coverage_metro coverage_daily"
    )
    done = subprocess.run(
        cmd, cwd=root / "dbt_project", check=False, capture_output=True, text=True
    )
    if done.returncode != 0:
        logger.error(
            "dbt failed (exit {}):\n{}",
            done.returncode,
            "\n".join(done.stdout.splitlines()[-15:]),
        )
        raise RuntimeError("coverage_daily did not build")
    logger.success("snapshot built")


def to_message(report: Report, to: str, settings: EmailSettings) -> EmailMessage:
    """A plain message for the owner. It has no unsubscribe footer: it is an internal report, sent to one address."""
    msg = EmailMessage()
    msg["From"] = settings.sender
    msg["To"] = to
    msg["Subject"] = report.subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=settings.sender_domain or None)
    msg.set_content(report.text)
    msg.add_alternative(report.html, subtype="html")
    return msg


def send(report: Report, env: Mapping[str, str] = os.environ) -> bool:
    """Mail the report to ``COVERAGE_REPORT_TO``. False when it could not be sent; never logs the address."""
    to = (env.get("COVERAGE_REPORT_TO") or "").strip()
    if not to:
        logger.error("COVERAGE_REPORT_TO is not set: nothing sent")
        return False
    try:
        settings = EmailSettings.from_env(env)
        if not settings.sender_address:
            raise EmailConfigError("EMAIL_FROM has no address")
        transport = get_transport(settings)
        transport.deliver(to_message(report, to, settings), settings.sender_address, to)
    except (EmailConfigError, smtplib.SMTPException, OSError) as exc:
        logger.error("sending failed: {}", type(exc).__name__)
        return False
    logger.success("report sent through the {} transport", transport.name)
    return True


def parse_date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"{value!r} is not a date: use YYYY-MM-DD"
        ) from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    form = parser.add_mutually_exclusive_group()
    form.add_argument(
        "--summary",
        action="store_true",
        help="print the short form: one line for each measure of each kind",
    )
    form.add_argument(
        "--send",
        action="store_true",
        help="mail it to COVERAGE_REPORT_TO (else print the text)",
    )
    parser.add_argument(
        "--date",
        type=parse_date,
        default=None,
        help="report on this day's snapshot (default: today)",
    )
    parser.add_argument(
        "--no-build",
        action="store_true",
        help="read the stored snapshot without building today's",
    )
    parser.add_argument(
        "--cache-root", type=Path, default=repo_root(__file__) / "data" / "cache"
    )
    args = parser.parse_args(argv)
    today = date.today()
    day = args.date or today
    if day > today:
        parser.error("--date can't be in the future")
    try:
        if not args.no_build:
            if day == today:
                build_snapshot()
            else:
                logger.warning(
                    "--date is not today: reading the stored snapshot, not building one"
                )
        import psycopg2

        from core_lib.db.target_url import resolve_target_database_url

        with psycopg2.connect(
            resolve_target_database_url(), connect_timeout=10
        ) as conn:
            snapshot = read_snapshot(conn, day)
            if not snapshot:
                logger.error(
                    "no snapshot for {}: run without --no-build (today) or pick a day that has one",
                    day,
                )
                return 1
            history = read_history(conn, day)
            names = state_names(conn)
            gaps = metro_gaps(conn)
        problems = job_problems(args.cache_root)
        if args.summary:
            print(summary_text(day, snapshot, history, problems))
            return 0
        report = render(day, snapshot, history, names, problems, gaps)
    except (
        RuntimeError,
        OSError,
    ) as exc:  # the text of a database error can quote the address, so only its kind is logged
        logger.error("coverage report failed: {}", type(exc).__name__)
        return 1
    if args.send:
        return 0 if send(report) else 1
    print(report.text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
