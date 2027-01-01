"""The members a council, commission or board page lists, by rules in code (#3052).

:func:`governing_body_members` reads one page of a government's own governing body ("City Council", "Board of
Commissioners") and returns each member's name and seat. It needs all of this, and otherwise returns nothing:

* the page's heading names the governing body itself, not a youth, arts or advisory council, a news item or an agenda;
* a name and an elected seat stand next to each other: a ``Name | Title`` table row, two lines in a row in either order,
  ``Name / Position: Council Member - Place 2``, or one line ("Council Member Ann Lee", "Ann Lee, Mayor");
* at least three different people are found, since a governing body has at least three.

Lines under "Former", "Past" or "Previous" are left out. An email is kept only when it carries the member's own last
name. A phone is never taken here: council pages often print a member's own number.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import unquote, urljoin, urlsplit

from bs4 import BeautifulSoup

MIN_MEMBERS = 3
MAX_MEMBERS = 60

_BODY = (
    r"(?:(?:city|town|village|borough|county|township|common|metro|municipal|parish) (?:council|commission(?:ers)?|board)"
    r"|(?:board|court) of (?:county |city |town |township )?(?:commissioners|trustees|select(?:men|persons|board)?|supervisors|"
    r"ald[ae]r(?:men|persons))|select ?board|council ?members|city commissioners|county commissioners|commissioners court"
    r"|police jury|fiscal court|quorum court|council|commissioners|supervisors|trustees|board members)"
)
# A page of a government's officials. It may list staff as well: only the elected seats on it are read.
_OFFICIALS = re.compile(
    r"^\W*(?:(?:your|our|the|[A-Z][\w'.-]*) ){0,3}(?:elected|city|town|township|village|borough|county|local|public)? ?officials\W*$",
    re.IGNORECASE,
)
_GOVERNING = re.compile(
    rf"^\W*(?:meet |your |the |our |about )*(?:mayor\W*(?:and |& ?|/ ?)?(?:the )?)?{_BODY}(?:\W+members?)?\W*$",
    re.IGNORECASE,
)
# "Mountain Brook City Council", "City Council of Sampleton": the place's name around the body's.
_GOVERNING_WITH_PLACE = re.compile(
    rf"^\W*(?:(?:[A-Z][\w'.-]*|of|the|and|&) ){{0,5}}{_BODY}(?: of(?: [A-Z][\w'.-]*){{1,4}})?(?:\W+members?)?\W*$", re.IGNORECASE
)
_OTHER_BODY = re.compile(
    r"\b(?:youth|student|teen|junior|arts?|cultural|historic(?:al)?|advisory|planning|zoning|library|park|recreation|school|"
    r"education|health|tourism|senior|aging|former|past|previous|history|agendas?|minutes|meetings?|news|election|candidates?|"
    r"adjustment|appeals?|housing|safety|regional|governments|chambers?|rules|calendar|vacanc(?:y|ies)|goals|priorities|"
    # A utility's or an authority's board sits on many a city's site, and is not the council (#5944).
    r"utility|utilities|authority|water (?:and|&|board)|sewer|sanitation|electric|transit|airport|hospital|redevelopment)\b",
    re.IGNORECASE,
)
_PAST_HEADING = re.compile(r"^\W*(?:former|past|previous|prior|historical|history of)\b", re.IGNORECASE)

_SEAT = r"(?:ward|district|place|seat|position|post|precinct|division|zone|group|at[- ]large)"
_SEAT_TAIL = rf"(?:[\s,;:(\-\u2013\u2014/]+(?:(?:council |commission )?{_SEAT})(?:[\s#.]*(?:no\.? ?)?[\w]{{1,6}})?\)?)*"
_ROLE = (
    r"(?:(?:vice|deputy|acting|interim)[ -])?mayor(?:[ -]pro[ -]?tem(?:p|pore)?\.?)?"
    r"|(?:(?:city|town|village|county|borough|township) )?council(?:[ -]?(?:member|man|woman|person)|l?or)(?: at[- ]large)?"
    r"|council (?:vice )?(?:president|chair(?:man|woman|person)?)(?:[ -]pro[ -]?tem(?:p|pore)?\.?)?"
    r"|(?:council )?(?:vice[ -])?president(?:[ -]pro[ -]?tem(?:p|pore)?\.?)?"
    r"|ald(?:er|ra)(?:man|woman|person)"
    r"|(?:(?:city|county|town|township) )?commissioner|commission (?:vice[ -])?chair(?:man|woman|person)?"
    r"|(?:board )?(?:vice[ -])?chair(?:man|woman|person)?(?: of the board)?"
    r"|(?:(?:town|village|township) )?trustee|select(?:man|woman|person)|(?:(?:county|town|township) )?supervisor"
    r"|(?:select ?)?board member|council member"
)
_TITLE = re.compile(
    rf"^(?:{_SEAT}[\s#.]*[\w]{{1,6}}[\s,:\-\u2013\u2014]+)?(?:{_ROLE})(?:[\s,/&]+(?:and )?(?:{_ROLE}))?{_SEAT_TAIL}$", re.IGNORECASE
)
_SEAT_ONLY = re.compile(rf"^{_SEAT}[\s#.]*(?:no\.? ?)?(?:\d{{1,2}}|[IVX]{{1,4}}|[A-H]|one|two|three|four|five|six|seven|at[- ]large)$", re.IGNORECASE)
_HAS_SEAT = re.compile(rf"\b{_SEAT}\b", re.IGNORECASE)
_BARE_CHAIR = re.compile(r"^(?:vice[ -])?chair(?:man|woman|person)?$", re.IGNORECASE)
_BARE_PRESIDENT = re.compile(r"^(?:vice[ -])?president$", re.IGNORECASE)
_LEADER = re.compile(r"\b(?:mayor|president|supervisor)\b", re.IGNORECASE)
_LABELLED = re.compile(r"^(?:position|title|office|role)\s*:\s*(.+)$", re.IGNORECASE)
_INLINE_TITLE_FIRST = re.compile(rf"^((?:{_ROLE}){_SEAT_TAIL}?)[\s,:\-\u2013\u2014]+(.+)$", re.IGNORECASE)
_INLINE_SEAT_FIRST = re.compile(
    rf"^({_SEAT}[\s#.]*[\w]{{1,6}}[\s,:\-\u2013\u2014]+(?:{_ROLE}))[\s,:\-\u2013\u2014]+(.+)$", re.IGNORECASE
)
_INLINE_SEAT_ONLY = re.compile(rf"^({_SEAT}[\s#.]*(?:\d{{1,2}}|[IVX]{{1,4}}))\s*[,:\-\u2013\u2014]\s*(.+)$", re.IGNORECASE)
# A phone or an email printed after the seat ("Tony Alvarez, Deputy Mayor - 555-555-0100") is not part of it.
_CONTACT_TAIL = re.compile(r"[\s,;:|(\-\u2013\u2014]*(?:\(?\d{3}\)?[\s.-]*\d{3}[\s.-]*\d{4}|\S+@\S+).*$")
_INLINE_NAME_FIRST = re.compile(r"^([^,:|\u2013\u2014(]{4,50}?(?:,? (?:Jr|Sr|II|III|IV)\.?)?)\s*(?:,|:|\||\u2013|\u2014|\s-\s|\()\s*(.+?)\)?$")

_HONORIFIC = re.compile(r"^(?:the )?(?:hon(?:orable|\.)?|mr\.?|mrs\.?|ms\.?|dr\.?|rev\.?)\s+", re.IGNORECASE)
_NAME_TOKEN = re.compile(r"^(?:[A-Z][A-Za-z\u00c0-\u024f'\u2019-]*\.?|[\"\u201c(][A-Z][\w'. -]*[\"\u201d)]|de|la|del|van|von|der|di|st\.)$")
_SUFFIX = re.compile(r"^(?:jr|sr|ii|iii|iv)\.?$", re.IGNORECASE)
_NOT_A_NAME = frozenset(
    ["a", "about", "access", "address", "administration", "administrator", "advisory", "agenda", "agendas", "all", "and", "annual", "application", "apply", "archive", "assistant", "at-large", "attorney", "avenue", "ballot", "biography", "bio", "board", "boards", "borough", "budget", "building", "business", "calendar", "call", "center", "chair", "chairman", "charter", "circle", "city", "clerk", "code", "commission", "commissioner", "commissioners", "committee", "committees", "community", "contact", "contacts", "council", "councilman", "councilmember", "councilwoman", "county", "court", "current", "day", "department", "deputy", "director", "directory", "district", "documents", "drive", "east", "elected", "election", "email", "events", "executive", "facebook", "fax", "feedback", "finance", "fire", "first", "form", "former", "forms", "general", "government", "hall", "health", "highway", "history", "home", "hours", "how", "housing", "in", "info", "information", "interim", "job", "jobs", "join", "lane", "learn", "legal", "library", "links", "list", "live", "login", "map", "mayor", "meet", "meeting", "meetings", "member", "members", "menu", "message", "mission", "minutes", "monday", "more", "municipal", "my", "news", "newsletter", "next", "north", "notice", "notices", "of", "office", "officer", "official", "officials", "ordinances", "our", "park", "parks", "pay", "permits", "phone", "place", "planning", "police", "policy", "position", "post", "president", "previous", "pro", "privacy", "program", "programs", "public", "quick", "read", "records", "recreation", "regular", "report", "reports", "request", "residents", "resources", "road", "room", "rules", "schedule", "school", "search", "seat", "second", "secretary", "section", "select", "send", "service", "services", "sheriff", "site", "social", "south", "special", "staff", "state", "street", "submit", "supervisor", "supervisors", "support", "tem", "term", "the", "third", "thursday", "title", "to", "town", "township", "treasurer", "trustee", "trustees", "tuesday", "upcoming", "us", "utilities", "vacant", "vacancy", "vice", "video", "view", "village", "vision", "visit", "volunteer", "ward", "watch", "website", "wednesday", "welcome", "west", "what", "work", "works", "year", "your", "zoning"]
)


@dataclass(frozen=True)
class Member:
    name: str
    title: str
    body: str
    email: str | None = None


def _clean(text: str) -> str:
    return " ".join((text or "").replace("\xa0", " ").replace("\u200b", "").split()).strip(" \t|\u2022\u00b7")


def person_name(text: str) -> str | None:
    """The name when ``text`` is one person's name and nothing else ("Hon. Ann B. Lee, Jr."), else None."""
    name = _HONORIFIC.sub("", _clean(text)).strip(" ,;")
    if not 5 <= len(name) <= 50 or re.search(r"[\d@:/|]", name):
        return None
    tokens = name.replace(",", " ").split()
    core = [t for t in tokens if not _SUFFIX.match(t)]
    if not 2 <= len(core) <= 5 or not all(_NAME_TOKEN.match(t) for t in core):
        return None
    if any(t.strip(".,\"'").lower() in _NOT_A_NAME for t in core):
        return None
    # A last name of at least two letters: "Ann L." is not a full name.
    return name if len(re.sub(r"[^A-Za-z\u00c0-\u024f]", "", core[-1])) >= 2 else None


def seat_title(text: str) -> str | None:
    """The seat when ``text`` is an elected seat and nothing else ("Council Member - Place 3"), else None."""
    title = _clean(text)
    labelled = _LABELLED.match(title)
    if labelled:
        title = labelled.group(1).strip()
    title = title.strip(" ,;:")
    return title if len(title) <= 80 and (_TITLE.match(title) or _SEAT_ONLY.match(title)) else None


def _titled_boxes(soup: BeautifulSoup) -> list[str]:
    """The words of boxes whose class says title or header ("Government | Elected Officials"), menus and links left out."""
    out: list[str] = []
    for box in soup.find_all(class_=re.compile(r"title|header", re.IGNORECASE)):
        if box.name in _CHROME or box.find("a") or box.find_parent(["a", "nav", "footer"]):
            continue
        text = _clean(box.get_text(" ", strip=True))
        if text and len(text) <= 70:
            out += re.split(r"\s*\|\s*", text)
    return out


def body_heading(soup: BeautifulSoup) -> str | None:
    """The governing body the page is about, from its ``h1`` or ``title``, else None."""
    heads = [h.get_text(" ", strip=True) for h in soup.find_all(["h1", "h2"])]
    heads.sort(key=lambda h: bool(_OFFICIALS.match(_clean(h))))  # "City Council" says more than "Elected Officials"
    if soup.title:
        heads += re.split(r"\s+[|\u2013\u2014-]\s+|\s*\|\s*", soup.title.get_text(" ", strip=True))
    if not soup.find(["h1", "h2"]):  # a page built by scripts may have no headings, only boxes named "title" (#5904)
        heads += _titled_boxes(soup)
    for head in map(_clean, heads):
        if not head or len(head) > 70 or _OTHER_BODY.search(head):
            continue
        if _GOVERNING.match(head) or _GOVERNING_WITH_PLACE.match(head) or _OFFICIALS.match(head):
            return head
    return None


_BLOCKS = ("p", "li", "div", "td", "th", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "dt", "dd", "table",
           "ul", "ol", "figcaption", "header", "footer", "nav", "aside", "main")
_CHROME = ("script", "style", "noscript", "template", "nav", "footer", "form", "select", "button")


def _lines(soup: BeautifulSoup) -> list[str]:
    """The page's visible lines, one per block or ``<br>``, up to the first heading about past members."""
    for tag in soup.find_all(_CHROME):
        tag.decompose()
    # A menu's "History of Sampleton" link is not the heading that starts the past members (#5904).
    for a in soup.find_all("a"):
        if _PAST_HEADING.match(_clean(a.get_text(" ", strip=True))) and not a.find_parent(re.compile(r"^h[1-6]$")):
            a.decompose()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for tag in soup.find_all(_BLOCKS):
        tag.insert_before("\n")
        tag.insert_after("\n")
    out: list[str] = []
    for raw in soup.get_text("").split("\n"):
        line = _clean(raw)
        if not line:
            continue
        if _PAST_HEADING.match(line) and len(line) < 60 and out:
            break
        out.append(line)
    return out


def _inline(line: str) -> tuple[str, str] | None:
    """(name, seat) when one line holds both, in either order."""
    line = _CONTACT_TAIL.sub("", line)
    if len(line) > 110:
        return None
    for pattern in (_INLINE_SEAT_FIRST, _INLINE_SEAT_ONLY):
        m = pattern.match(line)
        if m:
            title, name = seat_title(m.group(1)), person_name(m.group(2))
            if name and title:
                return name, title
    m = _INLINE_NAME_FIRST.match(line)
    if m:
        name, title = person_name(m.group(1)), seat_title(m.group(2))
        if name and title:
            return name, title
    m = _INLINE_TITLE_FIRST.match(line)
    if m:
        title, name = seat_title(m.group(1)), person_name(m.group(2))
        if name and title:
            return name, title
    return None


def _pairs(lines: list[str], title_first: bool) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    first = next((k for k, line in enumerate(lines) if _inline(line)), 0)
    seat_above = bool(first and _SEAT_ONLY.match(lines[first - 1]))
    i = 0
    while i < len(lines):
        both = _inline(lines[i])
        if both:
            # "Councilmember Ann Lee" over "Councilmember, District 1": the second line is the same seat in full (#5904).
            fuller = seat_title(lines[i + 1]) if i + 1 < len(lines) else None
            if fuller and len(fuller) > len(both[1]) and fuller.lower().startswith(both[1].lower()):
                both = (both[0], fuller)
                i += 1
            # "Councilor Ann Lee" over "District 1" (#6065). Not when the seat stands above each name instead.
            elif fuller and _SEAT_ONLY.match(fuller) and not _HAS_SEAT.search(both[1]) and not seat_above:
                both = (both[0], f"{both[1]}, {fuller}")
                i += 1
            out.append(both)
            i += 1
            continue
        if i + 1 < len(lines):
            first, second = lines[i], lines[i + 1]
            name, title = (second, first) if title_first else (first, second)
            n, t = person_name(name), seat_title(title)
            if n and t:
                out.append((n, t))
                i += 2
                continue
        i += 1
    return out


def _own_email(name: str, emails: list[str]) -> str | None:
    """The one address that carries this member's last name (``bpritchard@…``), else None."""
    core = [t for t in name.replace(",", " ").split() if not _SUFFIX.match(t)]
    last = re.sub(r"[^a-z]", "", core[-1].lower())
    hits = {e for e in emails if len(last) >= 3 and last in re.sub(r"[^a-z]", "", e.split("@", 1)[0])}
    return hits.pop() if len(hits) == 1 else None


def _last_name(name: str) -> str:
    return [t for t in name.replace(",", " ").split() if not _SUFFIX.match(t)][-1].lower()


def _one_per_seat(members: list[Member]) -> list[Member]:
    """One row for a member the page names two ways ("Joe Tisdale", "Joseph Tisdale", both District 5): the fuller seat."""
    kept: dict[tuple[str, str], Member] = {}
    for m in members:
        seat = re.search(rf"{_SEAT}[\s#.]*(\w{{1,3}})\b", m.title, re.IGNORECASE)
        key = (_last_name(m.name), seat.group(1).lower() if seat else m.name.lower())
        if key not in kept or len(m.title) > len(kept[key].title):
            kept[key] = m
    return list(kept.values())


def governing_body_members(html: str) -> list[Member]:
    """The members the page lists, in page order, or nothing when the page isn't a governing body's own roster."""
    soup = BeautifulSoup(html or "", "html.parser")
    body = body_heading(soup)
    if not body:
        return []
    emails = [
        unquote(str(a["href"])[7:]).split("?", 1)[0].strip().lower()
        for a in soup.find_all("a", href=True)
        if str(a["href"]).lower().startswith("mailto:")
    ]
    lines = _lines(soup)
    # A page keeps one order. Read it both ways and take the way that finds more people ("Name, then title" on a tie).
    pairs = max((_pairs(lines, False), _pairs(lines, True)), key=lambda p: len({n.lower() for n, _ in p}))
    members: dict[str, Member] = {}
    for name, title in pairs:
        prior = members.get(name.lower())
        if prior is None or len(title) > len(prior.title):  # "Council President - Place 3" over "Council President"
            members[name.lower()] = Member(name, title, body, _own_email(name, emails))
    # Two members can't share one address: then it is an office's, not a person's.
    found = list(members.values())
    # Where the page names a mayor, president or supervisor, a bare "Chair" is some committee's, not this body's.
    if any(_LEADER.search(m.title) for m in found):
        found = [m for m in found if not _BARE_CHAIR.match(m.title)]
    if _OFFICIALS.match(body):  # a page of all the officials: a bare "President" may be some board's
        found = [m for m in found if not _BARE_PRESIDENT.match(m.title) and not _BARE_CHAIR.match(m.title)]
    found = _one_per_seat(found)
    shared = {m.email for m in found if m.email and sum(o.email == m.email for o in found) > 1}
    found = [Member(m.name, m.title, m.body, None if m.email in shared else m.email) for m in found]
    return found if MIN_MEMBERS <= len(found) <= MAX_MEMBERS else []


# --- The mayor's own page (#5907) -------------------------------------------------------------------------------------
_MAYOR_PAGE = re.compile(r"^\W*(?:(?:meet )?(?:the |our |your )?(?:office of the )?mayor)(?:['\u2019]s (?:office|page))?\W*$", re.IGNORECASE)
_MAYOR_LINE = re.compile(r"^(?i:mayor)(?:,? (?:of )?(?:the )?(?:(?:city|town|village|borough|township) of )?[A-Z][\w .'-]{2,40})?$")
_IS_MAYOR = re.compile(r"\bmayor\b(?!\s*pro\b)", re.IGNORECASE)
_NOT_THE_MAYOR = re.compile(r"\b(?:vice|deputy|acting|interim|assistant|former|past)[ -]+mayor\b|\bmayor[ -]+pro\b", re.IGNORECASE)


def names_a_mayor(titles: list[str]) -> bool:
    """True when one of these seats is the mayor's own, not the vice mayor's or the mayor pro tem's."""
    return any(_IS_MAYOR.search(t) and not _NOT_THE_MAYOR.search(t) for t in titles)


def mayor_links(html: str, page_url: str) -> list[str]:
    """Links on this page to the mayor's own page, on the same site ("Mayor", "Office of the Mayor")."""
    return _links(html, page_url, lambda t: bool(_MAYOR_PAGE.match(_NAVIGATE.sub("", _clean(t)))))


def mayor_of_page(html: str, place_name: str = "") -> Member | None:
    """The mayor a page of their own names, or None when the page isn't one or doesn't say plainly.

    The heading must be "Mayor" or "Office of the Mayor". The name counts as "Mayor Ann Leeds", as "Ann Leeds, Mayor", or
    on the line above the title. On the line under a bare "Mayor" anything may stand, so there the surname must come up
    again on the page. Two different names, or a vacant seat, give nobody."""
    soup = BeautifulSoup(html or "", "html.parser")
    heads = [_clean(h.get_text(" ", strip=True)) for h in soup.find_all("h1")]
    if soup.title and not heads:
        heads = [_clean(re.split(r"\s+[|\u2013\u2014-]\s+|\s*\|\s*", soup.title.get_text(" ", strip=True))[0])]
    if not any(_MAYOR_PAGE.match(h) for h in heads):
        return None
    lines = _lines(soup)
    text = " ".join(lines).lower()
    place = _clean(place_name).lower()

    def person(raw: str) -> str | None:
        name = person_name(raw)
        return None if not name or (place and (name.lower() in place or place in name.lower())) else name

    found: list[str] = []
    for line, below in zip(lines, [*lines[1:], ""], strict=True):
        if _NOT_THE_MAYOR.search(line) or _NOT_THE_MAYOR.search(below):
            continue
        inline = re.match(r"^mayor[\s:,-]+(.+)$", line, re.IGNORECASE) or re.match(r"^(.+?)\s*(?:,|\s-|\u2013|\u2014)\s*mayor$", line, re.IGNORECASE)
        if inline and (name := person(inline.group(1))) or (_MAYOR_LINE.match(below) and (name := person(line))) or (
            re.fullmatch(r"mayor:?", line, re.IGNORECASE)
            and (name := person(below))
            and len(re.findall(rf"\b{re.escape(_last_name(name))}\b", text)) > 1
        ):
            found.append(name)
    names = {(n.split()[0].lower(), _last_name(n)): n for n in found}
    return Member(next(iter(names.values())), "Mayor", "Mayor") if len(names) == 1 else None


# --- Finding the page ------------------------------------------------------------------------------------------------
_GOVERNMENT_MENU = re.compile(
    r"^\W*(?:(?:your|our|city|town|village|county|local) )?(?:government|city hall|town hall|leadership)\W*$", re.IGNORECASE
)
_NAVIGATE = re.compile(r"^(?i:navigate to|go to|view|visit)\s+|\s*\([A-Z]{2,5}\)$")
_OFFICIALS_MENU = re.compile(
    r"^\W*(?:(?:your|our) )?(?:(?:elected|city|town|township|village|borough|county) )?officials\W*$|"
    r"^\W*(?:town|township|village|city)? ?(?:board|council) ?(?:&|and|/) ?staff\W*$", re.IGNORECASE
)


def is_governing_link(text: str) -> bool:
    """True for a link that names the governing body itself ("City Council"), not its agendas or another council."""
    label = _NAVIGATE.sub("", _clean(text))
    return bool(label) and len(label) <= 60 and not _OTHER_BODY.search(label) and bool(_GOVERNING.match(label))


def _same_site(url: str, page_url: str) -> bool:
    a, b = ((urlsplit(u).hostname or "").lower().removeprefix("www.") for u in (url, page_url))
    return bool(a) and a == b


def _links(html: str, page_url: str, wanted) -> list[str]:
    out: list[str] = []
    for a in BeautifulSoup(html or "", "html.parser").find_all("a", href=True):
        url = urljoin(page_url, str(a["href"]).strip()).split("#", 1)[0]
        if (
            wanted(a.get_text(" ", strip=True))
            and url.startswith("http")
            and _same_site(url, page_url)
            and url not in out
            and not re.search(r"\.(?:pdf|docx?|jpe?g|png|ics)$", urlsplit(url).path, re.IGNORECASE)
        ):
            out.append(url)
    return out


def council_links(html: str, page_url: str) -> list[str]:
    """Links on this page to the governing body's own page, then to an "Elected Officials" page, on the same site."""
    named = _links(html, page_url, is_governing_link)
    officials = _links(html, page_url, lambda t: bool(_OFFICIALS_MENU.match(_NAVIGATE.sub("", _clean(t)))))
    return [u for u in dict.fromkeys(named + officials) if u.rstrip("/") != page_url.rstrip("/")]


def government_menu_links(html: str, page_url: str) -> list[str]:
    """Links to the site's "Government" page, where a home page that doesn't link the council usually leads."""
    return _links(html, page_url, lambda t: bool(_GOVERNMENT_MENU.match(_NAVIGATE.sub("", _clean(t)))))
