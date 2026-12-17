"""Topic alerts in an email (#3578): the "Your topics this week" section of the weekly email, and the daily alert email.

Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` (Decisions 5, 6 and 8). Each topic gets a
heading (its name) and up to ``MAX_ITEMS`` lines, soonest first, then "And N more" linked to the topic's story page;
those others are not marked as sent, so the next email lists them while they are still to come.
Each line is copied from the item: the government (and board), its title, its date and time as the source wrote them,
and the link to the agenda or notice. Nothing here writes text about a topic or a place.

Each topic in an email gets its own stop link ("Stop alerts for Data centers", the same words the unsubscribe page
uses), on top of the footer's "Stop all email from CommunityOne Navigator" (``core_lib.email.build_mime``).
"""

from __future__ import annotations

import html
from datetime import date
from urllib.parse import quote

from core_lib.email import (
    OutgoingEmail,
    StopLink,
    make_token,
    one_click_url,
    unsubscribe_page_url,
)
from core_lib.notify.render_common import INK, LINK, MUTED, SETTINGS_PATH, day_label
from core_lib.notify.topic_alerts import MAX_ITEMS, AlertItem, TopicAlerts

SECTION_TITLE = "Your topics this week"
DAILY_TITLE = "Coming up on your topics"


def story_url(site: str, topic: TopicAlerts) -> str:
    return f"{site.rstrip('/')}/stories/{quote(topic.slug, safe='')}"


def stop_label(topic: TopicAlerts) -> str:
    """What a topic's stop link stops, as ``api/routes/unsubscribe.py`` says it: "alerts for Data centers"."""
    return f"alerts for {topic.name}"


def stop_links(
    user_id: int, topics: list[TopicAlerts], *, site: str, secret: str
) -> tuple[StopLink, ...]:
    return tuple(
        StopLink(
            label=stop_label(t),
            url=unsubscribe_page_url(
                site, make_token(user_id, "topic", t.slug, secret=secret)
            ),
        )
        for t in topics
    )


def item_count(topics: list[TopicAlerts]) -> int:
    return sum(len(t.items) for t in topics)


def _when(item: AlertItem) -> str:
    parts = [day_label(item.item_date) or ""]
    if item.time:
        parts.append(item.time)
    text = ", ".join(p for p in parts if p)
    return f"{text} (date tentative)" if item.tentative else text


def _who(item: AlertItem) -> str:
    return f"{item.where} · {item.body}" if item.body else item.where


# ---------------------------------------------------------------------------------------------------------- text


def topics_text(
    topics: list[TopicAlerts], site: str, *, title: str | None = SECTION_TITLE
) -> list[str]:
    if not topics:
        return []
    out = [title.upper(), ""] if title else []
    for topic in topics:
        out.append(topic.name)
        for item in topic.shown:
            out += [f"- {_who(item)}: {item.title} ({_when(item)})", f"  {item.url}"]
        more = len(topic.items) - MAX_ITEMS
        if more > 0:
            out.append(f"And {more} more on {topic.name}: {story_url(site, topic)}")
        out.append("")
    return out


# ---------------------------------------------------------------------------------------------------------- HTML


def _a(url: str, label: str, style: str = f"color:{LINK}") -> str:
    return f'<a href="{html.escape(url, quote=True)}" style="{style}">{html.escape(label)}</a>'


def _html_item(item: AlertItem) -> str:
    return (
        f'<li style="margin:4px 0"><span style="color:{MUTED}">{html.escape(_who(item))}: </span>'
        f"{_a(item.url, item.title, f'color:{INK}')}"
        f'<span style="color:{MUTED}"> · {html.escape(_when(item))}</span></li>'
    )


def topics_html(
    topics: list[TopicAlerts], site: str, *, title: str | None = SECTION_TITLE
) -> str:
    if not topics:
        return ""
    parts = ['<div style="border:2px solid #1f2937;padding:16px;margin:0 0 16px">']
    if title:
        parts.append(
            f'<h2 style="margin:0 0 8px;font-size:20px;line-height:1.3;color:{INK}">{html.escape(title)}</h2>'
        )
    for topic in topics:
        parts.append(
            f'<h3 style="margin:12px 0 4px;font-size:14px;color:{INK}">{html.escape(topic.name)}</h3>'
        )
        parts.append('<ul style="margin:0;padding-left:18px;font-size:14px">')
        parts += [_html_item(i) for i in topic.shown]
        parts.append("</ul>")
        more = len(topic.items) - MAX_ITEMS
        if more > 0:
            parts.append(
                f'<p style="margin:4px 0 0;font-size:14px">{_a(story_url(site, topic), f"And {more} more on {topic.name}")}</p>'
            )
    parts.append("</div>")
    return "".join(parts)


# ---------------------------------------------------------------------------------------------------------- daily email


def daily_subject(topics: list[TopicAlerts]) -> str:
    if len(topics) == 1 and len(topics[0].items) == 1:
        item = topics[0].items[0]
        return f"Coming up on {topics[0].name} in {item.where}"
    n = item_count(topics)
    if len(topics) == 1:
        return f"Coming up on {topics[0].name}: {n} new items"
    return f"Coming up on your topics: {n} new {'item' if n == 1 else 'items'}"


def daily_reason(topics: list[TopicAlerts]) -> str:
    if len(topics) == 1:
        return f"You follow {topics[0].name} on CommunityOne Navigator, with daily alerts on"
    return f"You follow {len(topics)} topics on CommunityOne Navigator, with daily alerts on"


def build_daily_alert_email(
    *,
    to: str,
    user_id: int,
    topics: list[TopicAlerts],
    day: date,
    site: str,
    secret: str,
) -> OutgoingEmail:
    """A reader's daily alert email (they chose daily). ``topics`` must hold at least one item."""
    if not item_count(topics):
        raise ValueError("a daily alert email needs at least one alert")
    site = site.rstrip("/")
    all_token = make_token(user_id, "all", None, secret=secret)
    settings_url = site + SETTINGS_PATH
    heading = f"{DAILY_TITLE} · {day_label(day)}"
    text = [heading, ""]
    text += topics_text(topics, site, title=None)
    text += [f"Get these in your Monday email instead: {settings_url}", ""]
    body = "".join(
        [
            '<!DOCTYPE html><html><head><meta charset="utf-8"></head>',
            f'<body style="margin:0;padding:16px;font-family:Georgia,serif;color:{INK};max-width:640px">',
            f'<h1 style="font-size:16px;margin:0 0 16px">{html.escape(heading)}</h1>',
            topics_html(topics, site, title=None),
            f'<p style="font-size:14px">{_a(settings_url, "Get these in your Monday email instead")}</p>',
            "</body></html>",
        ]
    )
    return OutgoingEmail(
        to=to,
        subject=daily_subject(topics),
        text="\n".join(text),
        html=body,
        reason=daily_reason(topics),
        stop_links=stop_links(user_id, topics, site=site, secret=secret),
        stop_all_url=unsubscribe_page_url(site, all_token),
        one_click_url=one_click_url(site, all_token),
    )
