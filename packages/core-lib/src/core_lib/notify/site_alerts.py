"""Alerts on the website (#4295): a signed-in reader's confirmed agenda items, and which are new to them.

The same matches as the emails (``core_lib.notify.topic_alerts``): a topic the reader follows with alerts on, in a place
they follow, dated today or later, confirmed by an agenda or an official notice. Email settings don't matter here. A
reader who stopped all email, or whose sign-in address isn't verified, still sees their alerts on the site, because
nothing is sent to anyone.

Opening the site records the reader's new matches (``alert_match``, once per reader and item), so the alerts don't wait
for an email job to run. ``read_at`` is set when the reader opens the alerts page.
Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` ("Alerts on the website").
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from core_lib.notify.topic_alerts import (
    AlertItem,
    alert_item,
    load_details,
    load_names,
    match,
    topic_name,
)
from core_lib.privacy.served import Officials

#: The alerts page lists this many, soonest first.
MAX_SITE_ITEMS = 100

# One reader ($1): each topic with alerts on, in each followed place. No email condition: nothing is emailed.
WANTS_SITE_SQL = """
SELECT t.follower_id AS user_id, t.target_uid AS topic_slug, p.target_uid AS jurisdiction_id
FROM social_follows t
JOIN social_follows p
  ON p.follower_id = t.follower_id AND p.target_type = 'place' AND p.target_uid IS NOT NULL
WHERE t.target_type = 'topic' AND t.notify AND t.target_uid IS NOT NULL
  AND t.follower_id = $1::integer
"""

FOLLOWS_SQL = """
SELECT coalesce(bool_or(target_type = 'topic' AND notify), false) AS topic,
       coalesce(bool_or(target_type = 'place'), false) AS place
FROM social_follows WHERE follower_id = $1::integer AND target_uid IS NOT NULL
"""

# Still followed, still on, still to come.
LIST_SQL = """
SELECT m.alert_match_id, m.topic_slug, m.topic_upcoming_id, m.read_at
FROM alert_match m
WHERE m.user_id = $1::integer AND m.item_date >= $2
  AND EXISTS (SELECT 1 FROM social_follows t WHERE t.follower_id = m.user_id AND t.target_type = 'topic'
              AND t.target_uid = m.topic_slug AND t.notify)
  AND EXISTS (SELECT 1 FROM social_follows p WHERE p.follower_id = m.user_id AND p.target_type = 'place'
              AND p.target_uid = m.jurisdiction_id)
ORDER BY m.item_date, m.alert_match_id
"""

READ_SQL = "UPDATE alert_match SET read_at = now() WHERE user_id = $1::integer AND read_at IS NULL"


@dataclass(frozen=True)
class SiteAlert:
    topic_slug: str
    topic_name: str
    item: AlertItem
    is_new: bool
    #: For the page's calendar and share buttons, copied from the row.
    kind: str
    state_code: str
    jurisdiction_name: str | None
    source_label: str


@dataclass
class SiteAlerts:
    #: Follows at least one topic with its alerts on, and at least one place. Both are needed for an alert.
    follows_topic: bool = False
    follows_place: bool = False
    alerts: list[SiteAlert] = field(default_factory=list)

    @property
    def unread(self) -> int:
        return sum(a.is_new for a in self.alerts)


async def site_alerts(
    api: Any, serving: Any, *, user_id: int, today: date, officials: Officials | None = None
) -> SiteAlerts:
    """Record this reader's new matches, then list every one still to come, soonest first. An item the serving database
    no longer holds as confirmed is left out, and so isn't counted as new. ``officials``: who keeps a full name in a
    title, so a page view doesn't read the whole list again."""
    follows = await api.fetchrow(FOLLOWS_SQL, user_id)
    out = SiteAlerts(follows_topic=follows["topic"], follows_place=follows["place"])
    if not (out.follows_topic and out.follows_place):
        return out
    await match(api, serving, today=today, only_user=user_id, record=True, wants_sql=WANTS_SITE_SQL)
    rows = await api.fetch(LIST_SQL, user_id, today)
    details = await load_details(serving, (r["topic_upcoming_id"] for r in rows), officials)
    names = await load_names(serving, (r["topic_slug"] for r in rows))
    for r in rows:
        detail = details.get(r["topic_upcoming_id"])
        item = alert_item(r["alert_match_id"], detail) if detail is not None else None
        if item is not None:
            out.alerts.append(
                SiteAlert(
                    topic_slug=r["topic_slug"],
                    topic_name=topic_name(r["topic_slug"], names),
                    item=item,
                    is_new=r["read_at"] is None,
                    kind=detail["kind"],
                    state_code=detail["state_code"],
                    jurisdiction_name=detail["jurisdiction_name"],
                    source_label=detail["source_label"],
                )
            )
    return out


async def mark_read(api: Any, *, user_id: int) -> int:
    """The reader opened the alerts page: none of their matches is new any more. Returns how many were."""
    status = await api.execute(READ_SQL, user_id)
    return int(status.rsplit(" ", 1)[-1])
