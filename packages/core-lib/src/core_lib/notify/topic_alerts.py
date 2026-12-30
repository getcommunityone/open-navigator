"""Topic alerts (#3578): which confirmed agenda items match a reader's followed topics in the places they follow.

Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` (Decisions 5, 6 and 8; "As built (#3578)").

* **What alerts.** A row of the serving database's ``public.topic_upcoming`` whose ``match_basis`` is ``agenda_text``
  (the posted agenda names the topic) or ``official_notice`` (a verified official hearing notice), dated today or
  later, for a topic the reader follows with alerts on (``social_follows.notify``), in a place the reader follows.
  ``place_discussed_before`` (a guess from an earlier meeting) and ``hosted_by_org`` (someone else's event) never
  alert. Any place follow counts, whether or not that place's weekly email is on: the reader asked for the topic there.
* **Who.** Readers with a verified, active sign-in who have not stopped all email (``user_email_pref.all_off_at``).
* **Recording.** ``match`` adds one ``alert_match`` row per reader and item; the unique key ``(user_id,
  topic_upcoming_id)`` keeps a rerun, or the weekly and daily jobs both matching, from adding a second. A dry run
  counts the new matches and writes nothing.
* **Sending.** ``pending`` reads the matches no email has carried yet (``email_send_id`` null), still dated today or
  later, whose topic alert and place follow are still on, for readers who chose that frequency (``weekly``, in the
  Monday email; ``daily``, an email of their own). The job that sends them sets ``email_send_id`` in the same
  transaction as the send, so a match goes out once.
* **Nothing new is written.** Each alert line is the item's own title (else its board, else what the link is), the
  government, the date and the link, all copied from the ``topic_upcoming`` row; the title goes through the site's privacy
  filter first (#5551). No matched passage, no AI text.

The readers, follows and matches live in the API database (``API_DATABASE_URL``); ``topic_upcoming`` and topic names
live in the serving database (``EDITIONS_DATABASE_URL``, the same database the editions are read from). Logs hold counts
only: never an address, a user id, a topic or a place.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import asyncpg
from loguru import logger

from core_lib.privacy import is_school_board
from core_lib.privacy.home_area import address_in_words
from core_lib.privacy.served import NO_OFFICIALS, Officials, load_officials, redact_text

#: The match bases that alert (Decision 6). Everything else is a guess or someone else's event.
ALERT_BASES: tuple[str, ...] = ("agenda_text", "official_notice")
FREQUENCIES: tuple[str, ...] = ("weekly", "daily")
#: Lines one topic gets in an email; the rest are counted ("And N more on [topic]") and wait for the next email.
MAX_ITEMS = 5

# ---------------------------------------------------------------------------------------------------------- API DB

# Each (reader, topic with alerts on, followed place).
WANTS_SQL = """
SELECT t.follower_id AS user_id, t.target_uid AS topic_slug, p.target_uid AS jurisdiction_id
FROM social_follows t
JOIN social_follows p
  ON p.follower_id = t.follower_id AND p.target_type = 'place' AND p.target_uid IS NOT NULL
JOIN "user" u ON u.user_id = t.follower_id
LEFT JOIN user_email_pref pref ON pref.user_id = t.follower_id
WHERE t.target_type = 'topic' AND t.notify AND t.target_uid IS NOT NULL
  AND u.is_verified IS TRUE AND u.is_active IS NOT FALSE
  AND pref.all_off_at IS NULL
  AND ($1::integer IS NULL OR t.follower_id = $1)
"""

KNOWN_SQL = "SELECT user_id, topic_upcoming_id FROM alert_match WHERE user_id = ANY($1::integer[])"

# The join on "user" drops a reader whose account was deleted since WANTS_SQL read it, so the batch never fails on the
# foreign key.
RECORD_SQL = """
INSERT INTO alert_match (user_id, topic_slug, topic_upcoming_id, jurisdiction_id, item_date)
SELECT m.user_id, m.topic_slug, m.topic_upcoming_id, m.jurisdiction_id, m.item_date
FROM unnest($1::integer[], $2::text[], $3::text[], $4::text[], $5::date[])
     AS m (user_id, topic_slug, topic_upcoming_id, jurisdiction_id, item_date)
JOIN "user" u ON u.user_id = m.user_id
ON CONFLICT (user_id, topic_upcoming_id) DO NOTHING
"""

_PENDING_FROM = """
FROM alert_match m
JOIN "user" u ON u.user_id = m.user_id
LEFT JOIN user_email_pref pref ON pref.user_id = m.user_id
WHERE m.email_send_id IS NULL AND m.item_date >= $1
  AND u.is_verified IS TRUE AND u.is_active IS NOT FALSE AND pref.all_off_at IS NULL
  AND coalesce(pref.alert_frequency, 'weekly') = $2
  AND EXISTS (SELECT 1 FROM social_follows t WHERE t.follower_id = m.user_id AND t.target_type = 'topic'
              AND t.target_uid = m.topic_slug AND t.notify)
  AND EXISTS (SELECT 1 FROM social_follows p WHERE p.follower_id = m.user_id AND p.target_type = 'place'
              AND p.target_uid = m.jurisdiction_id)
"""

# Matches no email has carried yet, for every reader who chose the frequency ($2), or one reader ($3).
PENDING_SQL = (
    "SELECT m.alert_match_id, m.user_id, m.topic_slug, m.topic_upcoming_id"
    + _PENDING_FROM
    + "AND ($3::integer IS NULL OR m.user_id = $3)\nORDER BY m.user_id, m.item_date, m.alert_match_id"
)

# The same for one reader, inside the send's transaction: the rows are locked until the send is recorded, so a second
# job can't put them in another email meanwhile, and a stop that came in during the run is seen here.
CLAIM_PENDING_SQL = (
    "SELECT m.alert_match_id, m.user_id, m.topic_slug, m.topic_upcoming_id"
    + _PENDING_FROM
    + "AND m.user_id = $3\nORDER BY m.item_date, m.alert_match_id\nFOR UPDATE OF m"
)

ATTACH_SQL = (
    "UPDATE alert_match SET email_send_id = $1 "
    "WHERE alert_match_id = ANY($2::bigint[]) AND email_send_id IS NULL"
)

# ---------------------------------------------------------------------------------------------------------- serving DB

ITEMS_FOR_SQL = """
SELECT topic_upcoming_id, topic_slug, jurisdiction_id, item_date
FROM topic_upcoming
WHERE topic_slug = ANY($1::text[]) AND jurisdiction_id = ANY($2::text[])
  AND match_basis = ANY($3::text[]) AND item_date >= $4
"""

# The basis is checked again: an item the mart now holds only as a guess no longer alerts. The mart leaves
# jurisdiction_name empty on agenda_text rows, so the government's name comes from the served jurisdictions table (the
# one the editions read) when the row has none.
DETAILS_SQL = """
SELECT u.topic_upcoming_id, u.topic_slug, u.kind, u.item_date, u.item_time, u.jurisdiction_id,
       coalesce(nullif(btrim(u.jurisdiction_name), ''), j.name) AS jurisdiction_name, u.state_code,
       u.body_name, u.title, u.source_url, u.source_label, u.tentative
FROM topic_upcoming u
LEFT JOIN LATERAL (
    SELECT coalesce(display_name, name) AS name FROM jurisdictions
    WHERE jurisdiction_id = u.jurisdiction_id ORDER BY display_name NULLS LAST, name LIMIT 1
) j ON true
WHERE u.topic_upcoming_id = ANY($1::text[]) AND u.match_basis = ANY($2::text[])
"""

# The same without the names, for a serving database that has no jurisdictions table.
DETAILS_PLAIN_SQL = """
SELECT topic_upcoming_id, topic_slug, kind, item_date, item_time, jurisdiction_id, jurisdiction_name, state_code,
       body_name, title, source_url, source_label, tentative
FROM topic_upcoming
WHERE topic_upcoming_id = ANY($1::text[]) AND match_basis = ANY($2::text[])
"""

# Curated topics only, as the mart and the follow keys are (curated_topics.csv query_id).
TOPIC_NAMES_SQL = (
    "SELECT DISTINCT ON (query_id) query_id, name FROM civicsearch_topic "
    "WHERE query_id = ANY($1::text[]) AND source = 'curated' ORDER BY query_id, topic_id"
)


# ---------------------------------------------------------------------------------------------------------- shapes


@dataclass(frozen=True)
class AlertItem:
    """One confirmed agenda item, as the email shows it: every field copied from its ``topic_upcoming`` row."""

    match_id: int  # alert_match_id; 0 in a dry run, for a match not recorded yet
    topic_upcoming_id: str
    item_date: date
    title: str
    url: str
    where: str  # "Testville, AL"
    body: str | None = (
        None  # the board, when the source names it and it isn't already the title
    )
    time: str | None = None
    tentative: bool = False


@dataclass(frozen=True)
class TopicAlerts:
    """One followed topic's alerts in one email."""

    slug: str
    name: str
    items: tuple[AlertItem, ...]

    @property
    def shown(self) -> tuple[AlertItem, ...]:
        """The items an email lists, soonest first; the rest are counted ("And N more") and wait for the next email."""
        return self.items[:MAX_ITEMS]

    @property
    def match_ids(self) -> list[int]:
        """The matches an email carries: only the items it lists."""
        return [i.match_id for i in self.shown if i.match_id]


@dataclass
class MatchCounts:
    readers: int = 0  # readers with a topic alert on and at least one followed place
    found: int = (
        0  # confirmed items in their places on their topics, dated today or later
    )
    new: int = 0  # of those, matches not recorded before (recorded now, or would be in a dry run)
    unavailable: bool = (
        False  # the serving database has no topic_upcoming: no alerts this run
    )

    def line(self, *, dry_run: bool) -> str:
        verb = "would be recorded" if dry_run else "recorded"
        if self.unavailable:
            return "topic alerts: topic_upcoming not found in the serving database; no alerts matched"
        return (
            f"topic alerts: {self.readers} readers with alerts on, {self.found} confirmed items in their places, "
            f"{self.new} new {verb}"
        )


@dataclass
class Gathered:
    """What one run found: each reader's alerts for the frequency asked, and the item details for later claims."""

    by_user: dict[int, list[TopicAlerts]] = field(default_factory=dict)
    details: dict[str, Any] = field(default_factory=dict)  # topic_upcoming_id -> row
    names: dict[str, str] = field(default_factory=dict)  # topic slug -> name
    counts: MatchCounts = field(default_factory=MatchCounts)


# ---------------------------------------------------------------------------------------------------------- helpers

_SPACE = re.compile(r"\s+")


def _one_line(text: Any) -> str:
    return _SPACE.sub(" ", str(text or "")).strip()


def web_link(url: Any) -> str | None:
    """The item's link when it is an http(s) link with nothing that could break out of an attribute; else None."""
    text = str(url or "").strip()
    if not text.startswith(("https://", "http://")) or any(
        c in text for c in ' \r\n<>"'
    ):
        return None
    return text


def topic_name(slug: str, names: dict[str, str]) -> str:
    """The topic's name from the catalog; else its slug with spaces, so an alert never goes out unlabelled."""
    return _one_line(names.get(slug)) or slug.replace("-", " ").strip().capitalize()


def alert_item(match_id: int, row: Any) -> AlertItem | None:
    """The line for one ``topic_upcoming`` row, or None when it has no date or no web link (never filled in)."""
    url = web_link(row["source_url"])
    if url is None or row["item_date"] is None:
        return None
    title = _one_line(row["title"])
    body = _one_line(row["body_name"]) or None
    label = title or body or _one_line(row["source_label"])
    if not label:
        return None
    place = _one_line(row["jurisdiction_name"])
    state = _one_line(row["state_code"])
    where = ", ".join(p for p in (place, state) if p) or state
    return AlertItem(
        match_id=match_id,
        topic_upcoming_id=row["topic_upcoming_id"],
        item_date=row["item_date"],
        title=label,
        url=url,
        where=where,
        body=body if body and body != label else None,
        time=_one_line(row["item_time"]) or None,
        tentative=bool(row["tentative"]),
    )


def assemble(
    matches: Iterable[tuple[int, str, str]],
    details: dict[str, Any],
    names: dict[str, str],
) -> list[TopicAlerts]:
    """Group ``(match_id, topic_slug, topic_upcoming_id)`` into topics, each with its items soonest first. A match whose
    item is no longer served (or no longer confirmed) is left out."""
    by_topic: dict[str, dict[str, AlertItem]] = {}
    for match_id, slug, upcoming_id in matches:
        row = details.get(upcoming_id)
        if row is None:
            continue
        item = alert_item(match_id, row)
        if item is not None:
            by_topic.setdefault(slug, {}).setdefault(upcoming_id, item)
    out = [
        TopicAlerts(
            slug=slug,
            name=topic_name(slug, names),
            items=tuple(
                sorted(
                    items.values(),
                    key=lambda i: (i.item_date, i.where, i.title, i.topic_upcoming_id),
                )
            ),
        )
        for slug, items in by_topic.items()
    ]
    return sorted(out, key=lambda t: (t.name.lower(), t.slug))


def _inserted(status: str) -> int:
    """Rows an ``INSERT`` added, from asyncpg's status line ("INSERT 0 3")."""
    try:
        return int(status.rsplit(" ", 1)[-1])
    except (ValueError, AttributeError):
        return 0


# ---------------------------------------------------------------------------------------------------------- steps


async def match(
    api: Any,
    serving: Any,
    *,
    today: date,
    only_user: int | None = None,
    record: bool = False,
    wants_sql: str = WANTS_SQL,
) -> tuple[MatchCounts, list[tuple[int, str, str, str, date]]]:
    """Find each reader's confirmed items and record the new ones (``record``), or only count them.

    ``wants_sql`` picks the readers: by default those email may reach (``WANTS_SQL``); the text job passes its own
    (readers with a confirmed number, ``core_lib.notify.text_alerts``). It takes the one parameter ``only_user`` and
    returns ``user_id``, ``topic_slug`` and ``jurisdiction_id``.

    Returns the counts and the new matches as ``(user_id, topic_slug, topic_upcoming_id, jurisdiction_id, item_date)``
    (the ones a dry run would record)."""
    counts = MatchCounts()
    wants = await api.fetch(wants_sql, only_user)
    if not wants:
        return counts, []
    places_by_pair: dict[tuple[int, str], set[str]] = {}
    for w in wants:
        places_by_pair.setdefault((w["user_id"], w["topic_slug"]), set()).add(
            w["jurisdiction_id"]
        )
    counts.readers = len({u for u, _t in places_by_pair})
    topics = sorted({t for _u, t in places_by_pair})
    places = sorted({p for ps in places_by_pair.values() for p in ps})
    try:
        items = await serving.fetch(
            ITEMS_FOR_SQL, topics, places, list(ALERT_BASES), today
        )
    except asyncpg.UndefinedTableError:
        logger.warning(
            "topic alerts: topic_upcoming not found in the serving database; no alerts matched"
        )
        counts.unavailable = True
        return counts, []

    by_topic_place: dict[tuple[str, str], list[Any]] = {}
    for it in items:
        by_topic_place.setdefault((it["topic_slug"], it["jurisdiction_id"]), []).append(
            it
        )
    found: dict[tuple[int, str], tuple[int, str, str, str, date]] = {}
    for (user_id, slug), jids in places_by_pair.items():
        for jid in jids:
            for it in by_topic_place.get((slug, jid), []):
                found.setdefault(
                    (user_id, it["topic_upcoming_id"]),
                    (user_id, slug, it["topic_upcoming_id"], jid, it["item_date"]),
                )
    counts.found = len(found)
    users = sorted({u for u, _i in found})
    known = (
        {
            (r["user_id"], r["topic_upcoming_id"])
            for r in await api.fetch(KNOWN_SQL, users)
        }
        if users
        else set()
    )
    new = [m for key, m in sorted(found.items()) if key not in known]
    if record and new:
        status = await api.execute(
            RECORD_SQL,
            [m[0] for m in new],
            [m[1] for m in new],
            [m[2] for m in new],
            [m[3] for m in new],
            [m[4] for m in new],
        )
        counts.new = _inserted(status)
    else:
        counts.new = len(new)
    return counts, new


async def load_details(
    serving: Any, upcoming_ids: Iterable[str], officials: Officials | None = None
) -> dict[str, Any]:
    """Each item's row, its title filtered. ``officials``: the index a caller already holds (the website's API); a job
    that has none leaves it out, and it is read here at most once."""
    ids = sorted(set(upcoming_ids))
    if not ids:
        return {}
    try:
        rows = await serving.fetch(DETAILS_SQL, ids, list(ALERT_BASES))
    except asyncpg.UndefinedTableError:
        try:
            # No jurisdictions table: the rows' own names, and the state code where the mart has none.
            rows = await serving.fetch(DETAILS_PLAIN_SQL, ids, list(ALERT_BASES))
        except asyncpg.UndefinedTableError:
            return {}
    return {r["topic_upcoming_id"]: r for r in await _served_titles(serving, rows, officials)}


async def _served_titles(serving: Any, rows: Iterable[Any], officials: Officials | None = None) -> list[Any]:
    """The rows with each title through the site's privacy filter (#5551): a private name shortened, a home address
    removed, for the email, the text and the bell alike. Officials not passed in are read only when a title would
    change, which is rare."""

    def served(row: Any, officials: Officials) -> str | None:
        place = row["jurisdiction_name"]
        school = is_school_board(place, row["body_name"])
        title = redact_text(row["title"], row["state_code"], place, school, officials=officials)
        return address_in_words(title) if title else title  # an agenda item, not a decision: no area is known

    rows = list(rows)
    if all(served(r, NO_OFFICIALS) == r["title"] for r in rows):
        return rows
    if officials is None:
        officials = NO_OFFICIALS
        try:
            officials = await load_officials(serving)
        except Exception as e:  # noqa: BLE001 - more names are shortened, never fewer
            logger.warning("topic alerts: officials not loaded ({}); every name in a title is shortened", e)
    return [{**dict(r), "title": served(r, officials)} for r in rows]


async def load_names(serving: Any, slugs: Iterable[str]) -> dict[str, str]:
    wanted = sorted(set(slugs))
    if not wanted:
        return {}
    try:
        rows = await serving.fetch(TOPIC_NAMES_SQL, wanted)
    except (asyncpg.UndefinedTableError, asyncpg.UndefinedColumnError):
        return {}  # the alert keeps the slug's words (topic_name)
    return {r["query_id"]: _one_line(r["name"]) for r in rows if _one_line(r["name"])}


async def gather(
    api: Any,
    serving: Any,
    *,
    today: date,
    frequency: str,
    only_user: int | None = None,
    record: bool = False,
) -> Gathered:
    """Match (recording only when ``record``), then each reader's alerts not yet emailed, for readers who chose
    ``frequency``. In a dry run the matches that would be recorded are added in memory, so the counts are what a real
    run would send."""
    if frequency not in FREQUENCIES:
        raise ValueError(f"frequency must be one of {', '.join(FREQUENCIES)}")
    counts, new = await match(
        api, serving, today=today, only_user=only_user, record=record
    )
    rows = [
        (r["user_id"], r["alert_match_id"], r["topic_slug"], r["topic_upcoming_id"])
        for r in await api.fetch(PENDING_SQL, today, frequency, only_user)
    ]
    if not record and new:
        # A dry run wrote nothing: count the new matches of readers who chose this frequency as if recorded.
        users = {m[0] for m in new}
        freq = {
            r["user_id"]: r["alert_frequency"]
            for r in await api.fetch(
                "SELECT user_id, alert_frequency FROM user_email_pref WHERE user_id = ANY($1::integer[])",
                sorted(users),
            )
        }
        rows += [
            (m[0], 0, m[1], m[2]) for m in new if freq.get(m[0], "weekly") == frequency
        ]
    details = await load_details(serving, (r[3] for r in rows))
    names = await load_names(serving, (r[2] for r in rows))
    by_user: dict[int, list[tuple[int, str, str]]] = {}
    for user_id, match_id, slug, upcoming_id in rows:
        by_user.setdefault(user_id, []).append((match_id, slug, upcoming_id))
    out = Gathered(details=details, names=names, counts=counts)
    for user_id, matches in by_user.items():
        topics = assemble(matches, details, names)
        if topics:
            out.by_user[user_id] = topics
    return out


async def claim_pending(
    api: Any, user_id: int, *, today: date, frequency: str, gathered: Gathered
) -> list[TopicAlerts]:
    """One reader's alerts, read again and locked inside the send's transaction. A match recorded after the run
    started (its details weren't loaded) waits for the next email."""
    rows = await api.fetch(CLAIM_PENDING_SQL, today, frequency, user_id)
    return assemble(
        ((r["alert_match_id"], r["topic_slug"], r["topic_upcoming_id"]) for r in rows),
        gathered.details,
        gathered.names,
    )


async def attach(api: Any, email_send_id: int, topics: Iterable[TopicAlerts]) -> None:
    """Mark the matches an email carried, so no later email carries them again."""
    ids = [i for t in topics for i in t.match_ids]
    if ids:
        await api.execute(ATTACH_SQL, email_send_id, ids)
