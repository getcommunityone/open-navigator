"""Text alerts (#3783): ``python -m core_lib.notify.text_alerts [--send] [--only-user N]``.

Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` ("Texts").

* **What a text carries.** One confirmed item, by the email alerts' rule: a ``topic_upcoming`` row whose
  ``match_basis`` is ``agenda_text`` or ``official_notice``, on a topic the reader follows with alerts on, in a place
  they follow, dated today or later (``core_lib.notify.topic_alerts``). The text names the topic, the item's own title,
  the government, the date and the item's link, all copied from the row, then how many more are waiting and "Reply STOP
  to end". It aims at one SMS segment (160 GSM characters): the time, then the title, are shortened or dropped to fit;
  an item whose link alone makes it longer than 3 segments is not texted.
* **Which item.** The soonest match no text has carried (``alert_match.text_send_id`` null, migration 124). The send
  marks it in the same transaction, so a match is texted once; the others wait for the next day's text. The email jobs
  mark ``email_send_id`` on their own, so a match can go out by email and by text.
* **Who.** Readers whose ``user_phone.confirmed_at`` is set, with a verified, active sign-in. Stopping email
  (``user_email_pref.all_off_at``) doesn't stop texts: STOP does, by deleting the ``user_phone`` row. The job records
  the matches of these readers itself (the email job records only the readers email may reach).
* **One a day.** ``text_send (user_id, period_key)`` is the claim, inserted in the transaction that sends. Any row for
  that day, sent or failed, means no text: a failed text is not retried the same day, and its item goes in the next
  day's text.
* **9:00 to 20:00 in the place's time zone.** The zone comes from the item's state (``core_lib.meeting_calendar
  .state_time_zone``: only states wholly in one zone). The day (``period_key``) is the date there. Decision
  (2026-12-16): when the zone is unknown (a state split across zones, or no state), the item is texted only while it is
  9:00 to 20:00 in every zone the place could be in: Eastern and Pacific for the lower 48 (12:00 to 20:00 Eastern),
  Alaska and Hawaii-Aleutian for Alaska. Never early or late for anyone, at the cost of a shorter window. Outside the
  window the item waits for a later run (the job is meant to run hourly).
* **Monthly limit.** ``TEXT_MONTHLY_LIMIT`` counts texts (messages, not segments): ``text_send`` rows with status
  ``sent`` whose day falls in the run's calendar month (UTC). Decision (2026-12-16): messages, because the setting is
  named as the most texts a month and nearly every text is one segment; the segments are stored on each row for the
  bill. Unset means no texts. When the limit is reached the job stops and reports how many readers were left out.
  Readers due a text are taken soonest item first, so the limit cuts the latest ones.
* **Dry run is the default.** It counts the matches it would record and the texts it would send, and writes nothing.
  ``--send`` records and sends; ``--only-user N`` limits the run to one reader.
* **Logs.** Counts only: never a number, a code, a message body, a user id, a topic or a place.

Reads ``API_DATABASE_URL`` (readers, numbers, follows, matches, texts) and ``EDITIONS_DATABASE_URL`` (the serving
database: ``topic_upcoming`` and the topic names). Sends through ``core_lib.sms`` (``TEXT_TRANSPORT``; ``console`` when
unset sends nothing). No test sends a real text.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import asyncpg
from loguru import logger

from core_lib.meeting_calendar import state_time_zone
from core_lib.notify import topic_alerts
from core_lib.notify.topic_alerts import MatchCounts, alert_item, topic_name
from core_lib.notify.weekly_email import _dsn
from core_lib.sms import (
    MAX_SEGMENTS,
    OutgoingText,
    TextConfigError,
    TextRefused,
    TextSettings,
    Transport,
    get_transport,
    segment_count,
    send,
)

#: Local hours a text may go out: from 9:00 up to (not including) 20:00.
FIRST_HOUR = 9
LAST_HOUR = 20
#: Zones checked when the place's own zone is unknown (see the module docstring).
UNKNOWN_ZONES: tuple[str, ...] = ("America/New_York", "America/Los_Angeles")
ALASKA_ZONES: tuple[str, ...] = ("America/Anchorage", "America/Adak")
#: The one-segment target; a longer text is allowed up to ``core_lib.sms.MAX_SEGMENTS`` only when the link needs it.
SEGMENT_CHARS = 160
PREFIX = "CommunityOne Navigator"
STOP_LINE = "Reply STOP to end"
#: Seconds between two sends, under Twilio's per-number rate.
SEND_GAP_SECONDS = 1.0

# ---------------------------------------------------------------------------------------------------------- SQL

# Each (reader with a confirmed number, topic with alerts on, followed place).
WANTS_SQL = """
SELECT t.follower_id AS user_id, t.target_uid AS topic_slug, p.target_uid AS jurisdiction_id
FROM social_follows t
JOIN social_follows p
  ON p.follower_id = t.follower_id AND p.target_type = 'place' AND p.target_uid IS NOT NULL
JOIN "user" u ON u.user_id = t.follower_id
JOIN user_phone ph ON ph.user_id = t.follower_id AND ph.confirmed_at IS NOT NULL
WHERE t.target_type = 'topic' AND t.notify AND t.target_uid IS NOT NULL
  AND u.is_verified IS TRUE AND u.is_active IS NOT FALSE
  AND ($1::integer IS NULL OR t.follower_id = $1)
"""

# Matches no text has carried yet, dated on or after $1, whose topic alert and place follow are still on.
PENDING_SQL = """
SELECT m.alert_match_id, m.user_id, m.topic_slug, m.topic_upcoming_id
FROM alert_match m
JOIN "user" u ON u.user_id = m.user_id
JOIN user_phone ph ON ph.user_id = m.user_id AND ph.confirmed_at IS NOT NULL
WHERE m.text_send_id IS NULL AND m.item_date >= $1
  AND u.is_verified IS TRUE AND u.is_active IS NOT FALSE
  AND EXISTS (SELECT 1 FROM social_follows t WHERE t.follower_id = m.user_id AND t.target_type = 'topic'
              AND t.target_uid = m.topic_slug AND t.notify)
  AND EXISTS (SELECT 1 FROM social_follows p WHERE p.follower_id = m.user_id AND p.target_type = 'place'
              AND p.target_uid = m.jurisdiction_id)
  AND ($2::integer IS NULL OR m.user_id = $2)
ORDER BY m.user_id, m.item_date, m.alert_match_id
"""

PRIOR_SQL = (
    "SELECT user_id, period_key, status FROM text_send "
    "WHERE user_id = ANY($1::integer[]) AND period_key BETWEEN $2 AND $3"
)

MONTH_SENT_SQL = "SELECT count(*) FROM text_send WHERE status = 'sent' AND period_key >= $1 AND period_key < $2"

CLAIM_SQL = """
INSERT INTO text_send (user_id, period_key, status)
VALUES ($1, $2, 'failed')
ON CONFLICT (user_id, period_key) DO NOTHING
RETURNING text_send_id
"""

# Read inside the claim: the number is still there and confirmed (a STOP during the run deleted it), and the sign-in
# is still verified and active. The row is locked until the send is recorded.
PHONE_SQL = """
SELECT ph.phone_e164
FROM user_phone ph
JOIN "user" u ON u.user_id = ph.user_id
WHERE ph.user_id = $1 AND ph.confirmed_at IS NOT NULL AND u.is_verified IS TRUE AND u.is_active IS NOT FALSE
FOR UPDATE OF ph
"""

# The match is still untexted (another run may have carried it); locked until the send is recorded.
CLAIM_MATCH_SQL = "SELECT alert_match_id FROM alert_match WHERE alert_match_id = $1 AND text_send_id IS NULL FOR UPDATE"

RECORD_SQL = (
    "UPDATE text_send SET status = $2, segments = $3, provider_message_id = $4, sent_at = now() "
    "WHERE text_send_id = $1"
)

ATTACH_SQL = "UPDATE alert_match SET text_send_id = $1 WHERE alert_match_id = $2 AND text_send_id IS NULL"

# ---------------------------------------------------------------------------------------------------------- shapes


@dataclass(frozen=True)
class Candidate:
    """One pending match, with what the text needs and the zone that decides when it may go out."""

    match_id: int  # 0 in a dry run, for a match not recorded yet
    topic: str
    item: topic_alerts.AlertItem
    zones: tuple[str, ...]


@dataclass(frozen=True)
class Planned:
    """The text one reader is due this run: one item, the day it counts against, and how many others wait."""

    user_id: int
    candidate: Candidate
    period: date
    more: int
    body: str


@dataclass
class TextRunCounts:
    readers: int = (
        0  # readers with a confirmed number and a confirmed item no text has carried
    )
    outside_hours: int = 0  # none of their items' places is between 9:00 and 20:00 now
    already: int = 0  # today's text already sent (or failed) for them
    too_long: int = 0  # every item they could get now has a link too long for a text
    to_send: int = 0  # due a text this run, before the monthly limit
    sent: int = 0
    failed: int = 0
    left_out: int = 0  # not sent because the monthly limit was reached (or is unset)
    segments: int = 0  # segments of the texts sent (or that would be sent)
    limit: int | None = None
    sent_this_month: int = 0
    matches: MatchCounts | None = None

    def summary(self, now: datetime, *, dry_run: bool) -> str:
        head = f"text alerts {now.astimezone(UTC):%Y-%m-%d %H:%M} UTC"
        limit = (
            "TEXT_MONTHLY_LIMIT unset, so no texts"
            if self.limit is None
            else f"{self.sent_this_month} of {self.limit} sent this month before the run"
        )
        common = (
            f"{self.readers} readers with something new, {self.already} already texted today, "
            f"{self.outside_hours} outside 9:00-20:00, {self.too_long} with only links too long; {limit}"
        )
        if dry_run:
            line = (
                f"{head} (dry run, nothing sent or written): {self.to_send - self.left_out} would get a text "
                f"({self.segments} segments), {self.left_out} left out by the monthly limit; {common}"
            )
        else:
            line = (
                f"{head}: {self.sent} sent ({self.segments} segments), {self.failed} failed, "
                f"{self.left_out} left out by the monthly limit; {common}"
            )
        if self.matches is not None:
            line += f". {self.matches.line(dry_run=dry_run)}"
        return line


@dataclass
class _Found:
    by_user: dict[int, list[Candidate]] = field(default_factory=dict)
    counts: MatchCounts = field(default_factory=MatchCounts)


# ---------------------------------------------------------------------------------------------------------- time


def place_zones(state_code: str | None) -> tuple[str, ...]:
    """The zones a place could be in: its state's one zone, Alaska's two, else Eastern and Pacific (lower 48)."""
    zone = state_time_zone(state_code)
    if zone:
        return (zone,)
    if (state_code or "").strip().upper() == "AK":
        return ALASKA_ZONES
    return UNKNOWN_ZONES


def in_window(now: datetime, zones: tuple[str, ...]) -> bool:
    """True when it is 9:00 to 20:00 in every one of ``zones``."""
    return all(
        FIRST_HOUR <= now.astimezone(ZoneInfo(z)).hour < LAST_HOUR for z in zones
    )


def local_day(now: datetime, zones: tuple[str, ...]) -> date:
    """The day a text counts against: the date in the place's zone (the westernmost, when it could be in several; inside
    the window they share a date)."""
    return min(now.astimezone(ZoneInfo(z)).date() for z in zones)


# ---------------------------------------------------------------------------------------------------------- the text

_PUNCT = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "“": '"',
        "”": '"',
        "–": "-",
        "—": "-",
        "…": "...",
        " ": " ",
    }
)
_PLAIN = re.compile(r"[^A-Za-z0-9 .,:;!?'\"()&/+#%@$*=-]")
_SPACE = re.compile(r"\s+")


def plain(text: str) -> str:
    """Plain GSM-safe words: curly quotes and dashes straightened, accents dropped, anything else removed, so one
    character never turns the whole text into a 70-character UCS-2 segment."""
    t = unicodedata.normalize("NFKD", (text or "").translate(_PUNCT))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return _SPACE.sub(" ", _PLAIN.sub("", t)).strip()


def _day_text(d: date) -> str:
    return f"{d:%b} {d.day}"


def _shorten(text: str, room: int) -> str:
    if len(text) <= room:
        return text
    cut = text[: max(room - 3, 0)].rstrip(" ,.;:-")
    return f"{cut}..." if cut else ""


def compose_text(topic: str, item: topic_alerts.AlertItem, more: int) -> str | None:
    """The text for one item, aiming at one segment; None when even the shortest form is over ``MAX_SEGMENTS``.

    ``CommunityOne Navigator, Data centers: Regular meeting, Testville, AL, Dec 16 6:00 PM. https://... +2 more. Reply STOP to
    end``. Every word is copied from the item's row or the topic's name; the link is never changed."""
    topic_words = plain(topic) or "your topic"
    where = plain(item.where)
    when = _day_text(item.item_date)
    clock = plain(item.time or "")
    title = plain(item.title)
    tail = f" +{more} more." if more else ""

    def build(title_part: str, with_time: bool) -> str:
        bits = [
            b
            for b in (
                title_part,
                where,
                f"{when} {clock}" if with_time and clock else when,
            )
            if b
        ]
        return (
            f"{PREFIX}, {topic_words}: {', '.join(bits)}. {item.url}{tail} {STOP_LINE}"
        )

    for body in (build(title, True), build(title, False)):
        if segment_count(body) == 1:
            return body
    room = len(title) - (len(build(title, False)) - SEGMENT_CHARS)
    body = build(_shorten(title, room) if room >= 12 else "", False)
    if segment_count(body) > 1:
        body = build(
            "", False
        )  # the link is long: the item's place, date and link still say what it is
    return body if segment_count(body) <= MAX_SEGMENTS else None


# ---------------------------------------------------------------------------------------------------------- steps


def floor_day(now: datetime) -> date:
    """The earliest calendar date anywhere in the US and its territories (UTC-11 and later): items dated before it
    have passed everywhere. The exact local day is checked per item."""
    return (now.astimezone(UTC) - timedelta(hours=12)).date()


async def find(
    api: Any, serving: Any, *, now: datetime, only_user: int | None, record: bool
) -> _Found:
    """Record (or, in a dry run, only count) the new matches of readers with a confirmed number, then each reader's
    untexted matches, soonest first, still dated today or later where the item is."""
    floor = floor_day(now)
    counts, new = await topic_alerts.match(
        api,
        serving,
        today=floor,
        only_user=only_user,
        record=record,
        wants_sql=WANTS_SQL,
    )
    rows = [
        (r["user_id"], r["alert_match_id"], r["topic_slug"], r["topic_upcoming_id"])
        for r in await api.fetch(PENDING_SQL, floor, only_user)
    ]
    if not record:
        rows += [
            (m[0], 0, m[1], m[2]) for m in new
        ]  # a dry run wrote nothing: as if recorded
    details = await topic_alerts.load_details(serving, (r[3] for r in rows))
    names = await topic_alerts.load_names(serving, (r[2] for r in rows))
    out = _Found(counts=counts)
    for user_id, match_id, slug, upcoming_id in rows:
        row = details.get(upcoming_id)
        if row is None:
            continue
        item = alert_item(match_id, row)
        if item is None:
            continue
        zones = place_zones(row["state_code"])
        if item.item_date < local_day(now, zones):
            continue  # already past where the item is
        out.by_user.setdefault(user_id, []).append(
            Candidate(
                match_id=match_id, topic=topic_name(slug, names), item=item, zones=zones
            )
        )
    for cands in out.by_user.values():
        cands.sort(
            key=lambda c: (
                c.item.item_date,
                c.item.where,
                c.item.title,
                c.item.topic_upcoming_id,
            )
        )
    return out


def plan(
    found: _Found,
    prior: dict[tuple[int, date], str],
    *,
    now: datetime,
    counts: TextRunCounts,
) -> list[Planned]:
    """Each reader's text this run, soonest item first, or why there is none (counted)."""
    planned: list[Planned] = []
    for user_id in sorted(found.by_user):
        cands = found.by_user[user_id]
        open_now = [c for c in cands if in_window(now, c.zones)]
        if not open_now:
            counts.outside_hours += 1
            continue
        if any((user_id, local_day(now, c.zones)) in prior for c in open_now):
            counts.already += 1
            continue
        chosen = None
        for c in open_now:
            body = compose_text(c.topic, c.item, len(cands) - 1)
            if body is not None:
                chosen = Planned(
                    user_id, c, local_day(now, c.zones), len(cands) - 1, body
                )
                break
        if chosen is None:
            counts.too_long += 1
            continue
        planned.append(chosen)
    planned.sort(key=lambda p: (p.candidate.item.item_date, p.user_id))
    return planned


async def run(
    api: Any,
    serving: Any,
    *,
    now: datetime | None = None,
    send_mode: bool = False,
    only_user: int | None = None,
    settings: TextSettings | None = None,
    transport: Transport | None = None,
    sleep: Callable[[float], Any] = time.sleep,
) -> TextRunCounts:
    """Match, then text each reader who is due one. ``api`` and ``serving`` are asyncpg connections. A dry run writes
    nothing and sends nothing."""
    now = (now or datetime.now(UTC)).astimezone(UTC)
    settings = settings or TextSettings.from_env()
    counts = TextRunCounts(limit=settings.monthly_limit)
    found = await find(api, serving, now=now, only_user=only_user, record=send_mode)
    counts.matches = found.counts
    counts.readers = len(found.by_user)

    users = sorted(found.by_user)
    floor = floor_day(now)
    prior = {
        (r["user_id"], r["period_key"]): r["status"]
        for r in (
            await api.fetch(PRIOR_SQL, users, floor, floor + timedelta(days=2))
            if users
            else []
        )
    }
    planned = plan(found, prior, now=now, counts=counts)
    counts.to_send = len(planned)

    month_start = now.date().replace(day=1)
    next_month = (month_start + timedelta(days=32)).replace(day=1)
    counts.sent_this_month = int(
        await api.fetchval(MONTH_SENT_SQL, month_start, next_month) or 0
    )
    budget = (
        0
        if settings.monthly_limit is None
        else max(settings.monthly_limit - counts.sent_this_month, 0)
    )

    if not send_mode:
        for p in planned:
            if budget <= 0:
                counts.left_out += 1
                continue
            budget -= 1
            counts.segments += segment_count(p.body)
        _warn_left_out(counts)
        return counts

    if planned and budget > 0:
        transport = transport or get_transport(settings)
    first = True
    for p in planned:
        if budget <= 0:
            counts.left_out += 1
            continue
        if not first:
            sleep(SEND_GAP_SECONDS)
        outcome = await claim_and_send(api, p, settings=settings, transport=transport)
        if outcome is None:
            counts.already += 1
            continue
        first = False
        ok, segments = outcome
        if ok:
            counts.sent += 1
            counts.segments += segments
            budget -= 1
        else:
            counts.failed += 1
    _warn_left_out(counts)
    return counts


def _warn_left_out(counts: TextRunCounts) -> None:
    if counts.left_out:
        why = (
            "TEXT_MONTHLY_LIMIT is unset"
            if counts.limit is None
            else "the monthly text limit was reached"
        )
        logger.warning("text alerts: {}; {} readers left out", why, counts.left_out)


class _Skip(Exception):
    pass


async def claim_and_send(
    api: Any, p: Planned, *, settings: TextSettings, transport: Transport | None
) -> tuple[bool, int] | None:
    """Claim the day, send and record one reader's text in one transaction, and mark the match it carried. None when
    there was nothing to send after all (another run claimed the day or the match, or the reader stopped texts)."""
    try:
        async with api.transaction():
            send_id = await api.fetchval(CLAIM_SQL, p.user_id, p.period)
            if send_id is None:
                raise _Skip
            phone = await api.fetchval(PHONE_SQL, p.user_id)
            if not phone:
                raise _Skip
            if await api.fetchval(CLAIM_MATCH_SQL, p.candidate.match_id) is None:
                raise _Skip
            try:
                result = send(
                    OutgoingText(to=phone, body=p.body),
                    settings=settings,
                    transport=transport,
                )
                ok, segments, provider_id = (
                    result.ok,
                    result.segments,
                    result.provider_message_id,
                )
            except TextRefused:
                # The body was checked when planned, so this is the stored number: recorded as failed, nothing logged
                # about it.
                logger.warning("text alerts: one text refused by the builder")
                ok, segments, provider_id = False, segment_count(p.body), None
            await api.execute(
                RECORD_SQL,
                send_id,
                "sent" if ok else "failed",
                segments,
                provider_id if ok else None,
            )
            if ok:
                # A failed text leaves its match unmarked, so the next day's text carries it.
                await api.execute(ATTACH_SQL, send_id, p.candidate.match_id)
            return ok, segments
    except _Skip:
        return None
    except asyncpg.PostgresError as exc:
        # For example the account was deleted during the run. The class name only: the error's text can quote ids.
        logger.warning(
            "text alerts: one claim failed in the database ({})", type(exc).__name__
        )
        return None


# ---------------------------------------------------------------------------------------------------------- CLI


async def _main(args: argparse.Namespace) -> TextRunCounts:
    try:
        settings = TextSettings.from_env()
    except TextConfigError as exc:
        raise SystemExit(f"text alerts not run: {exc}") from None
    api_dsn, serving_dsn = _dsn("API_DATABASE_URL"), _dsn("EDITIONS_DATABASE_URL")
    now = datetime.now(UTC)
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
            api,
            serving,
            now=now,
            send_mode=args.send,
            only_user=args.only_user,
            settings=settings,
        )
    except TextConfigError as exc:
        raise SystemExit(f"text alerts stopped: {exc}") from None
    except asyncpg.PostgresError as exc:
        # The class name only: a database error's text can quote user ids, topics or place keys.
        raise SystemExit(
            f"text alerts stopped: database error ({type(exc).__name__})"
        ) from None
    finally:
        await api.close()
        await serving.close()
    line = counts.summary(now, dry_run=not args.send)
    logger.info(line)
    print(line)
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m core_lib.notify.text_alerts",
        description=(
            "Text readers with a confirmed number one confirmed agenda item on a topic they follow in a place they "
            "follow: at most one text a day, 9:00 to 20:00 where the place is, within TEXT_MONTHLY_LIMIT (#3783). "
            "Dry run by default."
        ),
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Only count the matches and the texts (the default)",
    )
    mode.add_argument(
        "--send", action="store_true", help="Record the matches and send the texts"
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
