"""Code checks on the answer (#4321): a reference is kept only when the transcript's own words carry it."""

# ruff: noqa: SIM905  (word lists read better as text)
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

from llm.mentions.patterns import BRAND_RE, ORG_SUFFIX
from llm.mentions.referenced import officials
from llm.mentions.referenced.lines import Line, generic, key
from llm.mentions.referenced.prompt import KINDS

ORG_TYPES = frozenset("company nonprofit government school worship community union".split())
ROLES = frozenset("applicant contractor partner funder recipient regulator opponent supporter subject mention".split())
TRUSTED = frozenset(("high", "medium"))
_LEADER_WORD = re.compile(
    r"(?i)\b(?:president|governor|senator|sen|congress\w*|representative|rep|assembly\w*|delegate|legislator|secretary|attorney general|"
    r"mayor|commissioner|supervisor|chair\w*|treasurer|justice|judge|ambassador|administrator|speaker|council\w*|director|controller|comptroller|"
    r"superintendent|sheriff|gov|vice|leader|executive|premier|chancellor)\b"
)
_LEADS = re.compile(
    r"(?i)\b(?:ceo|cfo|coo|chief|president|owner|founder|co-?owner|co-?founder|developer|director|partner|principal|general manager|chair\w*|"
    r"chief \w+ officer|head|proprietor|superintendent|chancellor|publisher|operator)\b"
)


_CLERGY = re.compile(  # a faith is never tied to a person (AGENTS.md)
    r"(?i)\b(?:pastor|reverend|rev|rabbi|imam|priest|bishop|deacon|chaplain|minister|monk|nun|father|sister|elder|cantor|clergy)\b"
)

_FAITH = re.compile(  # leading one of these says what a person believes, whatever the title
    r"(?i)\b(?:church|chapel|cathedral|basilica|temple|mosque|masjid|synagogue|shul|gurdwara|parish|diocese|archdiocese|congregation|ministr\w+|"
    r"monastery|convent|seminary|tabernacle|islamic|muslim|jewish|hebrew|chabad|catholic|christian|lutheran|methodist|baptist|episcopal|"
    r"presbyterian|pentecostal|evangelical|orthodox|mormon|latter-day|hindu|sikh|buddhist|quaker|unitarian|interfaith|faith|gospel|bible)\b"
)
_JOINT = re.compile(r"(?i)\w\s+(?:and|&)\s+\w")  # "Joseph and Elizabeth Chen" is two people
_PUBLIC_BODY = re.compile(
    r"(?i)\bcommission on\b|\bauthority\b|\b(?:school|park|recreation|water|fire|library) district\b|\bwastewater\b|\b(?:health|public works|library|parks|transit|utilities|housing|human services) (?:department|agency|division)\b"
)
_DEPARTMENT = r"(?i:health|public works|library|public library|economic development|police|fire|housing|utilities|parks|transit|water|animal services|social services)"


_ORG_WORD = re.compile(
    rf"\b(?:{ORG_SUFFIX}|Association|Society|Alliance|Coalition|Council|Club|League|Union|Center|Centre|Institute|School|Academy|"
    r"District|Department|Agency|Commission|Committee|Network|Trust|Fund|Museum|Hospital|Clinic|Health|Services|Systems|Solutions|"
    r"Museum|Theat(?:er|re)|Library|Brewery|Restaurant|Market|Farms?|Homes|News|Times|Post|Chamber|Ministries|Temple|Mosque|"
    r"Synagogue|Parish|Local \d+|Friends of|League of|Bureau|Office|Tribe|Nation|Law|Architects|Media|Motors|Brothers|Sons)\b"
)
_GOVERNMENT = re.compile(r"(?i)\b(?:city|town|village|county|township|borough|department|dept|division|commission|council|state) of\b|"
                         r"\b(?:city|county|town|police|fire|sheriff'?s?) (?:department|council|office|commission|government)\b")  # fmt: skip
_STAFF = re.compile(r"(?i)\b(?:director of (?:housing|public works|planning|finance|parks|utilities|community development|transportation)|commissioner|city|county|town|mayor|council\w*|police|fire chief|planner|economic development)\b")
_DEPUTY = re.compile(r"(?i)\b(?:deputy|assistant|associate|chief of staff|aide|liaison)\b(?! (?:mayor|governor|secretary|justice))")
_PRIVATE = re.compile(  # its president runs an organization, not a government
    r"(?i)\b(?:college|university|school|academy|institute|association|chamber|foundation|society|club|inc|llc|company|corporation|"
    r"union|hospital|league|alliance|coalition|bank|partnership)\b"
)
_NOT_A_GROUP = re.compile(
    r"(?i)\b(?:program|project|event|festival|award|rules?|act|ordinance|plan|code|grant|initiative|agreement|survey|contract|conference|manual|report|parade|"
    r"tournament)s?$|^(?:walk|run|ride|taste) (?:for|of)\b"
)
_NOT_A_NAME = re.compile(  # a bill, a street, a seat, the town hall, or a prayer
    r"(?i)\b(?:house|senate|assembly) bill\b|^(?:hb|sb|ab|rsa|rcw|section|prop|proposition|measure) ?\d|"
    r"(?<!main )\b(?:avenue|road|street|drive|boulevard|lane)$|^(?:district|ward|precinct) (?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)$|"
    r"\b(?:city|town|village|county) hall$|"
    r"^(?:(?:our|the|dear|his|son|heavenly|father|god|jesus|christ|lord|almighty|holy|spirit)\b\W*)+$"
)
_PERSON_TITLE = re.compile(
    r"(?i)^(?:pastor|reverend|rev\.|rabbi|imam|deacon|chaplain|mr|mrs|ms\.|miss|supervisor|council(?:man|woman|member)|commissioner|mayor pro te?i?m)\b"
)
_KNOWN_LETTERS = frozenset(
    "AARP ACLU AFSCME AAA ABC AMA ATT BBK CBS CNN CVS DHL ESPN GE GM HUD IBEW IBM KPMG LGBTQ NAACP NAMI NASA NBA NBC NCAA NFL NPR NRA "
    "PBS PGE SEIU UCLA UFCW UNESCO UPS USA USC USDA USPS UPMC YMCA YWCA".split()
)
_SAYS_OWN_NAME = r"(?i:\bmy name is|\bmy name's|\bi'm|\bi am|\bthis is|\bname is)\s+(?:(?:uh|um|also)\s+)*"
_ROLE_WORDS = {
    "opponent": re.compile(r"(?i)\b(?:oppos\w+|against|object\w*|appeal\w*|lawsuit|su(?:e|ed|ing)|challeng\w+|reject|vote no|deny|stop)\b"),
    "supporter": re.compile(r"(?i)\b(?:support\w*|in favor|endors\w+|back(?:s|ed|ing)|vote yes|approve)\b"),
}


@dataclass(frozen=True)
class Reference:
    kind: str
    norm: str
    heard: str
    name: str
    type_code: str | None
    title: str | None
    organization: str | None
    role: str
    quote: str
    start: int
    sure: str


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower().replace("'", "").replace("’", ""))


_OWN_BOARD = re.compile(r"(?i)\b(?:advisory|planning|zoning|appeals|review|parks|ethics|arts|historic\w*) (?:board|commission|committee)\b")
_JOB = re.compile(r"(?i)\b(?:director|owner|president|manager|ceo|founder|developer|representative|chair(?:man|woman|person)?|legislature|senate|congress|government|office)\b")
_SPELLED = re.compile(r"\bC\.? ?O\.? ?O\.? (?:[A-Z]\.? ){2,}")  # "C O O K S T O N" spells a name; it is not a COO
_FORMER_LOCAL = re.compile(r"(?i)\b(?:former|late|past)\b.*\b(?:commissioner|council\w*|supervisor|trustee|alder\w*|board)\b")


def named_near(organization: str, line: Line, lines: Iterable[Line], reach: int = 60) -> bool:
    """Is the leader's organization named close by? Two names far apart in a meeting are often joined by mistake."""
    said = " ".join(x.text for x in lines if abs(x.number - line.number) <= reach)
    words = {w for w in _words(said) if len(w) > 2}
    wanted = [w for w in _words(organization) if len(w) > 2 and w not in ("the", "and", "inc", "llc", "for")]
    if not wanted or any(w in words for w in wanted if not generic(w)):
        return True
    letters = "".join(w[0] for w in _words(organization) if w not in ("of", "the", "and", "for"))
    return (len(letters) > 2 and letters in words) or any(SequenceMatcher(None, w, x).ratio() >= 0.75 for w in wanted for x in words)


def heard_in(heard: str, text: str) -> bool:
    """The heard words stand in the line, in order."""
    a, b = _words(heard), _words(text)
    return bool(a) and any(b[i : i + len(a)] == a for i in range(len(b) - len(a) + 1))


def follows(heard: str, name: str) -> bool:
    """Is the corrected name a fair reading of the heard words? Same letters, a shared word, or its initials."""
    a, b = _words(heard), _words(name)
    if not a or not b:
        return False
    if SequenceMatcher(None, "".join(a), "".join(b)).ratio() >= 0.6 or {w for w in a if len(w) > 2} & set(b):
        return True
    initials = ["".join(w[0] for w in b if w not in drop) for drop in ((), ("of", "the", "and", "for"), ("of", "the", "for"))]
    squeezed = "".join(a), "".join(w for w in a if w not in ("and", "n"))
    return any(s in i or i in s for s in squeezed for i in initials if len(i) > 1 and len(s) > 1)


def is_own(text: str | None, place: str) -> bool:
    """ "Torrance", "City of Torrance" or "Torrance City Council", for a meeting in Torrance."""
    words = key(text or "")
    base = re.sub(r"^(?:city|town|village|county|township|borough) of | (?:city|town|village|county|township|borough)$", "", place)
    return bool(base) and bool(re.search(
        rf"^(?:(?:city|town|village|county|township|borough) of )?{re.escape(base)}(?: (?:city|town|village|county|township|borough))?"
        r"(?:$| (?:\w+ ){0,3}(?:council|commission|board|boards|department|office|supervisors|assembly|committee|division|police|fire|sheriffs?|"
        r"public works|parks and recreation|government|staff)$)", words))  # fmt: skip


def check(
    answer: Iterable[dict[str, Any]],
    lines: Iterable[Line],
    own_people: Iterable[str],
    own_place: str,
    politicians: Iterable[officials.Official] | None = None,
    mayors: dict[str, str] | None = None,
) -> tuple[list[Reference], Counter]:
    """The references to keep, and a count of refusals by reason.

    ``politicians``: the state's own list and its members of Congress. With it, a legislator must be on the list.
    ``mayors``: the state's mayors we list, by place in lower case; a serving mayor must fit the one listed there."""
    politicians = None if politicians is None else list(politicians)
    lines = list(lines)
    by_number = {line.number: line for line in lines}
    own_last = {w[-1] for w in map(_words, own_people) if w}
    place = key(own_place)
    answer = list(answer)
    worship = {key(str(row.get("name") or "")) for row in answer if row.get("type") == "worship"}
    own_department = re.compile(rf"(?i)^{re.escape(re.sub(r'(?i) (?:county|city|town|village)$', '', own_place.strip()))}"
                                rf"(?: county)? {_DEPARTMENT}\b")  # fmt: skip
    refused: Counter = Counter()
    out: dict[tuple[str, str], Reference] = {}
    for row in answer:
        kind = KINDS.get(row.get("k"))
        name, heard = str(row.get("name") or "").strip(), str(row.get("heard") or row.get("name") or "").strip()
        digits = re.sub(r"\D", "", str(row.get("n") or ""))
        line = by_number.get(int(digits)) if digits else None
        title, org = str(row.get("title") or "").strip() or None, str(row.get("org") or "").strip() or None
        org = None if re.fullmatch(r"(?i)(?:unknown|none|n/?a|not (?:said|known|stated|given)|various|(?:the |this |an? )?"
                                    r"(?:organization|company|business|nonprofit|property|building|firm)|\d.*|.* (?:project|building|property))", org or "") else org
        sure = row.get("sure") or "high"
        if line and not heard_in(heard, line.text):  # the right words, the wrong line number
            line = next((x for x in lines if heard_in(heard, x.text)), line)
        if kind == "organization" and line and heard_in(heard, line.text) and not follows(heard, name):
            name = heard  # keep what was said rather than a name the words don't support
        role = row.get("role") if row.get("role") in ROLES else "mention"
        if line and role in _ROLE_WORDS and not _ROLE_WORDS[role].search(line.text):
            role = "mention"  # being there is not taking a side
        if kind == "political_leader" and _PRIVATE.search(org or "") and not _GOVERNMENT.search(org or ""):
            kind = "business_leader"
        found = None
        if kind == "political_leader" and politicians is not None and officials.listed(title or ""):
            found = officials.find(name, title or "", org or "", politicians, heard)
            if found and not officials.sounds_like(heard, found):
                found = None
            if found and line and heard_in(heard, line.text):
                name, sure = found.name, "high"
        if kind != "organization":
            name = officials.bare(name)
        if not kind or not name or not line:
            reason = "not readable"
        elif kind != "organization" and (
            _FAITH.search(f"{org} {title}") or key(org or "") in worship or _CLERGY.search(f"{title} {heard}")
        ):
            reason = "leads a place of worship"
        elif sure not in TRUSTED and not (
            kind == "organization" and len(_words(heard)) > 1 and _words(heard) == _words(name) and _ORG_WORD.search(heard)
        ):
            reason = "not sure"
        elif not heard_in(heard, line.text):
            reason = "not in the line"
        elif not found and not follows(heard, name):
            reason = "name does not follow from the words"
        elif generic(name):
            reason = "everyday words"
        elif kind == "organization" and row.get("type") not in ORG_TYPES:
            reason = "no type"
        elif kind == "organization" and (is_own(name, place) or is_own(heard, place)):
            reason = "this place itself"
        elif kind != "organization" and len(_words(name)) < 2:
            reason = "surname only"
        elif kind != "organization" and _words(name)[-1] in own_last and (kind == "political_leader"):
            reason = "this place's own official"
        elif kind == "organization" and _NOT_A_NAME.search(name):
            reason = "a bill, street, seat or prayer"
        elif kind == "organization" and (
            (_PERSON_TITLE.search(heard) and not (_ORG_WORD.search(name) or BRAND_RE.search(name)))
            or re.fullmatch(rf"(?i)(?:bishop|sister|elder|father|minister) {re.escape(name)}", heard)
        ):
            reason = "a person"
        elif kind == "organization" and (
            _NOT_A_GROUP.search(name) or re.search(r"(?i)\b(?:program|event|festival|award)\b", heard)
        ):
            reason = "a program, event or rule"
        elif kind == "organization" and re.fullmatch(r"[A-Z]{2,5}", name) and name not in _KNOWN_LETTERS and not BRAND_RE.search(name):
            reason = "letters nobody spelled out"
        elif kind == "political_leader" and re.search(r"(?i)\b(?:candidate|nominee|running for)\b", title or ""):
            reason = "a candidate, not an office"
        elif kind == "political_leader" and re.fullmatch(r"(?i)mayor", title or "") and (
            officials.mayor_agrees(name, org or "", mayors or {}) is False
        ):
            reason = "not the mayor we list"
        elif kind == "political_leader" and not found and politicians is not None and officials.listed(title or ""):
            reason = "not on the state's list"
        elif (
            kind == "organization"
            and not _ORG_WORD.search(name)
            and not BRAND_RE.search(name)
            and re.search(_SAYS_OWN_NAME + re.escape(heard), line.text)
        ):
            reason = "a person"
        elif kind != "organization" and (_ORG_WORD.search(name) or key(name) == key(org or "")):
            reason = "not a person"
        elif kind != "organization" and is_own(org, place):
            reason = "this place's own official"
        elif (kind != "organization" and _DEPUTY.search(title or "")) or (
            kind == "business_leader" and (
                _GOVERNMENT.search(org or "")
                or _PUBLIC_BODY.search(org or "")
                or own_department.search(org or "")
                or _STAFF.search(title or "")
            )
        ):
            reason = "government staff"
        elif kind != "organization" and _JOINT.search(name):
            reason = "two people"
        elif kind != "organization" and _JOB.search(name):
            reason = "not a person"
        elif kind == "business_leader" and re.search(r"(?i)chief operating|\bcoo\b", title or "") and _SPELLED.search(line.text):
            reason = "leads nothing we can name"
        elif kind == "business_leader" and _OWN_BOARD.search(org or ""):
            reason = "government staff"
        elif kind == "political_leader" and _FORMER_LOCAL.search(title or "") or kind == "political_leader" and not (title and _LEADER_WORD.search(title)):
            reason = "no office"
        elif kind == "business_leader" and not (title and org and _LEADS.search(title)):
            reason = "leads nothing we can name"
        elif kind == "business_leader" and org and not named_near(org, line, lines):
            reason = "organization not named nearby"
        else:
            reason = None
        if reason:
            refused[reason] += 1
            continue
        ref = Reference(
            kind, key(name), heard, name, row.get("type") if kind == "organization" else None, title, org, role, line.text,
            line.start, sure,
        )  # fmt: skip
        out.setdefault((kind, ref.norm), ref)
    return list(out.values()), refused
