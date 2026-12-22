"""Extract meeting participation instructions and weekly notice PDF schedules (#4934).

Two reusable parsers designed for Tuscaloosa first and scalable to any city:

1. ``extract_participation_instructions(html, page_url)`` reads an official city meetings page
   and extracts in-person attendance wording, parking & entry text, advance written-comment email/URL
   and wording, supplemental-info rules, and any linked weekly meeting-notice PDF URL.
2. ``parse_meeting_notice_pdf_text(text, year=None, source_url=None)`` parses tabular weekly
   committee/council meeting schedule PDFs (such as Tuscaloosa's Caboose CMS
   ``meetings-notice-MMDDYYYY---MMDDYYYY.pdf``) into structured rows with ``meeting_date``,
   ``meeting_time``, ``body_name``, and ``location``, plus ``parking_instructions``.

Nothing is ever guessed or invented: fields absent from the source stay ``None``.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit

from bs4 import BeautifulSoup

_DATE_PREFIX_RE = re.compile(
    r"^(?:Mon|Tue|Tues|Wed|Thu|Thur|Thurs|Fri|Sat|Sun)\.?[a-z]*,?\s+(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\s+(.+)$",
    re.IGNORECASE,
)
_TIME_SPLIT_RE = re.compile(
    r"^(?P<body>.+?)\s+(?P<time>\d{1,2}:\d{2}\s*[ap]\.?m\.?|\d{1,2}\s*[ap]\.?m\.?|noon)\s+(?P<location>.+)$",
    re.IGNORECASE,
)
_NOTICE_PDF_RE = re.compile(r"(?:meetings?[-_\s]*notice|meeting[-_\s]*schedule).*\.pdf", re.IGNORECASE)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_WRITTEN_COMMENT_RE = re.compile(
    r"\b(?:written\s+(?:comments?|statements?|testimony|input)|"
    r"public\s+comments?\s+in\s+advance|"
    r"submit\s+(?:a\s+|your\s+)?(?:written\s+|public\s+)?comments?|"
    r"email\s+(?:a\s+|your\s+)?(?:written\s+|public\s+)?comments?|"
    r"send\s+(?:a\s+|your\s+)?(?:written\s+|public\s+)?comments?|"
    r"comments?\s+(?:may|can|should)\s+be\s+(?:submitted|emailed|sent)|"
    r"advance\s+comments?|"
    r"provide\s+public\s+comment)\b",
    re.IGNORECASE,
)
_EMAIL_CONTEXT_RE = re.compile(
    r"\b(?:comment|clerk|secretary|council|board|commission|correspondence|record|packet)\b",
    re.IGNORECASE,
)
_PARKING_RE = re.compile(r"\b(?:parking|parking\s+deck|intermodal|skywalk|crosswalk)\b", re.IGNORECASE)
_IN_PERSON_RE = re.compile(r"\b(?:in[\s\-]?person|attend\s+meetings?|council\s+chambers?|conference\s+room)\b", re.IGNORECASE)
_SUPPLEMENTAL_RE = re.compile(r"\b(?:supplemental\s+information|flash\s+drives?|powerpoint|handouts?)\b", re.IGNORECASE)
_YEAR_IN_URL_RE = re.compile(r"(20\d{2})")
_COMMENT_FORM_LINK_RE = re.compile(r"\b(?:public|written)\s+comment\b", re.IGNORECASE)
_FACEBOOK_HOSTS = frozenset({"facebook.com", "fb.com"})
_YOUTUBE_HOSTS = frozenset({"youtube.com", "youtu.be"})
_FB_SKIP_PREFIXES = ("/sharer", "/share", "/dialog", "/plugins", "/tr", "/l.php", "/events/share")
_YT_SKIP_PREFIXES = ("/embed", "/watch", "/shorts", "/playlist", "/redirect", "/attribution_link")
_NO_EMAIL_LOCAL_PARTS = frozenset({"noreply", "no-reply", "donotreply", "do-not-reply", "webmaster"})
_PLACEHOLDER_EMAIL_DOMAINS = frozenset({"example.com", "example.org", "example.net", "email.com", "domain.com", "yourdomain.com"})
_BLOCK_CHILDREN = frozenset({"p", "div", "ul", "ol", "table", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article"})


def _matches_host(url: str, hosts: frozenset[str]) -> bool:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"}:
        return False
    host = (parsed.hostname or "").lower().rstrip(".")
    return host in hosts or any(host.endswith(f".{h}") for h in hosts)


def _is_channel_url(url: str, platform: str) -> bool:
    """Reject share/embed/watch links so only actual page or channel URLs are kept."""
    parsed = urlsplit(url)
    path = (parsed.path or "/").lower()
    if platform == "facebook":
        if not _matches_host(url, _FACEBOOK_HOSTS):
            return False
        return not any(path.startswith(p) for p in _FB_SKIP_PREFIXES)
    if platform == "youtube":
        if not _matches_host(url, _YOUTUBE_HOSTS):
            return False
        host = (parsed.hostname or "").lower().rstrip(".")
        if host == "youtu.be" or host.endswith(".youtu.be"):
            return False
        return not any(path.startswith(p) for p in _YT_SKIP_PREFIXES)
    return False


def _clean_email(raw: str | None) -> str | None:
    if not raw:
        return None
    val = unquote(raw).strip()
    if val.lower().startswith("mailto:"):
        val = val[7:]
    val = val.split("?", 1)[0].split("#", 1)[0].strip().lower()
    m = _EMAIL_RE.search(val)
    if not m:
        return None
    addr = m.group(0).lower()
    local, domain = addr.split("@", 1)
    if local in _NO_EMAIL_LOCAL_PARTS or domain in _PLACEHOLDER_EMAIL_DOMAINS:
        return None
    return addr


def _emails_in_element(el: Any) -> list[str]:
    """Return unique emails from mailto: links first, then visible text inside ``el``."""
    found: list[str] = []
    for a in el.find_all("a", href=True):
        href = (a.get("href") or "").strip()
        if href.lower().startswith("mailto:"):
            addr = _clean_email(href)
            if addr and addr not in found:
                found.append(addr)
    for m in _EMAIL_RE.finditer(el.get_text(" ", strip=True)):
        addr = _clean_email(m.group(0))
        if addr and addr not in found:
            found.append(addr)
    return found


@dataclass(frozen=True)
class NoticeMeeting:
    """One scheduled meeting parsed from a weekly meeting notice PDF."""

    meeting_date: str | None
    meeting_time: str
    body_name: str
    location: str
    source_url: str | None = None


@dataclass(frozen=True)
class MeetingNoticeSchedule:
    """All meetings and parking instructions extracted from a weekly notice PDF."""

    meetings: list[NoticeMeeting] = field(default_factory=list)
    parking_instructions: str | None = None
    source_url: str | None = None


@dataclass(frozen=True)
class ExtractedParticipation:
    """Structured participation details extracted from an official meetings page."""

    meetings_page_url: str
    meeting_notice_url: str | None = None
    in_person_instructions: str | None = None
    parking_instructions: str | None = None
    written_comment_accepted: bool | None = None
    written_comment_email: str | None = None
    written_comment_url: str | None = None
    written_comment_instructions: str | None = None
    supplemental_info_instructions: str | None = None
    facebook_url: str | None = None
    youtube_url: str | None = None


def _clean(text: str | None) -> str:
    return " ".join((text or "").replace("\xa0", " ").split())


def _infer_year(text: str, source_url: str | None, fallback_year: int | None) -> int | None:
    if fallback_year is not None:
        return fallback_year
    for candidate in (source_url or "", text):
        m = _YEAR_IN_URL_RE.search(candidate)
        if m:
            return int(m.group(1))
    return None


def _normalize_date(month: int, day: int, raw_year: str | None, inferred_year: int | None) -> str | None:
    if raw_year:
        y = int(raw_year)
        if y < 100:
            y += 2000
    else:
        y = inferred_year
    if y is None:
        return None
    try:
        return date(y, month, day).isoformat()
    except ValueError:
        return None


def parse_meeting_notice_pdf_text(
    text: str,
    year: int | None = None,
    source_url: str | None = None,
) -> MeetingNoticeSchedule:
    """Parse a weekly meeting-notice PDF's extracted text into structured meetings.

    Handles both lines that start with a weekday/date (``Mon., 12/14 ...``) and
    continuation lines under the same date (``Pre-Council Briefing 1:30 p.m. Daugherty Room``).
    Also captures trailing ``Parking & Entry: ...`` notes.
    """
    inferred_year = _infer_year(text, source_url, year)
    current_date: str | None = None
    meetings: list[NoticeMeeting] = []
    parking_lines: list[str] = []
    in_parking = False

    for raw_line in text.splitlines():
        line = _clean(raw_line)
        if not line:
            if in_parking and parking_lines:
                in_parking = False
            continue
        if re.match(r"^parking\s*(?:&|and)?\s*entry\s*:", line, re.IGNORECASE):
            in_parking = True
            parking_lines.append(re.sub(r"^parking\s*(?:&|and)?\s*entry\s*:\s*", "", line, flags=re.IGNORECASE))
            continue
        if in_parking:
            parking_lines.append(line)
            continue
        if re.match(r"^(?:committee\s+meeting\s+schedule|date\s+time\s+location)$", line, re.IGNORECASE):
            continue

        rest = line
        dm = _DATE_PREFIX_RE.match(line)
        if dm:
            current_date = _normalize_date(int(dm.group(1)), int(dm.group(2)), dm.group(3), inferred_year)
            rest = _clean(dm.group(4))

        tm = _TIME_SPLIT_RE.match(rest)
        if tm and current_date:
            meetings.append(
                NoticeMeeting(
                    meeting_date=current_date,
                    meeting_time=_clean(tm.group("time")),
                    body_name=_clean(tm.group("body")),
                    location=_clean(tm.group("location")),
                    source_url=source_url,
                )
            )

    parking_text = _clean(" ".join(parking_lines)) or None
    return MeetingNoticeSchedule(meetings=meetings, parking_instructions=parking_text, source_url=source_url)


def _leading_bold_heading(el: Any) -> tuple[str, str] | None:
    """If a <p> starts with a bold heading followed by <br> (common in CMS HTML like Caboose), split (heading, rest)."""
    strong = el.find(["strong", "b"])
    if strong is None:
        return None
    heading = _clean(strong.get_text(" ", strip=True))
    if not heading or len(heading) > 80 or heading.endswith("."):
        return None
    full = _clean(el.get_text(" ", strip=True))
    if not full.startswith(heading):
        return None
    rest = _clean(full[len(heading):])
    if not rest:
        return None
    # Confirm the bold text is actually at the start and separated from the body (not an inline bold word mid-sentence).
    prefix = _clean(full[: len(heading)])
    if prefix == heading and el.find("br") is not None:
        return heading, rest
    return None


def _has_block_child(el: Any) -> bool:
    return el.find(_BLOCK_CHILDREN) is not None


def _section_blocks(soup: BeautifulSoup) -> list[tuple[str, str, list[str]]]:
    """Return ``(heading, joined_text, emails)`` triples in document order.

    Scans headings (``h1``-``h6``), paragraphs (``p``), list items (``li``), table
    cells (``td``), and leaf ``div`` blocks so CivicPlus and WordPress layouts are
    captured without duplicating container text.
    """
    blocks: list[tuple[str, str, list[str]]] = []
    current_heading = ""
    current_paras: list[str] = []
    current_emails: list[str] = []

    def flush() -> None:
        if current_heading or current_paras or current_emails:
            blocks.append((current_heading, _clean(" ".join(current_paras)), list(dict.fromkeys(current_emails))))

    for el in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "td", "div"]):
        if el.name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            flush()
            current_heading = _clean(el.get_text(" ", strip=True))
            current_paras = []
            current_emails = []
            continue
        if el.name in {"div", "li", "td"} and _has_block_child(el):
            continue
        if el.name == "p":
            split = _leading_bold_heading(el)
            if split is not None:
                flush()
                current_heading, body = split
                current_paras = [body] if body else []
                current_emails = _emails_in_element(el)
                continue
        txt = _clean(el.get_text(" ", strip=True))
        if txt:
            current_paras.append(txt)
        for addr in _emails_in_element(el):
            if addr not in current_emails:
                current_emails.append(addr)

    flush()
    return blocks


def extract_participation_instructions(html: str, page_url: str) -> ExtractedParticipation:
    """Extract official participation, written-comment, parking, and notice PDF info from HTML."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    notice_url: str | None = None
    written_comment_url: str | None = None
    facebook_url: str | None = None
    facebook_fallback: str | None = None
    youtube_url: str | None = None
    youtube_fallback: str | None = None
    for a in soup.find_all("a", href=True):
        href = (a.get("href") or "").strip()
        if not href:
            continue
        abs_url = urljoin(page_url, href)
        lower_url = abs_url.lower()
        label = _clean(a.get_text(" ", strip=True))
        if notice_url is None and _NOTICE_PDF_RE.search(abs_url):
            notice_url = abs_url
        if (
            written_comment_url is None
            and not href.lower().startswith("mailto:")
            and _COMMENT_FORM_LINK_RE.search(label)
            and any(k in lower_url for k in ("comment", "form", "feedback", "submit"))
        ):
            written_comment_url = abs_url
        if _is_channel_url(abs_url, "facebook"):
            if label and "facebook" in label.lower() and facebook_url is None:
                facebook_url = abs_url
            elif facebook_fallback is None:
                facebook_fallback = abs_url
        if _is_channel_url(abs_url, "youtube"):
            if label and "youtube" in label.lower() and youtube_url is None:
                youtube_url = abs_url
            elif youtube_fallback is None:
                youtube_fallback = abs_url
    facebook_url = facebook_url or facebook_fallback
    youtube_url = youtube_url or youtube_fallback

    # Remove chrome (nav/header/footer) before extracting instruction text.
    for tag in soup(["nav", "footer", "header"]):
        tag.decompose()

    in_person_parts: list[str] = []
    parking_parts: list[str] = []
    written_parts: list[str] = []
    supplemental_parts: list[str] = []
    written_email: str | None = None
    fallback_comment_email: str | None = None

    for heading, body, emails in _section_blocks(soup):
        combined = f"{heading} {body}".strip()
        if not body:
            continue
        if _WRITTEN_COMMENT_RE.search(combined) and not _SUPPLEMENTAL_RE.search(heading):
            written_parts.append(body)
            if written_email is None and emails:
                written_email = emails[0]
        elif _SUPPLEMENTAL_RE.search(combined):
            supplemental_parts.append(body)
        elif _IN_PERSON_RE.search(heading) or (not in_person_parts and _IN_PERSON_RE.search(body)):
            in_person_parts.append(body)
        if fallback_comment_email is None and emails and _EMAIL_CONTEXT_RE.search(combined):
            fallback_comment_email = emails[0]

        if _PARKING_RE.search(body):
            for sentence in re.split(r"(?<=[.!?])\s+", body):
                if _PARKING_RE.search(sentence) and sentence not in parking_parts:
                    parking_parts.append(sentence)

    if written_email is None and written_parts and fallback_comment_email is not None:
        written_email = fallback_comment_email

    written_text = _clean(" ".join(dict.fromkeys(written_parts))) or None
    written_accepted: bool | None = True if (written_text and (written_email or written_comment_url)) else None

    return ExtractedParticipation(
        meetings_page_url=page_url,
        meeting_notice_url=notice_url,
        in_person_instructions=_clean(" ".join(dict.fromkeys(in_person_parts))) or None,
        parking_instructions=_clean(" ".join(dict.fromkeys(parking_parts))) or None,
        written_comment_accepted=written_accepted,
        written_comment_email=written_email,
        written_comment_url=written_comment_url,
        written_comment_instructions=written_text,
        supplemental_info_instructions=_clean(" ".join(dict.fromkeys(supplemental_parts))) or None,
        facebook_url=facebook_url,
        youtube_url=youtube_url,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html-file", help="Path to a saved official meetings HTML page.")
    parser.add_argument("--page-url", required=True, help="Canonical URL of the official meetings page.")
    parser.add_argument("--notice-pdf-file", help="Optional path to a saved weekly meeting notice PDF.")
    parser.add_argument("--notice-pdf-url", help="Canonical URL of the weekly meeting notice PDF.")
    parser.add_argument("--year", type=int, help="Optional fallback year for MM/DD dates in the PDF.")
    args = parser.parse_args(argv)

    out: dict[str, Any] = {}
    if args.html_file:
        html = Path(args.html_file).read_text(encoding="utf-8", errors="replace")
        out["participation"] = asdict(extract_participation_instructions(html, args.page_url))

    if args.notice_pdf_file:
        import pypdf

        reader = pypdf.PdfReader(args.notice_pdf_file)
        pdf_text = "\n".join((page.extract_text() or "") for page in reader.pages)
        out["notice_schedule"] = asdict(
            parse_meeting_notice_pdf_text(pdf_text, year=args.year, source_url=args.notice_pdf_url)
        )

    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
