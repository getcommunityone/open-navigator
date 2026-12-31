"""Links that open ONE meeting's agenda, minutes or packet, found in a description (#5717).

Pure functions: no network and no database. They read the description of a YouTube video or an archive.org item.

``meeting_links(description, own_host=None)`` returns ``MeetingLink(url, document_type)``:

* **Hosts.** Only known meeting platforms (``PLATFORM_HOSTS``), government hosts (``.gov``, ``.mil``, a state's
  ``.us``) and the government's own website (``own_host``). A CivicPlus ``AgendaCenter/ViewFile`` path on any other
  host is left out: anyone can write that path. Shorteners, file-sharing sites and social networks are never
  returned, even when one is given as the government's website.
* **One meeting.** The address must have a shape that opens one meeting or one of its files. A front page, a list,
  a calendar, a video player or a cut-off address is left out. So is a link the words call the next or an earlier
  meeting's, and a file whose name says it is a form, a schedule, the latest one or a whole year's.
* **Document type.** ``agenda``, ``minutes`` or ``packet``, taken from the address, else from the words beside it
  (before the address, or a label after it on the same line). A folder name types a file only when the file is named
  by nothing but its date or number.
  ``None`` means the link opens one meeting's page or file and nothing says which of the three it is. Never guess it.
  A plain file (a PDF on a government site, say) is returned only when its type is known.

One description can't show that an address is a standing link (the same ``agenda.pdf``, replaced every week). Whoever
matches links to meetings has to drop an address that shows up for meetings on different dates.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from urllib.parse import SplitResult, unquote, unquote_plus, urlsplit, urlunsplit

AGENDA = "agenda"
MINUTES = "minutes"
PACKET = "packet"

PLATFORM_HOSTS = (
    "civicclerk.com",
    "legistar.com",
    "granicus.com",
    "iqm2.com",
    "boarddocs.com",
    "primegov.com",
    "civicweb.net",
    "escribemeetings.com",
    "novusagenda.com",
    "municodemeetings.com",
    "swagit.com",
    "boardbook.org",
    "eboardsolutions.com",
)

# Never a government's record: shorteners, file sharing, social networks and search.
NEVER_HOSTS = (
    "bit.ly",
    "bitly.com",
    "tinyurl.com",
    "t.co",
    "goo.gl",
    "ow.ly",
    "buff.ly",
    "rebrand.ly",
    "tiny.cc",
    "is.gd",
    "lnkd.in",
    "shorturl.at",
    "cutt.ly",
    "go.usa.gov",
    "1.usa.gov",
    "google.com",
    "forms.gle",
    "youtube.com",
    "youtu.be",
    "dropbox.com",
    "dropboxusercontent.com",
    "db.tt",
    "onedrive.live.com",
    "1drv.ms",
    "sharepoint.com",
    "box.com",
    "facebook.com",
    "fb.com",
    "fb.me",
    "instagram.com",
    "twitter.com",
    "x.com",
    "linkedin.com",
    "tiktok.com",
    "nextdoor.com",
    "zoom.us",
)

# Site builders: a government may have its own subdomain there, but the builder's bare domain is nobody's own site.
SITE_BUILDERS = (
    "wixsite.com",
    "weebly.com",
    "wordpress.com",
    "blogspot.com",
    "square.site",
    "godaddysites.com",
    "webs.com",
)

_STATES = (
    "al|ak|az|ar|ca|co|ct|de|dc|fl|ga|hi|id|il|in|ia|ks|ky|la|me|md|ma|mi|mn|ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|ok"
    "|or|pa|ri|sc|sd|tn|tx|ut|vt|va|wa|wv|wi|wy|pr|gu|vi|as|mp"
)
_GOVERNMENT_HOST = re.compile(rf"(?:\.gov|\.mil|\.(?:{_STATES})\.us)$")
# A domain many governments share: a state's own, or a service. A place's website there is a path, never the domain.
_STATE_DOMAIN_NAMES = (
    "alabama alaska arizona arkansas colorado delaware florida georgia hawaii idaho illinois iowa kansas louisiana "
    "maine maryland mass michigan minnesota mississippi missouri montana nebraska nevada ohio oklahoma oregon "
    "tennessee texas utah vermont virginia washington wisconsin wyoming"
)
SHARED_HOSTS = frozenset(
    {
        *(f"{state}.gov" for state in _STATES.split("|")),
        *(f"state.{state}.us" for state in _STATES.split("|")),
        *(f"{name}.gov" for name in _STATE_DOMAIN_NAMES.split()),
        "townweb.com",
    }
)
_HOST = re.compile(r"(?:[a-z0-9_-]+\.)+[a-z0-9-]+")

_ANCHOR = re.compile(
    r"""<a\b[^>]*?\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))[^>]*>(.*?)</a\s*>""",
    re.IGNORECASE | re.DOTALL,
)
_BLOCK_TAG = re.compile(
    r"</?(?:br|p|div|li|ul|ol|tr|table|h[1-6]|blockquote|hr)\b[^>]*>", re.IGNORECASE
)
_INLINE_TAG = re.compile(
    r"</?(?:a|b|i|u|s|em|strong|span|font|td|th|tbody|img|iframe|center|small|sup|sub|o:p)\b[^>]*>",
    re.IGNORECASE,
)
_INVISIBLE = re.compile("[\u200b\u200c\u200d\u2060\ufeff\x00\x01\x02]")
# Only whole entities: html.unescape would also turn "&section=" in an address into a section sign.
_ENTITY = re.compile(r"&(?:#\d+|#[xX][0-9a-fA-F]+|[a-zA-Z][a-zA-Z0-9]*);")
# An address, or the placeholder an HTML link was swapped for.
_ADDRESS = re.compile("\x01(\\d+)\x02|https?://[^\\s<>\"\x01]+", re.IGNORECASE)
_TRAILING = ".,;:!?'\"*|>}“”‘’«»–—•"
_TRACKING = re.compile(
    r"(?:utm_[a-z0-9_]+|fbclid|gclid|dclid|msclkid|yclid|mc_cid|mc_eid|_ga|_gl|_hsenc|_hsmi|igshid|mkt_tok)",
    re.IGNORECASE,
)

# Words beside a link.
_TIME_IN_MINUTES = re.compile(
    r"\b(?:\d+|one|two|three|four|five|ten|fifteen|thirty|few|per|within)[\s-]+minutes\b"
)
_BOTH_LABEL = re.compile(
    r"\b(?:agendas?\s*(?:and|&|/|,|\+)\s*minutes|minutes\s*(?:and|&|/|,|\+)\s*agendas?)\b"
)
# The words end by naming the link: "... Agenda:", "Minutes PDF:". That outranks anything earlier on the line.
_LABEL = re.compile(r"\b(agendas?|minutes)(?:\s+(?:html|pdf|link|document))?[^a-z0-9]*$")
_AGENDA_WORD = re.compile(r"\bagendas?\b")
_MINUTES_WORD = re.compile(r"\bminutes\b")
_MEETING_PACKET = re.compile(
    r"\b(?:agenda|meeting|council|board|commission|committee)\s+(?:meeting\s+)?packet\b|^\W*packet\b"
)
_AGENDA_ITEM = re.compile(r"\bagenda\s+items?\b")
_WORD = r"[\w'&-]+"
_BODY = rf"(?:{_WORD}\s+){{0,6}}"  # "City Council ", "Planning & Zoning Commission "
# "Last night's meeting" is the one recorded. "Last month's" and "the last Select Board meeting" are earlier ones.
_RECORDED = r"(?:night|evening|monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
_LAST = rf"last(?=(?:\s+(?!{_RECORDED}\b){_WORD}){{0,6}}\s+meeting)"
_OTHER = rf"(?:next|upcoming|previous|prior|{_LAST})"
_ANOTHER_MEETING = re.compile(
    rf"\b{_OTHER}\s+(?:{_BODY}meeting(?:'s|s'|s)?\s+|{_WORD}\s+)?(?:agenda|minutes|packet)\b"
    rf"|\b(?:agenda|minutes|packet)\s+(?:for|of|from)\s+(?:the\s+)?{_OTHER}\s+{_BODY}meeting\b"
    rf"|\b{_OTHER}\s+{_BODY}meeting(?:'s)?[^a-z0-9]*$"
)
# A label written after an address, on its own line: "<url> - Agenda", "<url> (Minutes)".
_LABEL_AFTER = re.compile(
    r"[ \t]*(?:[-–—|:]+[ \t]*|[(\[][ \t]*)?"
    r"((?:(?:next|upcoming|previous|prior|last)[ \t]+(?:meeting(?:['’]s)?[ \t]+)?)?"
    r"(?:meeting[ \t]+)?(?:agenda(?:[ \t]+packet)?|minutes|packet)(?:[ \t]+(?:pdf|html))?)"
    r"[ \t]*[)\]]?(?=[ \t]*(?:$|[\n|;,.]))",
    re.IGNORECASE,
)
# A plain file the words call the newest one, or the whole set, is replaced or isn't one meeting's.
_STANDING_FILE = re.compile(
    r"\b(?:latest|current|archived?)\b|\b(?:all|past)\s+(?:[\w']+\s+)?(?:agendas|minutes|meetings)\b"
)
_NOT_A_MEETING_FILE = re.compile(
    r"\b(?:forms?|requests?|templates?|schedules?|calendars?|polic(?:y|ies)|procedures?|guides?|guidelines|"
    r"instructions|bylaws|how to|application|sign up|dates|welcome|registration|bids?|reports?|presentations?|"
    r"items?)\b"
)
# The same in a file's name, where words run together ("AgendaRequestForm2026", lowercased by now).
_NOT_ONE_MEETING_NAME = re.compile(
    r"request|(?<!re)schedule(?!d)|calendar|template"
    r"|(?<!in)(?<!per)(?<!plat)(?<!uni)(?<!trans)(?<!con)(?<!re)form(?!a|er|ul)"
    r"|(?<!con)(?:latest|current)(?=agenda|minutes|meeting|packet)"
    r"|(?:agendas|meetings)\b"
)
_BARE_YEAR = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")
_MONTH = re.compile(
    r"january|february|march|april|june|july|august|september|october|november|december"
    r"|(?<![a-z])(?:jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)(?![a-z])"
)
# The only words a file named by its date may hold.
_DATE_WORD_LIST = (
    "january february march april may june july august september october november december "
    "jan feb mar apr jun jul aug sep sept oct nov dec "
    "monday tuesday wednesday thursday friday saturday sunday mon tue tues wed thu thur thurs fri sat sun "
    "st nd rd th"
)
_DATE_WORDS = frozenset(_DATE_WORD_LIST.split())
_DOCUMENT_FILE = re.compile(r"\.(?:pdf|docx?|rtf|odt)$")


@dataclass(frozen=True)
class MeetingLink:
    url: str
    document_type: str | None  # 'agenda' | 'minutes' | 'packet' | None (not said)


@dataclass(frozen=True)
class _Shape:
    """An address that opens one meeting or one of its files."""

    document_type: str | None = None  # what the address itself says
    needs_type: bool = False  # keep only when the address or the words say what it is
    plain_file: bool = False  # a file on a web server, not a meeting system's page


# --- hosts ---------------------------------------------------------------------------------------------------------


def _is_under(host: str, bases: tuple[str, ...]) -> bool:
    return any(host == b or host.endswith("." + b) for b in bases)


def host_of(address: str | None) -> str | None:
    """The host, without ``www.``, of a web address or a bare host name; None when there is none."""
    text = (address or "").strip()
    if not text:
        return None
    try:
        host = urlsplit(text if "//" in text else "//" + text).hostname
    except ValueError:
        return None
    host = (host or "").rstrip(".").removeprefix("www.")
    return host if _HOST.fullmatch(host) else None


def is_never_host(host: str) -> bool:
    """A shortener, file-sharing site or social network."""
    return _is_under(host, NEVER_HOSTS)


def own_website_host(address: str | None) -> str | None:
    """The host of a government's own website, or None when the address is a shared or never-used one."""
    host = host_of(address)
    if not host or is_never_host(host) or host in SITE_BUILDERS or host in SHARED_HOSTS:
        return None
    return host


# --- the words beside a link ---------------------------------------------------------------------------------------


def _words_before(before: str) -> str:
    """The words that introduce an address: the end of its own line, else of the line above."""
    lines = before.split("\n")
    line = lines[-1]
    if not re.search(r"[A-Za-z]", line):
        line = next((x for x in reversed(lines[:-1]) if x.strip()), "")
    sentences = [
        s for s in re.split(r"(?<=[.!?])\s+", line) if re.search(r"[A-Za-z]", s)
    ]
    return sentences[-1][-90:].lower() if sentences else ""


def _type_from_words(words: str) -> str | None:
    words = _TIME_IN_MINUTES.sub(" ", words.lower())
    if _BOTH_LABEL.search(words):
        return None
    label = _LABEL.search(words)
    if label:
        return MINUTES if label[1] == "minutes" else AGENDA
    agenda = bool(_AGENDA_WORD.search(words))
    minutes = bool(_MINUTES_WORD.search(words))
    if _MEETING_PACKET.search(words) or (agenda and re.search(r"\bpacket\b", words)):
        return PACKET
    if _AGENDA_ITEM.search(words) or agenda == minutes:  # neither, or both: not said
        return None
    return AGENDA if agenda else MINUTES


def _as_words(name: str) -> str:
    return re.sub(r"[^a-z]+", " ", name.lower()).strip()


def _named_by_its_date(name: str) -> bool:
    """"01-05.pdf", "january-5th-2026.pdf" or "5159": nothing in the name but a date or a number."""
    stem = _DOCUMENT_FILE.sub("", name)
    words = re.findall(r"[a-z]+", stem)
    return all(w in _DATE_WORDS for w in words) and bool(words or re.search(r"\d", stem))


def _type_from_path(path: str) -> str | None:
    """What the file name says, else (for a file named by its date) what its folders say."""
    parts = [unquote(p).lower() for p in path.split("/") if p]
    if not parts:
        return None
    folders = "/".join(parts[:-1]) if _named_by_its_date(parts[-1]) else ""
    for text in (parts[-1], folders):
        if "packet" in text:
            return PACKET
        agenda, minutes = "agenda" in text, "minutes" in text
        if agenda and minutes:
            return None
        if agenda or minutes:
            return AGENDA if agenda else MINUTES
    return None


# --- address shapes ------------------------------------------------------------------------------------------------


def _query(query: str) -> dict[str, str]:
    pairs = (p.partition("=") for p in query.split("&") if p)
    return {k.lower(): unquote_plus(v) for k, _, v in pairs}


def _has_number(q: dict[str, str], *keys: str) -> bool:
    return any(q.get(k, "").isdigit() for k in keys)


def _not_one_meetings(name: str) -> bool:
    """A form, a report, a schedule, the latest one or a whole year's: not one meeting's file."""
    words = _as_words(name)
    if any(p.search(words) for p in (_NOT_A_MEETING_FILE, _STANDING_FILE, _NOT_ONE_MEETING_NAME)):
        return True
    # "2025-minutes": the only number is a year and no month is named.
    stem = _DOCUMENT_FILE.sub("", name.lower())
    return bool(
        _BARE_YEAR.search(stem)
        and not re.search(r"\d", _BARE_YEAR.sub("", stem))
        and not _MONTH.search(stem)
    )


def _file_shape(name: str, path: str) -> _Shape | None:
    """A named file: kept only with a known type, and not when the name says it isn't one meeting's."""
    if _not_one_meetings(name):
        return None
    return _Shape(_type_from_path(path), needs_type=True, plain_file=True)


def _agenda_center(path: str, q: dict[str, str]) -> _Shape | None:
    """CivicPlus Agenda Center, on whatever domain the government uses."""
    m = re.search(
        r"/agendacenter/viewfile/(agenda|archivedagenda|minutes)/_\d{8}-\d+$", path
    )
    if not m:
        return None
    if q.get("packet", "").lower() == "true":
        return _Shape(PACKET)
    return _Shape(MINUTES if m[1] == "minutes" else AGENDA)


def _legistar(path: str, q: dict[str, str]) -> _Shape | None:
    if path.endswith("/view.ashx") and _has_number(q, "id"):
        kind = {"a": AGENDA, "m": MINUTES}.get(q.get("m", "").lower())
        return _Shape(kind) if kind else None  # other codes are attachments or calendar files
    if path.endswith("/meetingdetail.aspx") and _has_number(q, "id"):
        return _Shape()
    return None


def _civicclerk(path: str, q: dict[str, str]) -> _Shape | None:
    m = re.fullmatch(r"/event/\d+/files/(agenda|agendapacket|minutes)/\d+", path)
    if m:
        return _Shape({"agenda": AGENDA, "agendapacket": PACKET, "minutes": MINUTES}[m[1]])
    if re.fullmatch(r"/event/\d+(?:/(?:files|overview))?/?", path) or re.fullmatch(
        r"/v1/meetings/getmeetingfilestream\(fileid=\d+,plaintext=(?:false|true)\)", path
    ):
        return _Shape()
    return None


def _granicus(path: str, q: dict[str, str]) -> _Shape | None:
    if path in ("/agendaviewer.php", "/generatedagendaviewer.php"):
        return _Shape(AGENDA) if _has_number(q, "clip_id", "event_id", "meeting_id") else None
    if path == "/minutesviewer.php":
        return _Shape(MINUTES) if _has_number(q, "clip_id", "event_id") or q.get("doc_id") else None
    if path == "/documentviewer.php" and q.get("file"):
        return _file_shape(q["file"], q["file"])
    return None


def _iqm2(path: str, q: dict[str, str]) -> _Shape | None:
    if path == "/citizens/fileopen.aspx" and _has_number(q, "id") and _has_number(q, "type"):
        # Type 14 is the agenda (172 of 172 labelled links in archive.org descriptions). Other codes need the words.
        return _Shape(AGENDA) if q["type"] == "14" else _Shape(needs_type=True)
    if path == "/citizens/detail_meeting.aspx" and _has_number(q, "id"):
        return _Shape()
    return None


def _boarddocs(path: str, q: dict[str, str]) -> _Shape | None:
    if path.endswith("/board.nsf/goto") and "open" in q and q.get("id"):
        return _Shape()
    if "/board.nsf/files/" in path and "/$file/" in path:
        return _file_shape(unquote(path.rsplit("/", 1)[-1]), path)
    return None


def _primegov(path: str, q: dict[str, str]) -> _Shape | None:
    if path == "/portal/meeting" and _has_number(q, "meetingtemplateid", "compiledmeetingdocumentfileid"):
        return _Shape()
    if path == "/public/compileddocument" and _has_number(q, "meetingtemplateid"):
        return _Shape()
    return _Shape() if re.fullmatch(r"/public/compileddocument/\d+", path) else None


def _civicweb(path: str, q: dict[str, str]) -> _Shape | None:
    m = re.fullmatch(r"/(?:filepro/documents|document)/\d+(?:/([^/]*))?", path)
    if m:
        name = unquote(m[1] or "")
        if _not_one_meetings(name):
            return None
        return _Shape(_type_from_path(name))
    if path == "/portal/meetinginformation.aspx" and _has_number(q, "id"):
        return _Shape()
    return None


def _escribe(path: str, q: dict[str, str]) -> _Shape | None:
    if path.endswith("/meeting.aspx") and q.get("id") and "item" not in q:
        return _Shape({"agenda": AGENDA, "postminutes": MINUTES}.get(q.get("agenda", "").lower()))
    if path.endswith("/filestream.ashx") and _has_number(q, "documentid"):
        return _Shape(needs_type=True)
    return None


def _novusagenda(path: str, q: dict[str, str]) -> _Shape | None:
    if path.endswith("/meetingview.aspx") and _has_number(q, "meetingid"):
        return _Shape({"agenda": AGENDA, "minutes": MINUTES}.get(q.get("doctype", "").lower()))
    if path.endswith("/displayagendapdf.ashx") and _has_number(q, "meetingid"):
        return _Shape(AGENDA)
    return None


def _municodemeetings(path: str, q: dict[str, str]) -> _Shape | None:
    return _Shape() if re.fullmatch(r"/bc-[^/]+/page/[^/]+", path) else None


def _swagit(path: str, q: dict[str, str]) -> _Shape | None:
    m = re.fullmatch(r"/videos/\d+/(agenda|minutes)", path)
    return _Shape(m[1]) if m else None


def _boardbook(path: str, q: dict[str, str]) -> _Shape | None:
    # robots.txt disallows the download, viewer and /Documents/ paths, so only these two pages are linked.
    m = re.fullmatch(r"/public/(agenda|minutes)/\d+", path)
    return _Shape(m[1]) if m and _has_number(q, "meeting") else None


def _eboard(path: str, q: dict[str, str]) -> _Shape | None:
    if path == "/sb_meetings/viewmeeting.aspx" and _has_number(q, "s") and _has_number(q, "mid"):
        return _Shape(MINUTES if q.get("t") == "1" else AGENDA)
    return None


_PLATFORM_SHAPES = {
    "civicclerk.com": _civicclerk,
    "legistar.com": _legistar,
    "granicus.com": _granicus,
    "iqm2.com": _iqm2,
    "boarddocs.com": _boarddocs,
    "primegov.com": _primegov,
    "civicweb.net": _civicweb,
    "escribemeetings.com": _escribe,
    "novusagenda.com": _novusagenda,
    "municodemeetings.com": _municodemeetings,
    "swagit.com": _swagit,
    "boardbook.org": _boardbook,
    "eboardsolutions.com": _eboard,
}
_DOCUMENT_VIEW = re.compile(
    r"/(?:documentcenter/view|archivecenter/viewfile/item|showpublisheddocument)/\d+(?:/([^/]*))?(?:/\d+)?/?$"
)


def _plain_document(path: str, query: str, q: dict[str, str]) -> _Shape | None:
    """A document file on a government or meeting-platform host."""
    view = _DOCUMENT_VIEW.search(path)
    if view:
        return _file_shape(unquote(view[1] or ""), path)
    if path.endswith("/archive.aspx") and _has_number(q, "adid"):
        return _Shape(needs_type=True, plain_file=True)
    if not _DOCUMENT_FILE.search(path):
        return None
    name = unquote(path.rsplit("/", 1)[-1])
    # A file with no date or number in its address ("/docs/agenda.pdf", "/docs/march-agenda.pdf") is a standing link.
    # A year alone doesn't make it one meeting's ("/2026/agenda.pdf"): it takes another number, or a month's name.
    address = unquote(f"{path}?{query}")
    dated = re.search(r"\d", _BARE_YEAR.sub("", address)) or (_MONTH.search(name) and _BARE_YEAR.search(address))
    return _file_shape(name, path) if dated else None


def _shape(parts: SplitResult, host: str, own: str | None) -> _Shape | None:
    path = parts.path.lower()
    q = _query(parts.query)
    platform = next((b for b in PLATFORM_HOSTS if _is_under(host, (b,))), None)
    if not (platform or _GOVERNMENT_HOST.search(host) or (own and _is_under(host, (own,)))):
        return None
    centre = _agenda_center(path, q)
    if centre:
        return centre
    if platform:
        shape = _PLATFORM_SHAPES[platform](path, q)
    else:  # Legistar also runs on governments' own domains
        shape = _legistar(path, q)
    return shape or _plain_document(path, parts.query, q)


# --- reading a description -----------------------------------------------------------------------------------------


def _trim(url: str) -> str | None:
    """Drop the punctuation around an address. None when the address was cut off ("...")."""
    if url.rstrip(")]}\"'").endswith(("...", "…")):
        return None
    while url:
        last = url[-1]
        stray = (last == ")" and url.count("(") < url.count(")")) or (
            last == "]" and url.count("[") < url.count("]")
        )
        if not (stray or last in _TRAILING):
            break
        url = url[:-1]
    return url


def _addresses(description: str) -> list[tuple[str, str, str, str]]:
    """``(address, words before it, words of its HTML link, label after it)`` for each address, in order."""
    text = description
    for _ in range(2):  # some descriptions are escaped twice
        text = _ENTITY.sub(lambda m: html.unescape(m[0]), text)
    text = _INVISIBLE.sub("", text)
    links: list[tuple[str, str]] = []

    def swap(m: re.Match[str]) -> str:
        href = (m[1] or m[2] or m[3] or "").strip()
        words = _INLINE_TAG.sub(" ", _BLOCK_TAG.sub(" ", m[4]))
        if "://" in words:  # the link's text is the address itself
            words = ""
        links.append((href, " ".join(words.split())))
        return f"\x01{len(links) - 1}\x02"

    text = _ANCHOR.sub(swap, text)
    text = _INLINE_TAG.sub(" ", _BLOCK_TAG.sub("\n", text))
    matches = list(_ADDRESS.finditer(text))
    if not matches:
        return []
    ends = [0, *(m.end() for m in matches)]
    # gaps[i] is the text before address i; gaps[i + 1] is the text after it.
    gaps = [text[end : m.start()] for end, m in zip(ends, matches, strict=False)]
    gaps.append(text[ends[-1] :])
    before, after = _labels(gaps)
    found = []
    for i, m in enumerate(matches):
        address, words = links[int(m[1])] if m[1] is not None else (m[0], "")
        found.append((address, before[i], words, after[i]))
    return found


def _labels(gaps: list[str]) -> tuple[list[str], list[str]]:
    """Give a label written after an address to that address, and never to the next one.

    ``gaps`` is the text around the addresses, one more than there are addresses. Returns the words before and the
    label after each address. "<url> | Agenda <url>" could be either one's, so it goes to neither, unless the line's
    other labels show which way they are written.
    """
    count = len(gaps) - 1
    before, after = gaps[:count], [""] * count
    trailing = [False] * count
    for i in reversed(range(count)):
        label = _LABEL_AFTER.match(gaps[i + 1])
        if not label:
            continue
        rest = gaps[i + 1][label.end() :]
        runs_into_next = i + 1 < count and not rest.strip(" \t")
        if runs_into_next and not trailing[i + 1]:
            # "Agenda <url> Minutes <url>": the label before this address leads it, so this one leads the next.
            # "<url> - Agenda <url> - Minutes <url>" doesn't show that: that label could be the first address's.
            leads = _LABEL.search(_words_before(before[i])) and not (i and _LABEL_AFTER.match(before[i]))
            if leads:
                continue
        else:
            after[i] = label[1]
            trailing[i] = True
        if i + 1 < count:
            before[i + 1] = rest
    return before, after


def _link(address: str, before: str, link_words: str, after: str, own: str | None) -> MeetingLink | None:
    url = _trim(address)
    if not url or "\\" in url:
        return None
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").rstrip(".")
        parts.port  # noqa: B018 - raises on a port that isn't a number
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or "@" in parts.netloc:
        return None
    if not _HOST.fullmatch(host) or is_never_host(host):
        return None
    shape = _shape(parts, host, own)
    if not shape:
        return None
    beside, label = link_words.lower(), after.lower().replace("’", "'")
    lead = f"{_words_before(before)} {beside}".replace("’", "'").strip()
    if _ANOTHER_MEETING.search(lead) or _ANOTHER_MEETING.search(label):
        return None
    if shape.plain_file and (
        _STANDING_FILE.search(lead)
        or (not _LABEL.search(lead) and _NOT_A_MEETING_FILE.search(lead))
    ):
        return None
    kind = shape.document_type or _type_from_words(beside)
    if kind is None:  # a label before and a label after that disagree say nothing
        said = {_type_from_words(_words_before(before)), _type_from_words(label)} - {None}
        kind = said.pop() if len(said) == 1 else None
    if kind is None and shape.needs_type:
        return None
    query = "&".join(
        p for p in parts.query.split("&") if p and not _TRACKING.fullmatch(p.partition("=")[0])
    )
    clean = urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower(), parts.path, query, parts.fragment)
    )
    return MeetingLink(clean, kind)


def meeting_links(description: str | None, own_host: str | None = None) -> list[MeetingLink]:
    """The links in ``description`` that open one meeting's agenda, minutes or packet, each address once.

    ``own_host`` is the government's website (a host or a full address).
    """
    if not description:
        return []
    own = own_website_host(own_host)
    links: dict[str, MeetingLink] = {}
    for address, before, link_words, after in _addresses(description):
        link = _link(address, before, link_words, after, own)
        if link and (link.url not in links or links[link.url].document_type is None):
            links[link.url] = link
    return list(links.values())
