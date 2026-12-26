"""Our Town Weekly, the weekly email for one reader (#3577, #4213): HTML and plain text, one email holding all their places.

Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` (Decisions 1, 8 and 9). Places with news come
first, then quiet places as one line each ("[Place]: no meetings recorded this week."); at most ``MAX_PLACES`` are
shown, then "and N more" with a link to Settings → Following. Each shown place gets its own stop link, and the footer
(added by ``core_lib.email.build_mime``) carries "Stop all email from CommunityOne Navigator", the reason and the postal
address. Every line is copied from the edition and linked to its record; nothing here writes text about a place.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import quote

from core_lib.email import (
    OutgoingEmail,
    StopLink,
    make_token,
    one_click_url,
    unsubscribe_page_url,
)
from core_lib.notify.alert_render import (
    SECTION_TITLE,
    stop_links,
    topics_html,
    topics_text,
)
from core_lib.notify.editions import Line, PlaceWeek
from core_lib.notify.newsletter import (
    NEWSLETTER_NAME,
    newsletter_for,
    newsletter_title,
)
from core_lib.notify.render_common import (
    INK,
    LINK,
    MONTHS,
    MUTED,
    SETTINGS_PATH,
    day_label,
)
from core_lib.notify.topic_alerts import TopicAlerts

MAX_PLACES = 10


def week_label(week: date) -> str:
    """'7–13 December 2026', as ``weekLabel`` on the web."""
    end = week + timedelta(days=6)
    if week.year != end.year:
        return f"{week.day} {MONTHS[week.month - 1]} {week.year} – {end.day} {MONTHS[end.month - 1]} {end.year}"
    if week.month != end.month:
        return f"{week.day} {MONTHS[week.month - 1]} – {end.day} {MONTHS[end.month - 1]} {end.year}"
    return f"{week.day}–{end.day} {MONTHS[week.month - 1]} {week.year}"


def edition_url(site: str, place: PlaceWeek, week: date) -> str:
    return (
        f"{site}/this-week/{quote(place.jurisdiction_id, safe='')}/{week.isoformat()}"
    )


@dataclass(frozen=True)
class Layout:
    """Which places the email shows, in order, and how many it leaves to Settings."""

    with_news: tuple[PlaceWeek, ...]
    quiet: tuple[PlaceWeek, ...]
    more: int

    @property
    def shown(self) -> tuple[PlaceWeek, ...]:
        return self.with_news + self.quiet


def layout(places: list[PlaceWeek]) -> Layout:
    """Places with news first, then quiet ones, each by name; at most ``MAX_PLACES`` in all."""
    news = sorted(
        (p for p in places if p.has_news),
        key=lambda p: (p.name.lower(), p.jurisdiction_id),
    )
    quiet = sorted(
        (p for p in places if not p.has_news),
        key=lambda p: (p.name.lower(), p.jurisdiction_id),
    )
    shown_news = news[:MAX_PLACES]
    shown_quiet = quiet[: MAX_PLACES - len(shown_news)]
    return Layout(
        tuple(shown_news),
        tuple(shown_quiet),
        len(places) - len(shown_news) - len(shown_quiet),
    )


def subject(lay: Layout, week: date, topics: list[TopicAlerts] | None = None) -> str:
    if not lay.with_news:
        # Only topic alerts this week (#3578): the places, if any, were all quiet.
        topics = topics or []
        rest = len(topics) - 1
        more = (
            f" and {rest} more {'topic' if rest == 1 else 'topics'}" if rest > 0 else ""
        )
        return f"{SECTION_TITLE}: {topics[0].name}{more}"
    first = lay.with_news[0].name
    others = len(lay.shown) + lay.more - 1
    if others <= 0:
        return f"{newsletter_title(first)} · {week_label(week)}"
    return f"{newsletter_title(first)} and {others} more {'place' if others == 1 else 'places'} · {week_label(week)}"


def reason(lay: Layout, topics: list[TopicAlerts] | None = None) -> str:
    total = len(lay.shown) + lay.more
    if topics:
        topic_part = topics[0].name if len(topics) == 1 else f"{len(topics)} topics"
        if total == 0:
            return f"You follow {topic_part} on CommunityOne Navigator, with alerts in your weekly email"
        place_part = lay.shown[0].name if total == 1 else f"{total} places"
        return (
            f"You follow {place_part} and {topic_part} on CommunityOne Navigator, with email on"
        )
    if total == 1:
        return f"You follow {lay.shown[0].name} on CommunityOne Navigator, with its weekly email on"
    return f"You follow {total} places on CommunityOne Navigator, with their weekly email on"


# ---------------------------------------------------------------------------------------------------------- text


def _text_line(line: Line) -> list[str]:
    who = f"{line.government}: " if line.government else ""
    when = f" ({day_label(line.occurred_on)})" if line.occurred_on else ""
    return [f"- {who}{line.title}{when}", f"  {line.url}"]


def _text_place(place: PlaceWeek, site: str, week: date) -> list[str]:
    out = [place.name.upper()]
    if place.nickname:
        out.append(f"Around {place.nickname}")
    out += [place.headline, ""]
    for title, lines in (
        ("Decisions made", place.decisions),
        ("Meetings held", place.meetings),
        ("Coming up", place.coming_up),
    ):
        if lines:
            out.append(title)
            for line in lines:
                out += _text_line(line)
            out.append("")
    out += [f"Read the full edition: {edition_url(site, place, week)}", ""]
    return out


def _heading(lay: Layout, week: date) -> str:
    if lay.shown or lay.more:
        only = lay.shown[0].name if len(lay.shown) + lay.more == 1 else None
        title = newsletter_title(only) if only else NEWSLETTER_NAME
        return f"{title} · {week_label(week)}"
    # Only topic alerts: those items are still to come, so the heading carries no past week's dates.
    return SECTION_TITLE


def text_body(
    lay: Layout, site: str, week: date, topics: list[TopicAlerts] | None = None
) -> str:
    out = [_heading(lay, week), ""]
    for place in lay.with_news:
        out += _text_place(place, site, week)
    for place in lay.quiet:
        if place.nickname:
            out.append(f"{place.name}")
            out.append(f"Around {place.nickname}")
            out.append("No meetings recorded this week.")
        else:
            out.append(f"{place.name}: no meetings recorded this week.")
    if lay.quiet:
        out.append("")
    if lay.more:
        out += [
            f"And {lay.more} more {'place' if lay.more == 1 else 'places'} you follow: {site}{SETTINGS_PATH}",
            "",
        ]
    out += topics_text(topics or [], site)
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------------------- HTML


def _a(url: str, label: str, style: str = f"color:{LINK}") -> str:
    return f'<a href="{html.escape(url, quote=True)}" style="{style}">{html.escape(label)}</a>'


def _html_line(line: Line) -> str:
    who = (
        f'<span style="color:{MUTED}">{html.escape(line.government)}: </span>'
        if line.government
        else ""
    )
    when = (
        f'<span style="color:{MUTED}"> · {html.escape(day_label(line.occurred_on) or "")}</span>'
        if line.occurred_on
        else ""
    )
    return f'<li style="margin:4px 0">{who}{_a(line.url, line.title, f"color:{INK}")}{when}</li>'


def _html_place(place: PlaceWeek, site: str, week: date) -> str:
    counts = []
    if place.meeting_count > 0:
        counts.append(
            f"{place.meeting_count:,} {'meeting' if place.meeting_count == 1 else 'meetings'} recorded"
        )
    if place.decision_count > 0:
        counts.append(
            f"{place.decision_count:,} {'decision' if place.decision_count == 1 else 'decisions'} found"
        )
    counts_line = " · ".join(counts)
    parts = [
        '<div style="background:#fffefb;border:1px solid #d6d1c4;border-top:4px double #1c1917;padding:20px;margin:0 0 20px">',
        f'<p style="margin:0 0 4px;font-size:11px;font-weight:bold;letter-spacing:0.12em;text-transform:uppercase;color:{MUTED};text-align:center">{html.escape(place.name)}</p>',
    ]
    if place.nickname:
        parts.append(
            f'<p style="margin:0 0 6px;font-size:12px;font-style:italic;color:{MUTED};text-align:center">'
            f"Around {html.escape(place.nickname)}</p>"
        )
    parts.append(
        f'<h2 style="margin:6px 0 8px;font-size:21px;line-height:1.25;color:{INK};text-align:center;font-family:Georgia,serif">{html.escape(place.headline)}</h2>',
    )
    if counts_line:
        parts.append(
            f'<p style="margin:0 0 14px;padding:6px 0;border-top:1px solid #1c1917;border-bottom:1px solid #d6d1c4;font-size:12px;color:{MUTED};text-align:center">{html.escape(counts_line)}</p>'
        )
    for kicker, title, lines in (
        ("Front Page", "Decisions made", place.decisions),
        ("Public Record", "Meetings held", place.meetings),
        ("Ahead", "Coming up", place.coming_up),
    ):
        if lines:
            parts.append(
                f'<div style="border-top:2px solid #1c1917;margin:14px 0 0;padding:8px 0 0">'
                f'<p style="margin:0;font-size:10px;font-weight:bold;letter-spacing:0.12em;text-transform:uppercase;color:{LINK}">{kicker}</p>'
                f'<h3 style="margin:2px 0 6px;font-size:15px;color:{INK};font-family:Georgia,serif">{title}</h3>'
            )
            parts.append(
                '<ul style="margin:0;padding-left:18px;font-size:14px;line-height:1.45">'
            )
            parts += [_html_line(line) for line in lines]
            parts.append("</ul></div>")
    parts.append(
        f'<p style="margin:16px 0 0;padding-top:10px;border-top:1px solid #d6d1c4;font-size:14px;font-weight:bold;text-align:center">'
        f"{_a(edition_url(site, place, week), 'Read the full edition →')}</p>"
    )
    parts.append("</div>")
    return "".join(parts)


def html_body(
    lay: Layout, site: str, week: date, topics: list[TopicAlerts] | None = None
) -> str:
    parts = [
        '<!DOCTYPE html><html><head><meta charset="utf-8"></head>',
        f'<body style="margin:0;padding:16px;background:#f5f2e9;font-family:Georgia,serif;color:{INK}">',
        '<div style="max-width:640px;margin:0 auto">',
        '<div style="border-top:4px double #1c1917;border-bottom:2px solid #1c1917;padding:12px 0;margin:0 0 18px;text-align:center;background:#fffefb">',
        f'<p style="margin:0 0 4px;font-size:10px;font-weight:bold;letter-spacing:0.14em;text-transform:uppercase;color:{MUTED}">Community Weekly Edition · Public Record</p>',
        f'<h1 style="font-size:20px;line-height:1.2;margin:0;color:{INK};font-family:Georgia,serif">{html.escape(_heading(lay, week))}</h1>',
        "</div>",
    ]
    parts += [_html_place(p, site, week) for p in lay.with_news]
    if lay.quiet:
        parts.append(
            f'<div style="background:#fffefb;border:1px solid #d6d1c4;border-top:2px solid #1c1917;padding:12px 16px;margin:0 0 16px">'
            f'<p style="margin:0 0 6px;font-size:10px;font-weight:bold;letter-spacing:0.12em;text-transform:uppercase;color:{MUTED}">Quiet This Week</p>'
            f'<ul style="margin:0;padding-left:18px;font-size:14px;color:{MUTED}">'
        )
        parts += [
            (
                f'<li style="margin:4px 0">{html.escape(p.name)}'
                f'<br>Around {html.escape(p.nickname)}'
                f"<br>No meetings recorded this week.</li>"
                if p.nickname
                else f'<li style="margin:4px 0">{html.escape(p.name)}: no meetings recorded this week.</li>'
            )
            for p in lay.quiet
        ]
        parts.append("</ul></div>")
    if lay.more:
        noun = "place" if lay.more == 1 else "places"
        parts.append(
            f'<p style="font-size:14px">{_a(site + SETTINGS_PATH, f"And {lay.more} more {noun} you follow")}</p>'
        )
    parts.append(topics_html(topics or [], site))
    parts.append("</div></body></html>")
    return "".join(parts)


# ---------------------------------------------------------------------------------------------------------- message


def build_weekly_email(
    *,
    to: str,
    user_id: int,
    places: list[PlaceWeek],
    week: date,
    site: str,
    secret: str,
    topics: list[TopicAlerts] | None = None,
) -> OutgoingEmail:
    """The reader's weekly email. It needs at least one place with news or one topic alert (the caller skips quiet
    weeks). ``topics`` are the reader's alerts not yet emailed, shown as "Your topics this week" (#3578)."""
    topics = [t for t in (topics or []) if t.items]
    lay = layout(places)
    if not lay.with_news and not topics:
        raise ValueError(
            "a weekly email needs at least one place with news or one topic alert"
        )
    site = site.rstrip("/")
    all_token = make_token(user_id, "all", None, secret=secret)
    stops = tuple(
        StopLink(
            label=newsletter_for(p.name),
            url=unsubscribe_page_url(
                site, make_token(user_id, "place", p.jurisdiction_id, secret=secret)
            ),
        )
        for p in lay.shown
    ) + stop_links(user_id, topics, site=site, secret=secret)
    return OutgoingEmail(
        to=to,
        subject=subject(lay, week, topics),
        text=text_body(lay, site, week, topics),
        html=html_body(lay, site, week, topics),
        reason=reason(lay, topics),
        stop_links=stops,
        stop_all_url=unsubscribe_page_url(site, all_token),
        one_click_url=one_click_url(site, all_token),
    )
