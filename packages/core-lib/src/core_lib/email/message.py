"""The message model and the one builder every email goes through (#3576).

``build_mime`` refuses (``EmailRefused``) to build a message that lacks anything CAN-SPAM, Gmail and Yahoo require:

* ``From`` (``EMAIL_FROM``) and ``Reply-To`` (``EMAIL_REPLY_TO``, default the same address);
* a footer saying why the reader gets it, the postal address (``EMAIL_POSTAL_ADDRESS``), a link per place or topic to
  stop it, and "Stop all email from CommunityOne Navigator";
* ``List-Unsubscribe: <https://…/api/unsubscribe?token=…>`` and ``List-Unsubscribe-Post: List-Unsubscribe=One-Click``
  (RFC 8058). That token stops all email.

The footer is added here, not by the caller, so no job can leave it out. Refusal messages name what is missing,
never an address or a token.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.policy import SMTP
from email.utils import formatdate, make_msgid
from urllib.parse import quote

from core_lib.email.settings import EmailSettings

STOP_ALL_LABEL = "Stop all email from CommunityOne Navigator"
ONE_CLICK_POST = "List-Unsubscribe=One-Click"
# RFC 5322's line limit. With the default 78, Python can't fold the long List-Unsubscribe URL and writes it as RFC 2047
# encoded words, which mail apps don't read as a URI, so one-click unsubscribe would never show.
_POLICY = SMTP.clone(max_line_length=998)
_ADDRESS = re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+$")


class EmailRefused(ValueError):
    """The message lacks a required part (sender, footer, postal address, unsubscribe links or headers)."""


@dataclass(frozen=True)
class StopLink:
    """One place's weekly email or one topic's alerts, and the page link that stops it.

    ``label`` is what stops, as the reader knows it ("Our Town Weekly for Tuscaloosa"); the footer reads "Stop <label>".
    """

    label: str
    url: str


@dataclass(frozen=True)
class OutgoingEmail:
    """One email to one reader.

    ``reason`` says why they get it ("You follow Tuscaloosa on CommunityOne Navigator"). ``stop_links`` has one entry per place
    or topic in the email. ``stop_all_url`` is the page that stops all email (``/unsubscribe?token=<all>``);
    ``one_click_url`` is the API address for the ``List-Unsubscribe`` header (``/api/unsubscribe?token=<all>``).
    """

    to: str
    subject: str
    text: str
    html: str
    reason: str
    stop_links: tuple[StopLink, ...]
    stop_all_url: str
    one_click_url: str
    extra_headers: dict[str, str] = field(default_factory=dict)


def unsubscribe_page_url(site_url: str, token: str) -> str:
    """The web page that shows what a token stops and has one button: ``<site>/unsubscribe?token=…``."""
    return f"{site_url.rstrip('/')}/unsubscribe?token={quote(token, safe='')}"


def one_click_url(site_url: str, token: str) -> str:
    """The address mail apps POST ``List-Unsubscribe=One-Click`` to: ``<site>/api/unsubscribe?token=…``."""
    return f"{site_url.rstrip('/')}/api/unsubscribe?token={quote(token, safe='')}"


def _is_link(url: str) -> bool:
    return (
        url.startswith(("https://", "http://"))
        and "token=" in url
        and not any(c in url for c in '\r\n <>"')
    )


def _no_newline(name: str, value: str) -> None:
    if "\r" in value or "\n" in value:
        raise EmailRefused(f"{name} must be one line")


def _check(message: OutgoingEmail, settings: EmailSettings) -> None:
    missing: list[str] = []
    if not settings.sender_address:
        missing.append("From (EMAIL_FROM)")
    if not settings.reply_to_header:
        missing.append("Reply-To (EMAIL_REPLY_TO)")
    if not settings.postal_address:
        missing.append("postal address (EMAIL_POSTAL_ADDRESS)")
    if not _ADDRESS.match(message.to or ""):
        missing.append("a recipient address")
    if not (message.subject or "").strip():
        missing.append("subject")
    if not (message.text or "").strip():
        missing.append("plain text body")
    if not (message.html or "").strip():
        missing.append("HTML body")
    if not (message.reason or "").strip():
        missing.append("why the reader gets it (reason)")
    if not message.stop_links:
        missing.append("a stop link per place or topic")
    for link in message.stop_links:
        if not link.label.strip() or not _is_link(link.url):
            missing.append("a valid stop link per place or topic")
            break
    if not _is_link(message.stop_all_url or ""):
        missing.append("the stop-all link")
    if not _is_link(message.one_click_url or ""):
        missing.append("the List-Unsubscribe address")
    if missing:
        raise EmailRefused("email not built, missing: " + "; ".join(missing))
    _no_newline("subject", message.subject)
    _no_newline("reason", message.reason)
    _no_newline("postal address", settings.postal_address)
    for link in message.stop_links:
        _no_newline("stop link label", link.label)
    for name in message.extra_headers:
        if name.lower() in {
            "from",
            "to",
            "reply-to",
            "subject",
            "list-unsubscribe",
            "list-unsubscribe-post",
        }:
            raise EmailRefused(f"{name} is set by the builder, not by the caller")


def footer_text(message: OutgoingEmail, settings: EmailSettings) -> str:
    lines = ["", "--", message.reason.strip().rstrip(".") + "."]
    lines += [f"Stop {link.label.strip()}: {link.url}" for link in message.stop_links]
    lines.append(f"{STOP_ALL_LABEL}: {message.stop_all_url}")
    who = settings.sender_name or "CommunityOne Navigator"
    lines.append(f"{who}, {settings.postal_address}")
    return "\n".join(lines) + "\n"


def footer_html(message: OutgoingEmail, settings: EmailSettings) -> str:
    e = html.escape
    stops = " · ".join(
        f'<a href="{e(link.url, quote=True)}">Stop {e(link.label.strip())}</a>'
        for link in message.stop_links
    )
    who = e(settings.sender_name or "CommunityOne Navigator")
    return (
        '<hr style="border:none;border-top:1px solid #ddd;margin:24px 0 12px">'
        '<div style="font-size:12px;color:#555;line-height:1.5">'
        f"<p>{e(message.reason.strip().rstrip('.'))}.</p>"
        f'<p>{stops} · <a href="{e(message.stop_all_url, quote=True)}">{STOP_ALL_LABEL}</a></p>'
        f"<p>{who}, {e(settings.postal_address)}</p>"
        "</div>"
    )


def _with_footer_html(body: str, footer: str) -> str:
    lower = body.lower()
    at = lower.rfind("</body>")
    return body + footer if at < 0 else body[:at] + footer + body[at:]


def build_mime(message: OutgoingEmail, settings: EmailSettings) -> EmailMessage:
    """The MIME message, with the required headers and footer, or ``EmailRefused`` when a part is missing."""
    _check(message, settings)
    mime = EmailMessage(policy=_POLICY)
    mime["From"] = settings.sender
    mime["To"] = message.to
    mime["Reply-To"] = settings.reply_to_header
    mime["Subject"] = message.subject.strip()
    mime["Date"] = formatdate(usegmt=True)
    mime["Message-ID"] = make_msgid(domain=settings.sender_domain)
    mime["List-Unsubscribe"] = f"<{message.one_click_url}>"
    mime["List-Unsubscribe-Post"] = ONE_CLICK_POST
    for name, value in message.extra_headers.items():
        _no_newline(name, value)
        mime[name] = value
    # Quoted-printable keeps both parts 7-bit (the footer has a "·"), so any SMTP server takes them unchanged.
    mime.set_content(
        message.text.rstrip("\n") + "\n" + footer_text(message, settings),
        cte="quoted-printable",
    )
    mime.add_alternative(
        _with_footer_html(message.html, footer_html(message, settings)),
        subtype="html",
        cte="quoted-printable",
    )
    return mime
