"""The weekly place paper email (#3577): ``python -m core_lib.notify.weekly_email --week YYYY-MM-DD``.

Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` ("Jobs", "Never twice", "Privacy").

* **Dry run is the default.** It prints how many readers would get an email and how many places each holds, and
  writes nothing. ``--send`` sends; ``--only-user N`` limits the run to one reader (the owner's own account, for a
  test).
* **Who.** Readers (``API_DATABASE_URL``) with a verified, active sign-in, at least one followed place with
  ``social_follows.notify`` on, and no ``user_email_pref.all_off_at``. Follows made before migration 120 are off and
  never backfilled. The address is read from ``"user".email`` inside the send, never copied or logged.
* **What.** One email per reader with all their places, from the served editions for ``--week``
  (``EDITIONS_DATABASE_URL``; ``core_lib.notify.editions``). No email when every place was quiet that week.
* **Never twice.** The send is claimed by inserting ``email_send (user_id, 'weekly', week Monday)`` in the same
  transaction that sends and records it; the unique key stops a rerun, a retry or a parallel run. A failed send is
  stored as ``failed`` (no address) and retried once on a later run (``attempts``, migration 121).
* **Pace.** Azure's starting limits: ``EMAIL_RATE_PER_MINUTE`` (30) and ``EMAIL_RATE_PER_HOUR`` (100, counted over every
  ``email_send`` row in the last hour). At the hour's limit the run stops; the next run picks up the rest.
* **Logs.** Counts only ("weekly email 2026-12-07: 41 sent, 0 failed"). Never an address, a token, a user id or a
  connection string.

Runs on GitHub Actions (``.github/workflows/weekly-edition.yml``), never on paid compute.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

import asyncpg
from loguru import logger

from core_lib.email import EmailRefused, EmailSettings, Transport, get_transport, send
from core_lib.notify.editions import PlaceWeek, load_place_weeks
from core_lib.notify.weekly_render import build_weekly_email

KIND = "weekly"
MAX_ATTEMPTS = 2  # the first try and one retry
DEFAULT_PER_MINUTE = 30
DEFAULT_PER_HOUR = 100

READERS_SQL = """
SELECT f.follower_id AS user_id, f.target_uid AS jurisdiction_id
FROM social_follows f
JOIN "user" u ON u.user_id = f.follower_id
LEFT JOIN user_email_pref p ON p.user_id = f.follower_id
WHERE f.target_type = 'place' AND f.notify AND f.target_uid IS NOT NULL
  AND u.is_verified IS TRUE AND u.is_active IS NOT FALSE
  AND p.all_off_at IS NULL
  AND ($1::integer IS NULL OR f.follower_id = $1)
ORDER BY f.follower_id, f.target_uid
"""

PRIOR_SQL = "SELECT user_id, status, attempts FROM email_send WHERE kind = $1 AND period_key = $2"

SENT_LAST_HOUR_SQL = (
    "SELECT count(*) FROM email_send WHERE sent_at > now() - interval '1 hour'"
)

CLAIM_SQL = """
INSERT INTO email_send (user_id, kind, period_key, status, attempts)
VALUES ($1, $2, $3, 'failed', 1)
ON CONFLICT (user_id, kind, period_key) DO NOTHING
RETURNING email_send_id
"""

RETRY_SQL = """
UPDATE email_send SET attempts = attempts + 1, sent_at = now()
WHERE user_id = $1 AND kind = $2 AND period_key = $3 AND status = 'failed' AND attempts < $4
RETURNING email_send_id
"""

# Read inside the claim, so a stop that came in during the run takes effect before this send.
STILL_ON_SQL = """
SELECT u.email, array_remove(array_agg(f.target_uid ORDER BY f.target_uid), NULL) AS places
FROM "user" u
LEFT JOIN user_email_pref p ON p.user_id = u.user_id
LEFT JOIN social_follows f ON f.follower_id = u.user_id AND f.target_type = 'place' AND f.notify
WHERE u.user_id = $1 AND u.is_verified IS TRUE AND u.is_active IS NOT FALSE AND p.all_off_at IS NULL
GROUP BY u.email
"""

RECORD_SQL = """
UPDATE email_send SET status = $2, provider_message_id = $3, sent_at = now() WHERE email_send_id = $1
"""


class _Skip(Exception):
    """Abandon one reader's claim (roll it back) without counting a send."""


@dataclass
class RunCounts:
    readers: int = 0  # readers with at least one place's weekly email on
    to_send: int = 0  # readers with news who haven't had this week's email
    quiet: int = 0  # every place quiet that week: no email (Decision 9)
    already: int = 0  # this week's email already sent, or failed twice
    sent: int = 0
    failed: int = 0
    retried: int = 0  # of sent + failed, how many were the one retry
    left: int = (
        0  # not sent because the hour's limit was reached; the next run picks them up
    )
    places_per_email: Counter = field(default_factory=Counter)

    def summary(self, week: date, *, dry_run: bool) -> str:
        places = ", ".join(
            f"{n} {'place' if n == 1 else 'places'}: {k}"
            for n, k in sorted(self.places_per_email.items())
        )
        head = f"weekly email {week.isoformat()}"
        common = f"{self.readers} readers with it on, {self.quiet} quiet, {self.already} already done"
        if dry_run:
            return f"{head} (dry run, nothing sent or written): {self.to_send} would get an email ({places or 'none'}); {common}"
        line = (
            f"{head}: {self.sent} sent, {self.failed} failed ({self.retried} retries), {self.left} left for the next "
            f"run; {common}; places per email: {places or 'none'}"
        )
        if self.left or (self.failed and self.failed > self.retried):
            # Retries and the rest only go when the job runs again for this same week.
            line += f". Run again with --week {week.isoformat()} to send the rest and retry the failed once"
        return line


@dataclass(frozen=True)
class Pace:
    per_minute: int = DEFAULT_PER_MINUTE
    per_hour: int = DEFAULT_PER_HOUR

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Pace:
        env = os.environ if env is None else env

        def number(name: str, default: int) -> int:
            raw = (env.get(name) or "").strip()
            if not raw:
                return default
            try:
                value = int(raw)
            except ValueError:
                raise SystemExit(f"{name} must be a whole number") from None
            if value < 1:
                raise SystemExit(f"{name} must be at least 1")
            return value

        return cls(
            per_minute=number("EMAIL_RATE_PER_MINUTE", DEFAULT_PER_MINUTE),
            per_hour=number("EMAIL_RATE_PER_HOUR", DEFAULT_PER_HOUR),
        )

    @property
    def gap_seconds(self) -> float:
        return 60.0 / self.per_minute


def week_monday(value: date) -> date:
    return value - timedelta(days=value.weekday())


def last_full_week(today: date) -> date:
    """The Monday of the last week that has ended (Monday to Sunday)."""
    return week_monday(today) - timedelta(days=7)


async def _readers(api: Any, only_user: int | None) -> dict[int, list[str]]:
    readers: dict[int, list[str]] = {}
    for row in await api.fetch(READERS_SQL, only_user):
        readers.setdefault(row["user_id"], []).append(row["jurisdiction_id"])
    return readers


async def run(
    api: Any,
    editions: Any,
    *,
    week: date,
    send_mode: bool = False,
    only_user: int | None = None,
    today: date | None = None,
    settings: EmailSettings | None = None,
    transport: Transport | None = None,
    pace: Pace | None = None,
    sleep: Callable[[float], Any] = time.sleep,
) -> RunCounts:
    """One run for ``week`` (a Monday). ``api`` and ``editions`` are asyncpg connections."""
    if week.weekday() != 0:
        raise ValueError("week must be a Monday")
    today = today or datetime.now(UTC).date()
    pace = pace or Pace.from_env()
    counts = RunCounts()

    readers = await _readers(api, only_user)
    counts.readers = len(readers)
    all_places = sorted({jid for jids in readers.values() for jid in jids})
    weeks = await load_place_weeks(editions, all_places, week, today=today)
    prior = {
        r["user_id"]: (r["status"], r["attempts"])
        for r in await api.fetch(PRIOR_SQL, KIND, week)
    }

    queue: list[tuple[int, bool]] = []  # (user_id, is_retry)
    for user_id in sorted(readers):
        places = [weeks[j] for j in readers[user_id] if j in weeks]
        if not any(p.has_news for p in places):
            counts.quiet += 1
            continue
        status, attempts = prior.get(user_id, (None, 0))
        if status == "sent" or (status == "failed" and attempts >= MAX_ATTEMPTS):
            counts.already += 1
            continue
        counts.to_send += 1
        queue.append((user_id, status == "failed"))
        if not send_mode:
            counts.places_per_email[len(places)] += 1

    if not send_mode:
        return counts

    settings = settings or EmailSettings.from_env()
    secret = settings.require_token_secret()
    site = settings.require_public_site_url()
    if not (settings.sender_address and settings.reply_to_header):
        raise EmailRefused(
            "email not built, missing: From or Reply-To (EMAIL_FROM, EMAIL_REPLY_TO)"
        )
    if not settings.postal_address:
        raise EmailRefused(
            "email not built, missing: postal address (EMAIL_POSTAL_ADDRESS)"
        )
    transport = transport or get_transport(settings)

    budget = pace.per_hour - int(await api.fetchval(SENT_LAST_HOUR_SQL) or 0)
    first = True
    for user_id, is_retry in queue:
        if budget <= 0:
            counts.left += 1
            continue
        if not first:
            sleep(pace.gap_seconds)
        outcome = await _send_one(
            api,
            user_id,
            is_retry,
            week=week,
            weeks=weeks,
            site=site,
            secret=secret,
            settings=settings,
            transport=transport,
        )
        if outcome is None:
            counts.already += 1
            continue
        first = False
        budget -= 1
        ok, n_places = outcome
        counts.retried += int(is_retry)
        if ok:
            counts.sent += 1
            counts.places_per_email[n_places] += 1
        else:
            counts.failed += 1
    if counts.left:
        logger.warning(
            "weekly email: the hour's sending limit was reached; {} readers left for the next run",
            counts.left,
        )
    return counts


async def _send_one(
    api: Any,
    user_id: int,
    is_retry: bool,
    *,
    week: date,
    weeks: dict[str, PlaceWeek],
    site: str,
    secret: str,
    settings: EmailSettings,
    transport: Transport,
) -> tuple[bool, int] | None:
    """Claim, send and record one reader's email in one transaction. None when there was nothing to send after all
    (another run claimed it, or the reader stopped it during this run)."""
    try:
        async with api.transaction():
            if is_retry:
                send_id = await api.fetchval(
                    RETRY_SQL, user_id, KIND, week, MAX_ATTEMPTS
                )
            else:
                send_id = await api.fetchval(CLAIM_SQL, user_id, KIND, week)
            if send_id is None:
                raise _Skip
            row = await api.fetchrow(STILL_ON_SQL, user_id)
            places = [weeks[j] for j in (row["places"] if row else []) if j in weeks]
            if row is None or not any(p.has_news for p in places):
                raise _Skip
            try:
                message = build_weekly_email(
                    to=row["email"] or "",
                    user_id=user_id,
                    places=places,
                    week=week,
                    site=site,
                    secret=secret,
                )
                result = send(message, settings=settings, transport=transport)
                ok, provider_id = result.ok, result.provider_message_id
            except EmailRefused:
                # The sender settings were checked at the start, so this is this reader's message (most likely a
                # malformed address on the account): stored as failed, with no address, and nothing about it logged.
                logger.warning("weekly email: one message refused by the builder")
                ok, provider_id = False, None
            await api.execute(
                RECORD_SQL,
                send_id,
                "sent" if ok else "failed",
                provider_id if ok else None,
            )
            return ok, len(places)
    except _Skip:
        return None
    except asyncpg.PostgresError as exc:
        # For example the account was deleted during the run (the claim's foreign key). The class name only: the
        # error's text quotes the user id. Rolled back; the reader is not counted as sent.
        logger.warning(
            "weekly email: one claim failed in the database ({})", type(exc).__name__
        )
        return None


# ---------------------------------------------------------------------------------------------------------- CLI


def _dsn(name: str) -> str:
    """A database URL from the environment, in the form asyncpg takes. The value is never printed."""
    url = (os.environ.get(name) or "").strip()
    if not url:
        raise SystemExit(f"{name} is not set")
    scheme, sep, rest = url.partition("://")
    if not sep or not scheme.startswith(("postgres", "postgresql")):
        raise SystemExit(f"{name} must be a postgresql:// URL")
    return f"postgresql://{rest}"


def _parse_week(text: str | None, today: date) -> date:
    if not text:
        return last_full_week(today)
    try:
        value = date.fromisoformat(text)
    except ValueError:
        raise SystemExit("--week must be a date, YYYY-MM-DD") from None
    if value.weekday() != 0:
        raise SystemExit(
            f"--week must be a Monday (the edition's week start); {text} is not"
        )
    return value


async def _main(args: argparse.Namespace) -> RunCounts:
    api_dsn, editions_dsn = _dsn("API_DATABASE_URL"), _dsn("EDITIONS_DATABASE_URL")
    week = _parse_week(args.week, datetime.now(UTC).date())
    try:
        api = await asyncpg.connect(api_dsn)
        editions = await asyncpg.connect(editions_dsn)
    except (OSError, asyncpg.PostgresError) as exc:
        # The class name only: a connection error can quote the host or the user.
        raise SystemExit(
            f"could not connect to a database ({type(exc).__name__})"
        ) from None
    try:
        counts = await run(
            api, editions, week=week, send_mode=args.send, only_user=args.only_user
        )
    except asyncpg.PostgresError as exc:
        # The class name only: a database error's text can quote user ids or place keys.
        raise SystemExit(
            f"weekly email stopped: database error ({type(exc).__name__})"
        ) from None
    finally:
        await api.close()
        await editions.close()
    line = counts.summary(week, dry_run=not args.send)
    logger.info(line)
    print(line)
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m core_lib.notify.weekly_email",
        description="Send the weekly place paper email to readers who follow places (#3577). Dry run by default.",
    )
    parser.add_argument(
        "--week",
        help="Monday of the edition's week (YYYY-MM-DD); default: the last full week, Monday to Sunday",
    )
    parser.add_argument(
        "--send",
        action="store_true",
        help="Send the emails. Without it, only count them.",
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
