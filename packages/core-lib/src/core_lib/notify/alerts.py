"""Topic alerts (#3578): ``python -m core_lib.notify.alerts [--send] [--only-user N] [--day YYYY-MM-DD]``.

Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` ("Jobs", Decisions 5 and 6, "As built
(#3578)").

* **Matching.** Records new ``alert_match`` rows: confirmed agenda items (``agenda_text`` or ``official_notice`` in
  ``topic_upcoming``) on a topic the reader follows with alerts on, in a place the reader follows
  (``core_lib.notify.topic_alerts``). Never ``place_discussed_before`` guesses.
* **Daily email.** Then sends one email to each reader who chose daily alerts (``user_email_pref.alert_frequency =
  'daily'``) and has a match no email has carried yet; none on a day with nothing new. Readers who keep the default
  get their alerts in the Monday email instead (``core_lib.notify.weekly_email``).
* **Dry run is the default.** It counts the matches it would record and the emails it would send, and writes nothing.
  ``--dry-run`` says so explicitly; ``--send`` records and sends; ``--only-user N`` limits the run to one reader.
* **Never twice.** The same claim as the weekly email: ``email_send (user_id, 'alert_daily', the day)`` is inserted in
  the transaction that sends, records the send and marks the matches it carried. A failed send is retried once by a
  rerun the same day; after that its alerts go in the next day's email.
* **Pace and logs.** The weekly email's pace (``EMAIL_RATE_PER_MINUTE``, ``EMAIL_RATE_PER_HOUR``, counted over every
  send). Logs and prints counts only: never an address, a token, a user id, a topic or a place.

Reads ``API_DATABASE_URL`` (readers, follows, matches, sends) and ``EDITIONS_DATABASE_URL`` (the serving database:
``topic_upcoming`` and the topic names). Runs on GitHub Actions (``.github/workflows/topic-alerts.yml``), never on paid
compute.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import asyncpg
from loguru import logger

from core_lib.email import EmailSettings, Transport, get_transport
from core_lib.notify import topic_alerts
from core_lib.notify.alert_render import build_daily_alert_email, item_count
from core_lib.notify.topic_alerts import MatchCounts
from core_lib.notify.weekly_email import (
    MAX_ATTEMPTS,
    PRIOR_SQL,
    Composed,
    Pace,
    _dsn,
    check_sender,
    deliver,
)

KIND = "alert_daily"

# Read inside the claim: the reader still has a verified sign-in, hasn't stopped all email and still wants daily.
STILL_DAILY_SQL = """
SELECT u.email
FROM "user" u
JOIN user_email_pref p ON p.user_id = u.user_id
WHERE u.user_id = $1 AND u.is_verified IS TRUE AND u.is_active IS NOT FALSE
  AND p.all_off_at IS NULL AND p.alert_frequency = 'daily'
"""


@dataclass
class AlertRunCounts:
    readers: int = 0  # daily readers with a new alert
    to_send: int = 0
    already: int = 0  # today's email already sent, or failed twice
    sent: int = 0
    failed: int = 0
    retried: int = 0
    left: int = 0  # not sent because the hour's limit was reached
    items: int = 0  # alerts in the emails sent (or that would be sent)
    matches: MatchCounts | None = None

    def summary(self, day: date, *, dry_run: bool) -> str:
        head = f"daily topic alerts {day.isoformat()}"
        common = f"{self.readers} daily readers with something new, {self.already} already done"
        if dry_run:
            line = f"{head} (dry run, nothing sent or written): {self.to_send} would get an email ({self.items} alerts); {common}"
        else:
            line = (
                f"{head}: {self.sent} sent ({self.items} alerts), {self.failed} failed ({self.retried} retries), "
                f"{self.left} left for the next run; {common}"
            )
            if self.left or (self.failed and self.failed > self.retried):
                line += f". Run again with --day {day.isoformat()} to send the rest and retry the failed once"
        if self.matches is not None:
            line += f". {self.matches.line(dry_run=dry_run)}"
        return line


async def run(
    api: Any,
    serving: Any,
    *,
    day: date | None = None,
    send_mode: bool = False,
    only_user: int | None = None,
    settings: EmailSettings | None = None,
    transport: Transport | None = None,
    pace: Pace | None = None,
    sleep: Callable[[float], Any] = time.sleep,
) -> AlertRunCounts:
    """Match, then send the daily alert emails for ``day`` (default today, UTC). ``api`` and ``serving`` are asyncpg
    connections. A dry run writes nothing."""
    day = day or datetime.now(UTC).date()
    pace = pace or Pace.from_env()
    counts = AlertRunCounts()
    gathered = await topic_alerts.gather(
        api,
        serving,
        today=day,
        frequency="daily",
        only_user=only_user,
        record=send_mode,
    )
    counts.matches = gathered.counts
    counts.readers = len(gathered.by_user)
    prior = {
        r["user_id"]: (r["status"], r["attempts"])
        for r in await api.fetch(PRIOR_SQL, KIND, day)
    }

    queue: list[tuple[int, bool]] = []
    for user_id in sorted(gathered.by_user):
        status, attempts = prior.get(user_id, (None, 0))
        if status == "sent" or (status == "failed" and attempts >= MAX_ATTEMPTS):
            counts.already += 1
            continue
        counts.to_send += 1
        queue.append((user_id, status == "failed"))
        if not send_mode:
            counts.items += item_count(gathered.by_user[user_id])

    if not send_mode:
        return counts

    settings = settings or EmailSettings.from_env()
    secret, site = check_sender(settings)
    transport = transport or get_transport(settings)

    async def compose(user_id: int) -> Composed | None:
        address = await api.fetchval(STILL_DAILY_SQL, user_id)
        if address is None:
            return None
        topics = await topic_alerts.claim_pending(
            api, user_id, today=day, frequency="daily", gathered=gathered
        )
        if not topics:
            return None
        message = build_daily_alert_email(
            to=address or "",
            user_id=user_id,
            topics=topics,
            day=day,
            site=site,
            secret=secret,
        )
        return Composed(message=message, topics=topics)

    def on_sent(composed: Composed) -> None:
        counts.items += item_count(composed.topics)

    await deliver(
        api,
        queue,
        kind=KIND,
        period=day,
        compose=compose,
        counts=counts,
        on_sent=on_sent,
        settings=settings,
        transport=transport,
        pace=pace,
        sleep=sleep,
        label="daily topic alerts",
    )
    return counts


# ---------------------------------------------------------------------------------------------------------- CLI


def _parse_day(text: str | None) -> date | None:
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise SystemExit("--day must be a date, YYYY-MM-DD") from None


async def _main(args: argparse.Namespace) -> AlertRunCounts:
    api_dsn, serving_dsn = _dsn("API_DATABASE_URL"), _dsn("EDITIONS_DATABASE_URL")
    day = _parse_day(args.day) or datetime.now(UTC).date()
    try:
        api = await asyncpg.connect(api_dsn)
        serving = await asyncpg.connect(serving_dsn)
    except (OSError, asyncpg.PostgresError) as exc:
        # The class name only: a connection error can quote the host or the user.
        raise SystemExit(
            f"could not connect to a database ({type(exc).__name__})"
        ) from None
    try:
        counts = await run(
            api, serving, day=day, send_mode=args.send, only_user=args.only_user
        )
    except asyncpg.PostgresError as exc:
        # The class name only: a database error's text can quote user ids, topics or place keys.
        raise SystemExit(
            f"topic alerts stopped: database error ({type(exc).__name__})"
        ) from None
    finally:
        await api.close()
        await serving.close()
    line = counts.summary(day, dry_run=not args.send)
    logger.info(line)
    print(line)
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m core_lib.notify.alerts",
        description=(
            "Record topic alerts (confirmed agenda items on followed topics in followed places) and send the daily "
            "alert email to readers who chose daily (#3578). Dry run by default."
        ),
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Only count the matches and the emails (the default)",
    )
    mode.add_argument(
        "--send",
        action="store_true",
        help="Record the matches and send the daily emails",
    )
    parser.add_argument(
        "--day", help="The day (YYYY-MM-DD) the alerts are for; default: today (UTC)"
    )
    parser.add_argument(
        "--only-user",
        type=int,
        default=None,
        metavar="N",
        help="Only this reader (a user id)",
    )
    args = parser.parse_args(argv)
    if args.only_user is not None and args.only_user <= 0:
        parser.error("--only-user must be a positive user id")
    asyncio.run(_main(args))
    return 0


if __name__ == "__main__":
    sys.exit(main())
