"""The owner's daily email on how complete our record is (#4445).

``python -m core_lib.coverage_report [--send] [--date YYYY-MM-DD] [--no-build]``

1. Builds today's snapshot: ``dbt run --select coverage_daily`` (the SQL is in dbt; this module has none beyond reading
   the result). ``--no-build`` skips it.
2. Reads the day's rows from ``gold.coverage_daily`` and those of the last earlier day, so the change is a subtraction of
   two stored days rather than something remembered.
3. Prints the plain-text email, or with ``--send`` mails it to ``COVERAGE_REPORT_TO`` through the transport in
   ``core_lib.email`` (``EMAIL_TRANSPORT``, ``SMTP_*``). No address is in the code.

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

KINDS = ("city", "town", "county")
NATION = "US"
UNAVAILABLE = "not available"
STOPPED_ON_PURPOSE = (
    "0",
    "130",
    "143",
)  # finished, or stopped by hand (see job_watch.ended)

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
CRAWL_MEASURES: tuple[tuple[str, str], ...] = (
    ("youtube_videos_added_24h", "YouTube meeting videos added"),
    ("platform_meetings_added_24h", "Meeting-portal meetings added"),
    ("openpublica_meetings_added_24h", "Open Publica meetings added"),
    ("meeting_pages_surveyed_24h", "Websites and portals checked"),
)
# the short column heads of the state table, in the same order as GOVERNMENT_MEASURES
STATE_HEADS = (
    "Govts",
    "Website",
    "Meeting page",
    "YouTube",
    "Video",
    "Transcript",
    "Any meeting",
    "Last 30 days",
    "Upcoming",
    "Officials",
    "Events",
)

Key = tuple[str, str, str]  # state_code, jurisdiction_kind, measure
Snapshot = dict[Key, int | None]


# --- reading --------------------------------------------------------------------------------------------------------


def read_snapshot(conn, day: date) -> Snapshot:
    """One day's rows. A NULL value stays ``None``: it is "not available", never 0."""
    with conn.cursor() as cur:
        cur.execute(
            "select state_code, jurisdiction_kind, measure, value from gold.coverage_daily where report_date = %s",
            (day,),
        )
        return {(s, k, m): v for s, k, m, v in cur.fetchall()}


def previous_day(conn, day: date) -> date | None:
    """The last snapshot day before ``day`` (yesterday when the timer ran, else the one before)."""
    with conn.cursor() as cur:
        cur.execute(
            "select max(report_date) from gold.coverage_daily where report_date < %s",
            (day,),
        )
        row = cur.fetchone()
    return row[0] if row else None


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
    """The figure and its change for one key. A key missing today has no figure."""
    if key not in today:
        return UNAVAILABLE, ""
    value = today[key]
    return number(value), change_text(value, before.get(key), had_before=key in before)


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


def _state_line_values(today: Snapshot, state: str, measure: str) -> str:
    """``city/town/county`` figures for one state and measure, ``–`` for one we cannot read."""
    values = [_state_value(today, state, kind, measure) for kind in KINDS]
    return "/".join("–" if v is None else f"{v:,}" for v in values)


def _state_change(
    today: Snapshot, before: Snapshot, state: str, measure: str
) -> int | None:
    """Total change over the three kinds, or None when any figure is missing on either day."""
    if not before:
        return None
    total = 0
    for kind in KINDS:
        now, then = (
            _state_value(today, state, kind, measure),
            _state_value(before, state, kind, measure),
        )
        if now is None or then is None:
            return None
        total += now - then
    return total


def render(
    day: date,
    today: Snapshot,
    before: Snapshot,
    before_day: date | None,
    names: Mapping[str, str],
    problems: Sequence[str],
) -> Report:
    """The email: national table, crawl totals and job problems, then each state."""
    since = (
        f"since {before_day:%b} {before_day.day}"
        if before_day
        else "no earlier snapshot yet"
    )
    states = sorted(
        {s for s, _, _ in today if s != NATION},
        key=lambda s: (names.get(s, s).lower(), s),
    )

    # national table
    nat_rows = []
    for measure, label in GOVERNMENT_MEASURES:
        cells = [cell(today, before, (NATION, kind, measure)) for kind in KINDS]
        nat_rows.append((label, cells))

    crawl_rows = []
    for measure, label in CRAWL_MEASURES:
        # a last-24-hours total is already a change, so it is shown as it is
        crawl_rows.append((label, number(today.get((NATION, "all", measure)))))

    # ---- plain text
    lines = [
        f"How complete our record is, {day:%A %B} {day.day}, {day.year}",
        "",
        "Governments with each thing, nationally. Change is " + since + ".",
        "",
        f"{'':38}{'Cities':>22}{'Towns':>22}{'Counties':>22}",
    ]
    for label, cells in nat_rows:
        parts = [f"{v} ({c})" if c else v for v, c in cells]
        lines.append(f"{label:38}" + "".join(f"{p:>22}" for p in parts))
    lines += ["", "Added by the crawls in the last 24 hours", ""]
    for label, value in crawl_rows:
        lines.append(f"  {label:38}{value:>16}")
    lines += ["", "Jobs that stalled or failed in the last 24 hours", ""]
    lines += [f"  {p}" for p in problems] or ["  None."]
    lines += [
        "",
        "Each state: cities / towns / counties. A change in brackets is the total over the three kinds.",
        "",
    ]
    for state in states:
        lines.append(f"{names.get(state, state)} ({state})")
        for measure, label in GOVERNMENT_MEASURES:
            change = _state_change(today, before, state, measure)
            tail = f" ({change:+,})" if change else ""
            lines.append(
                f"    {label:38}{_state_line_values(today, state, measure)}{tail}"
            )
    text = "\n".join(lines) + "\n"

    # ---- HTML
    esc = html.escape
    th = "padding:4px 8px;text-align:right;border-bottom:1px solid #ccc"
    td = "padding:3px 8px;text-align:right;border-bottom:1px solid #eee;white-space:nowrap"
    out = [
        '<div style="font-family:Arial,sans-serif;font-size:14px;color:#222">',
        f"<h2>How complete our record is, {esc(f'{day:%A %B} {day.day}, {day.year}')}</h2>",
        f"<p>Governments with each thing, nationally. Change is {esc(since)}.</p>",
        '<table style="border-collapse:collapse"><tr><th style="'
        + th.replace("right", "left")
        + '"></th>'
        + "".join(f'<th style="{th}">{h}</th>' for h in ("Cities", "Towns", "Counties"))
        + "</tr>",
    ]
    for label, cells in nat_rows:
        out.append(f'<tr><td style="{td.replace("right", "left")}">{esc(label)}</td>')
        for value, change in cells:
            extra = (
                f' <span style="color:#666">{esc(_arrow(change))}</span>'
                if change
                else ""
            )
            out.append(f'<td style="{td}">{esc(value)}{extra}</td>')
        out.append("</tr>")
    out.append("</table>")
    out.append("<h3>Added by the crawls in the last 24 hours</h3><table>")
    for label, value in crawl_rows:
        out.append(
            f'<tr><td style="padding:2px 8px">{esc(label)}</td><td style="{td}">{esc(value)}</td></tr>'
        )
    out.append("</table><h3>Jobs that stalled or failed in the last 24 hours</h3>")
    if problems:
        out.append("<ul>" + "".join(f"<li>{esc(p)}</li>" for p in problems) + "</ul>")
    else:
        out.append("<p>None.</p>")
    out.append(
        "<h3>Each state</h3><p>Cities / towns / counties. A change in brackets is the total over the three kinds.</p>"
        '<table style="border-collapse:collapse;font-size:12px"><tr>'
        f'<th style="{th.replace("right", "left")}">State</th>'
        + "".join(f'<th style="{th}">{esc(h)}</th>' for h in STATE_HEADS)
        + "</tr>"
    )
    for state in states:
        out.append(
            f'<tr><td style="{td.replace("right", "left")}">{esc(names.get(state, state))}</td>'
        )
        for measure, _ in GOVERNMENT_MEASURES:
            change = _state_change(today, before, state, measure)
            tail = f' <span style="color:#666">({change:+,})</span>' if change else ""
            out.append(
                f'<td style="{td}">{esc(_state_line_values(today, state, measure))}{tail}</td>'
            )
        out.append("</tr>")
    out.append("</table></div>")
    subject = f"Coverage report {day.isoformat()}"
    return Report(subject, text, "".join(out))


# --- building and sending -------------------------------------------------------------------------------------------


def build_snapshot(root: Path | None = None) -> None:
    """``dbt run --select coverage_daily`` through the one-build-at-a-time guard (``hosting.dbt_guard``).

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
        "coverage_daily",
    ]
    logger.info("building today's snapshot: dbt run --select coverage_daily")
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
    parser.add_argument(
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
            before_day = previous_day(conn, day)
            before = read_snapshot(conn, before_day) if before_day else {}
            names = state_names(conn)
        report = render(
            day, snapshot, before, before_day, names, job_problems(args.cache_root)
        )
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
