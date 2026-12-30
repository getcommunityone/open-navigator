"""Classify a government website's links by what they lead to, by rules in code (#3051).

The meeting-source survey already reads each government's homepage and meeting pages. The
same links also say where the government lists its officials, staff, boards, local laws and
municipal code, so they are saved during that one visit instead of a second crawl. The kind
comes from the link text and the URL only. No model is called and no extra page is read.

Kinds:

* ``officials``    mayor, council, commissioners, supervisors, elected officials, school board members
* ``directory``    staff or department directory (CivicPlus ``Directory.aspx``)
* ``bodies``       boards and commissions, committees, planning commission
* ``legislation``  ordinances, resolutions, legislation search (Legistar ``Legislation.aspx``)
* ``code``         municipal or county code (Municode, American Legal, eCode360, Code Publishing, ...)
* ``public_comment`` how a resident takes part: the public-comment page, a request-to-speak or speaker-card form,
  an eComment portal (#2278). Only the government's own link is recorded; nothing is inferred when none is published.
* ``meeting_documents`` agendas, minutes or packets on an outside host that is not a known meeting platform (#4371),
  for example PowerDMS. The link is kept so the host can be counted; the host itself is never fetched.
* ``agenda_page``  a page on the government's own site that holds its agenda or minutes files (#4379). The page we just
  read is what is saved, not the files on it.
* ``permits``, ``business_license``, ``trash``, ``short_term_rental`` the government's own page for that service (#5588).
  Read separately from the kinds above, so a link can hold one of those kinds and a service, and nothing about the kinds
  above changes. Only a general page counts: the link's words must all be ones a general page uses, so "Building
  Permits" is kept and "Raffle Permit" is not. The page must be on the government's own site.

Links that are really news, jobs, forms, bill payment, agendas and minutes (already meeting
sources), calendars or social media match nothing.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from scrapers.discovery.meeting_source_fingerprints import classify_url, same_site
from scrapers.platforms.dates import find_date, url_date
from scrapers.state_directories.crawl import is_government_host

# Services a resident asks about (#5588): the same names as ``public_service_link.service``.
SERVICE_KINDS = ("permits", "business_license", "trash", "short_term_rental")
KINDS = ("officials", "directory", "bodies", "legislation", "code", "public_comment", "meeting_documents", "agenda_page",
         *SERVICE_KINDS)
MAX_PER_KIND = 10
MAX_TEXT = 200

_CODE_HOSTS = (
    "library.municode.com", "municode.com", "codelibrary.amlegal.com", "amlegal.com", "ecode360.com",
    "codepublishing.com", "elaws.us", "library.qcode.us", "qcode.us", "sterlingcodifiers.com",
    "openlawlib.org", "openlaw.org", "generalcode.com",
)
_SOCIAL_HOSTS = (
    "facebook.com", "fb.com", "twitter.com", "x.com", "instagram.com", "linkedin.com", "nextdoor.com",
    "tiktok.com", "pinterest.com", "youtube.com", "youtu.be", "flickr.com", "vimeo.com",
)
_SKIP_EXTENSIONS = (
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".jpg", ".jpeg", ".png", ".gif", ".svg",
    ".zip", ".mp3", ".mp4", ".ics",
)

# Words that make a link something else, even when it also names a council or a board.
_NEGATIVE = re.compile(
    r"\b(news|newsletters?|press|releases?|jobs?|careers?|employment|hiring|openings?|vacanc(?:y|ies)|"
    r"contact (?:us|the|form)|contactus|pay|payments?|bills?|billing|utilit(?:y|ies)|calendars?|events?|"
    r"agendas?|minutes|meetings?|videos?|watch|livestream|live stream|packets?|"
    r"apply|applications?|forms?|register|registration|donate|volunteer|subscribe|sign ?up|login|log in|"
    r"proclamations?|faq|search results|privacy|accessibility|sitemap|"
    r"arts council|youth council|student council|garden club|proposed|public notices?|maps?)\b",
    re.IGNORECASE,
)

# How to take part in a meeting (#2278). Checked before the negative words, because these links often say
# "meeting", "form" or "sign up". The words must be in the link text, or an unmistakable path segment.
_PUBLIC_COMMENT_TEXT = re.compile(
    r"\bpublic (?:comments?|participation|input|forum)\b|\b(?:citizen|resident|audience) (?:comments?|participation)\b|"
    r"\brequest to (?:speak|address)\b|\bspeaker (?:cards?|request|sign[- ]?up|registration)\b|"
    r"\b(?:sign[- ]?up|register) to (?:speak|comment)\b|\bcomment cards?\b|\be-?comments?\b|"
    r"\b(?:speak|comment|testify) at (?:a|an|the|our) (?:\w+ )?(?:meetings?|hearings?)\b|"
    r"\baddress(?:ing)? (?:the )?(?:city |town |county |village )?(?:council|commission|board)\b|"
    r"\bhow to (?:speak|comment|participate|take part)\b",
    re.IGNORECASE,
)
_PUBLIC_COMMENT_PATH = re.compile(r"(?:^|/)(?:public-?comments?|ecomments?|request-?to-?speak|speaker-?cards?)(?:/|$|\.)",
                                  re.IGNORECASE)
# A public-comment link that is really a news item, a past meeting's record, or a comment on one document.
_PUBLIC_COMMENT_NOT = re.compile(
    r"\b(?:news|press|minutes|agendas?|video|results?|summary|report|received|submitted|archive|period|"
    r"draft|proposed|plan|study|survey|notice)\b",
    re.IGNORECASE,
)

# Agendas and minutes kept on somebody else's site (#4371). "Minutes" as a length of time is not a record.
_MEETING_DOCUMENT = re.compile(r"\b(?:agendas?|minutes|(?:agenda|meeting|board|council) packets?)\b", re.IGNORECASE)
_MINUTES_AS_TIME = re.compile(r"\b(?:\d+|few|five|ten|fifteen|thirty|last|under|in|within)[ -]+minutes\b", re.IGNORECASE)
# Hosts that keep a government's documents of every sort (policies, forms, agendas). A bare link to one of these counts
# when the page it is on is the agendas page, since the link often says only "click here".
_DOCUMENT_VAULT_HOSTS = (
    "powerdms.com", "laserfiche.com", "docs.google.com", "drive.google.com", "dropbox.com", "box.com", "sharepoint.com",
    "onedrive.live.com", "1drv.ms", "issuu.com", "scribd.com",
)
# A link that shares, translates, edits or searches for a page is not where the documents are kept.
_NOT_A_DOCUMENT_HOST = (
    "google.com", "translate.goog", "addtoany.com", "sharethis.com", "adobe.com", "bing.com", "reddit.com",
)
_NOT_A_DOCUMENT_PATH = re.compile(r"/(?:security|login|signin|sign-in|share|sharer|sharing|intent|submit)(?:[/.?]|$)", re.IGNORECASE)
_IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".gif", ".svg", ".mp3", ".mp4", ".ics")
_NEWS_PATH = re.compile(r"/(?:19|20)\d\d/\d\d/(?:\d\d/)?[^/.]+(?:\.html?)?/?$|/news/|/article[s_]?/", re.IGNORECASE)
_CALENDAR_PATH = re.compile(r"/(?:calendar|events?)(?:/|\.|$)", re.IGNORECASE)
# An agenda link that is a template, a plan or a slogan rather than a meeting's record.
_NOT_A_RECORD = re.compile(r"\b(?:templates?|samples?|for success|strategic|action plan)\b", re.IGNORECASE)
_NEWS_PATH_OWN = re.compile(r"/news/|/article[s_]?/", re.IGNORECASE)
_DOCUMENT_EXTENSIONS = (".pdf", ".doc", ".docx", ".rtf", ".odt")
_NEWS_HOSTS = ("patch.com", "al.com", "substack.com", "newsbreak.com", "msn.com")
_FORM_TEXT = re.compile(r"\b(?:forms?|apply|applications?|register|registration|submit|polic(?:y|ies)|survey)\b", re.IGNORECASE)

_DATED_POST = re.compile(r"^/(?:19|20)\d\d/\d\d/")
# A language switch (?oc_lang=es, ?lang=fr, Google Translate) repeats a page in another language.
_LANG_QUERY = re.compile(r"(?:^|&)(?:oc_lang|lang|language|hl|_x_tr_tl)=", re.IGNORECASE)
_LANG_TEXT = re.compile(r"preferred language|\btranslate\b", re.IGNORECASE)

_CODE_TEXT = re.compile(
    r"\bcode of (?:ordinances|laws)\b|\b(?:municipal|city|town|county|village|borough|township|codified|"
    r"revised|zoning) code(?! enforcement)\b|\bcodified ordinances\b|\bmunicode\b|\becode ?360\b|"
    r"\bamerican legal\b|\bcode publishing\b|\bopen law library\b",
    re.IGNORECASE,
)
_LEGISLATION = re.compile(
    r"\bordinances?\b|\bresolutions?\b|\blegislation\b|\blegislative (?:search|history|actions?|records?)\b|"
    r"\blocal laws\b",
    re.IGNORECASE,
)
_DIRECTORY = re.compile(
    r"\b(?:staff|employee|department|departments|contact|personnel|phone|city|county|town|village|"
    r"government) directory\b|\bdirectory (?:of|for) (?:staff|departments|employees|city|county)\b|"
    r"\bdirectory aspx\b|^directory$",
    re.IGNORECASE,
)
_BODIES = re.compile(
    r"\bboards?,? (?:and |& )?commissions?\b|\bcommissions? (?:and|&) (?:boards?|committees?)\b|"
    r"\bcommittees?\b|\badvisory (?:boards?|committees?|commissions?|councils?)\b|"
    r"\bplanning (?:commission|board)\b|\bzoning (?:commission|board)\b|\bboard of adjustment\b|"
    r"\bboards\b|\bcommissions\b",
    re.IGNORECASE,
)
_OFFICIALS = re.compile(
    r"\bmayors?\b|\b(?:city|town|village|common|borough|county|township) (?:council|commission(?:ers?)?|board)\b|"
    r"\bcouncil ?(?:members?|persons?|man|woman)\b|\bcouncil\b|\bcommissioners?\b|\bboard of (?:commissioners|"
    r"supervisors|selectmen|trustees|aldermen|education)\b|\bselect ?board\b|\bselectmen\b|"
    r"\bsupervisors\b|\bcounty executive\b|\belected (?:officials?|leaders?|representatives?)\b|"
    r"\b(?:board|school board|trustees) members?\b|\bschool board\b|\bboard of trustees\b|\btrustees\b|"
    r"\baldermen\b|\balderpersons?\b|\bgoverning body\b",
    re.IGNORECASE,
)


def _words(text: str) -> frozenset[str]:
    return frozenset(text.split())


# Service pages (#5588). A label counts only when it names the service and every other word is in these lists, so a page
# about one permit, one event or one day is left out without having to list every such thing.
_ANY_LABEL_WORDS = _words(
    "a an and the to for of or in on at our your my all other how do does i we you need is get getting obtain obtaining "
    "apply applying application applications form forms fee fees info information requirements general online portal "
    "center office department departments dept division services service page program city town village borough township "
    "county parish municipal resident residents"
)
_SERVICE_LABELS: dict[str, tuple[re.Pattern[str], frozenset[str]]] = {
    "permits": (
        re.compile(r"\bpermit(?:s|ting)?\b"),
        _words("permit permits permitting building construction development planning zoning land use inspection "
               "inspections license licenses licensing code enforcement safety residential commercial"),
    ),
    "business_license": (
        re.compile(r"\bbusiness (?:permits? (?:and )?)?licen[cs]\w*|\bbusiness (?:registration|tax (?:receipt|certificate)s?)\b|"
                   r"\boccupational licen[cs]\w*|\blicen[cs]\w* (?:a|your|my) business\b"),
        _words("business businesses license licenses licence licences licensing registration permit permits tax receipt "
               "receipts certificate certificates occupational local new renew renewal renewals start starting"),
    ),
    "trash": (
        re.compile(r"\b(?:trash|garbage|refuse|rubbish|solid waste|sanitation)\b|\bwaste (?:collection|pick ?up|management)\b"),
        _words("trash garbage refuse rubbish solid waste sanitation recycling recycle recyclables yard green household "
               "curbside residential collection collections pickup pick up schedule schedules day days removal disposal "
               "management compost"),
    ),
    "short_term_rental": (
        re.compile(r"\bshort ?term (?:vacation )?rentals?\b|\bvacation rentals?\b"),
        _words("short term vacation rental rentals home homes license licenses licensing permit permits registration "
               "register ordinance ordinances rules regulations"),
    ),
}
# A page about one event, a news item, a calendar entry, the staff or a file, whatever its link says.
_NOT_A_SERVICE_PATH = re.compile(
    r"civicalerts|/calendar|/events?(?:[/.-]|$)|special-?events?|/news|/posts?/|/blog|/jobs?(?:/|$)|raffle|bulk|holiday|"
    r"christmas|/police|/parks?(?:[/-]|$)|/meet-|[/-]staff|[/-]team(?:[/-]|$)|/documentcenter/|/wp-content/|/files?/",
    re.IGNORECASE,
)
_LANG_PATH = re.compile(r"^/(?:es|fr|zh|vi|ko|ru|pt|ht|tl|hmn)(?:-[a-z]{2,4})?(?:/|$)", re.IGNORECASE)
_OPENS_ELSEWHERE = re.compile(r"\(?\b(?:link )?opens? (?:in|a|external)\b.*$|\(external[^)]*\)?", re.IGNORECASE)


@dataclass(frozen=True)
class PageLink:
    kind: str
    url: str
    link_text: str
    found_on: str
    same_site: bool


def _slug(url: str) -> str:
    path = urlsplit(url).path
    return re.sub(r"[-_/.+]|%20|%2f", " ", path.lower()).strip()


def _host(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    return host.removeprefix("www.")


def _host_in(host: str, names: Iterable[str]) -> bool:
    return any(host == n or host.endswith("." + n) for n in names)


def classify_link(url: str, text: str) -> str | None:
    """The kind of page ``url`` (with link ``text``) leads to, or ``None``."""
    if not url.lower().startswith(("http://", "https://")):
        return None
    host = _host(url)
    path = urlsplit(url).path.lower()
    if _host_in(host, _SOCIAL_HOSTS) or path.endswith(_SKIP_EXTENSIONS):
        return None
    if _DATED_POST.search(path):
        return None  # a WordPress news post (/2026/03/04/...), not a section of the site
    if _LANG_QUERY.search(urlsplit(url).query) or _LANG_TEXT.search(text):
        return None
    if _host_in(host, _CODE_HOSTS):
        # A publisher's /documents/ area holds minutes and attachments, not the code itself.
        return None if "/documents/" in path else "code"
    text = " ".join(text.split()).lower()
    slug = _slug(url)
    if (_PUBLIC_COMMENT_TEXT.search(text) or _PUBLIC_COMMENT_PATH.search(path)) and not _PUBLIC_COMMENT_NOT.search(text):
        return "public_comment"
    if _CODE_TEXT.search(text) or _CODE_TEXT.search(slug):
        return None if _NEGATIVE.search(text) else "code"
    if classify_url(url) and "legislation" not in path:
        return None  # a meeting platform: already recorded as a meeting source
    # A Legistar legislation search is legislation even though the host is a meeting platform.
    legistar_legislation = "legistar.com" in host and "legislation" in path
    hay = f"{text} | {slug}"
    if _NEGATIVE.search(text) or (_NEGATIVE.search(slug) and not legistar_legislation):
        return None
    if re.search(r"\bcommittees?\b", text) and not legistar_legislation:
        return "bodies"  # "Ordinance Committee Members" is a body, not legislation
    if legistar_legislation or _LEGISLATION.search(hay):
        return "legislation"
    if _DIRECTORY.search(text) or _DIRECTORY.search(slug):
        return "directory"
    if _BODIES.search(hay):
        return "bodies"
    if _OFFICIALS.search(hay):
        return "officials"
    return None


def _label_words(text: str) -> list[str]:
    """A link's words: lower case, "&" as "and", "pick-up" as two words, no "(opens in a new tab)"."""
    text = _OPENS_ELSEWHERE.sub(" ", text).replace("&", " and ").replace("\u2019", "'").lower()
    return re.sub(r"[^\w']+|_", " ", text.replace("'s ", " ")).split()


def service_kinds(url: str, text: str) -> list[str]:
    """The services (``SERVICE_KINDS``) whose general page ``url`` (with link ``text``) is, usually none (#5588).

    Whether the page is on the government's own site is the caller's check: this one reads the words and the address.
    """
    parts = urlsplit(url)
    path = parts.path.lower()
    if parts.scheme.lower() not in ("http", "https") or path.endswith(_SKIP_EXTENSIONS):
        return []
    if _host_in(_host(url), _SOCIAL_HOSTS) or classify_url(url):
        return []
    if _NEWS_PATH.search(path) or _CALENDAR_PATH.search(path) or _NOT_A_SERVICE_PATH.search(path):
        return []
    if _LANG_QUERY.search(parts.query) or _LANG_TEXT.search(text) or _LANG_PATH.search(path):
        return []
    words = _label_words(text)
    label = " ".join(words)
    return [
        kind for kind, (names_it, allowed) in _SERVICE_LABELS.items()
        if names_it.search(label) and all(w in allowed or w in _ANY_LABEL_WORDS for w in words)
    ]


def _service_detail(kind: str, text: str) -> int:
    """How many words narrow the label: none for "Permits", one for "Building Permits". Fewer is more general."""
    named = _SERVICE_LABELS[kind][0].sub(" ", " ".join(_label_words(text)))
    return sum(w not in _ANY_LABEL_WORDS for w in named.split())


def is_outside_meeting_document(url: str, text: str, page_url: str, site_url: str) -> bool:
    """``url`` is an agenda, minutes or packet link on an outside host we have no meeting platform for (#4371).

    A PDF or Word file counts (it is the agenda itself); a picture, a news story and a language switch don't.
    """
    if not url.lower().startswith(("http://", "https://")) or same_site(url, site_url) or same_site(url, page_url):
        return False
    host = _host(url)
    parts = urlsplit(url)
    if parts.path.lower().endswith(_IMAGE_EXTENSIONS) or _NEWS_PATH.search(parts.path) or _host_in(host, _NEWS_HOSTS):
        return False
    if _LANG_QUERY.search(parts.query) or _LANG_TEXT.search(text):
        return False
    vault = _host_in(host, _DOCUMENT_VAULT_HOSTS)
    if not host or _host_in(host, _SOCIAL_HOSTS) or _host_in(host, _CODE_HOSTS) or classify_url(url):
        return False
    if not vault and (_host_in(host, _NOT_A_DOCUMENT_HOST) or _NOT_A_DOCUMENT_PATH.search(urlsplit(url).path)):
        return False
    if is_government_host(host):
        return False  # the government's second address, or another government's site: not a document vendor
    words = _MINUTES_AS_TIME.sub(" ", text)
    if _MEETING_DOCUMENT.search(words) or _MEETING_DOCUMENT.search(_slug(url)):
        return True
    if not vault or "/forms/" in parts.path or _FORM_TEXT.search(text):
        return False
    return _MEETING_DOCUMENT.search(_slug(page_url)) is not None


@dataclass(frozen=True)
class AgendaFile:
    """One link that is an agenda or minutes file (or a dated link to one) on a government's own site (#4379, #4572)."""

    url: str
    text: str
    when: date | None  # the date written in the link text or its address, if any
    is_file: bool


def agenda_file(url: str, text: str, page_url: str, site_url: str) -> AgendaFile | None:
    """``url`` (with link ``text``) as an agenda or minutes file on the government's own site, or None.

    A link counts when it is a file, or has a date, and its words, its address or the page's own address say agenda or
    minutes. A menu link to "Agendas" is neither, and neither are a calendar, a news story, a form or a template.
    """
    if not same_site(url, site_url) and not same_site(url, page_url):
        return None
    page_says = _MEETING_DOCUMENT.search(_slug(page_url)) is not None
    path = urlsplit(url).path.lower()
    if (path.endswith(_IMAGE_EXTENSIONS) or _NEWS_PATH_OWN.search(path) or _CALENDAR_PATH.search(path)
            or classify_url(url) or _FORM_TEXT.search(text) or _NOT_A_RECORD.search(text)):
        return None
    is_file = path.endswith(_DOCUMENT_EXTENSIONS) or "/documentcenter/view/" in path
    when = find_date(text) or url_date(url)
    named = (_MEETING_DOCUMENT.search(_MINUTES_AS_TIME.sub(" ", text))
             or _MEETING_DOCUMENT.search(_MINUTES_AS_TIME.sub(" ", _slug(url))))
    if not ((is_file and named) or (when and (named or page_says) and (is_file or named))):
        return None
    return AgendaFile(url, text, when, is_file)


def agenda_page(nodes: Iterable[tuple[str, str]], page_url: str, site_url: str) -> PageLink | None:
    """The page itself, when its ``(url, text)`` links include agenda or minutes files on the government's own site (#4379).

    One such link is enough only on a page whose address says agendas or minutes; any other page needs two, so a home
    page that links one agenda isn't taken for the agendas page. The saved text is the newest dated file's, so a stale
    page shows.
    """
    page_says = _MEETING_DOCUMENT.search(_slug(page_url)) is not None
    best: tuple[date, str] | None = None
    hits: set[str] = set()
    for url, text in nodes:
        link = agenda_file(url, text, page_url, site_url)
        if link is None:
            continue
        hits.add(url)
        found = (link.when or date.min, text)
        if best is None or found[0] > best[0]:
            best = found
    if best is None or len(hits) < (1 if page_says else 2):
        return None
    return PageLink("agenda_page", page_url.split("#", 1)[0], best[1][:MAX_TEXT], page_url, True)


def link_base(soup: BeautifulSoup, page_url: str) -> str:
    """The address a page's relative links start from: its own ``<base href>`` when it has one, else the page (#5588).
    Without it, "government/code.php" on /government/agendas.php became /government/government/code.php."""
    node = soup.find("base", href=True)
    try:
        base = urljoin(page_url, str(node["href"]).strip()) if node else page_url
    except ValueError:  # malformed address
        return page_url
    return base if base.lower().startswith(("http://", "https://")) else page_url


def extract_page_links(html: str, page_url: str, site_url: str) -> list[PageLink]:
    """Every classifiable link on one page (not yet ranked or capped)."""
    found: dict[tuple[str, str], PageLink] = {}
    nodes: list[tuple[str, str]] = []
    soup = BeautifulSoup(html, "html.parser")
    base = link_base(soup, page_url)
    for node in soup.find_all("a"):
        href = node.get("href")
        if not isinstance(href, str) or not href.strip() or href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        url = urljoin(base, href.strip()).split("#", 1)[0]
        if url.rstrip("/") == page_url.rstrip("/"):
            continue
        text = " ".join(node.get_text(" ", strip=True).split())
        if not text:
            text = " ".join(str(node.get("title") or node.get("aria-label") or "").split())
        nodes.append((url, text))
        if same_site(url, site_url):
            for service in service_kinds(url, text):
                found.setdefault((service, url), PageLink(service, url, text[:MAX_TEXT], page_url, True))
        kind = classify_link(url, text)
        if kind is None and is_outside_meeting_document(url, text, page_url, site_url):
            kind = "meeting_documents"
        if kind is None:
            continue
        key = (kind, url)
        existing = found.get(key)
        if existing is None or (not existing.link_text and text):
            found[key] = PageLink(kind, url, text[:MAX_TEXT], page_url, same_site(url, site_url))
    page = agenda_page(nodes, page_url, site_url)
    if page is not None:
        found[(page.kind, page.url)] = page
    return list(found.values())


def select_links(links: Iterable[PageLink], per_kind: int = MAX_PER_KIND) -> list[PageLink]:
    """Best ``per_kind`` links of each kind: the government's own site first (not for ``code``,
    which is usually off-site), then shorter paths. A service's most general page comes first (#5588)."""
    unique: dict[tuple[str, str], PageLink] = {}
    for link in links:
        unique.setdefault((link.kind, link.url), link)
    out: list[PageLink] = []
    for kind in KINDS:
        group = [lk for lk in unique.values() if lk.kind == kind]

        def rank(lk: PageLink, kind: str = kind) -> tuple[int, int, int, str]:
            if kind in SERVICE_KINDS:
                return (_service_detail(kind, lk.link_text), len(urlsplit(lk.url).path), 0, lk.url)
            off_site = 0 if kind == "code" else int(not lk.same_site)
            parts = urlsplit(lk.url)
            return (off_site, len((parts.path or "/").rstrip("/")), len(parts.query), lk.url)

        out += sorted(group, key=rank)[:per_kind]
    return out
