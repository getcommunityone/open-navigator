"""Does a short public text, such as an agenda item, name somebody? By the shape of the words, not a list of first names (#5889).

The redactor (``names``) needs a first name it knows, or a cue such as "applicant". An agenda writes names it can't tell:
"agreement for Donnalee Roewood", "85 Mill Road – Mico Roewood – new building", "Purchasing Manager, Taralyn Roewood" and
"weather station (Greg)". Here a capitalised word that our own texts never write in lower case (``ordinary_words``) is a name of
something, and where it stands says whether that is a person.

It is strict on purpose: it also stops some firms and places ("Kuro Kumo"). Use it to leave a text out, never to change one.
"""

from __future__ import annotations

import re

from core_lib.privacy.given_names import given_names
from core_lib.privacy.name_order import leanings
from core_lib.privacy.names import AMBIGUOUS_GIVEN, ENTITY_WORDS
from core_lib.privacy.ordinary_words import is_ordinary

_WORD = r"(?:(?:Mc|Mac|De|Di|Du|Le|La|Van|O['’])?[A-ZÀ-Þ][a-zà-ÿ]+(?:[-'’][A-Z][a-zà-ÿ]+)*(?:['’]s)?)"
_NEXT_WORD = r" (?:[A-Z]\.? )?(?:[\"“(][A-Z][a-z]+[\"”)] )?"
_TWO = re.compile(rf"\b(?=({_WORD}){_NEXT_WORD}({_WORD}|[A-Z]{{3,}})\b(?:[ ,]+(?:&|and )?\s?([A-Za-z.]+))?)")
_BEFORE = re.compile(r"([A-Za-z.]+) $")
#: "– Mico Roewood –", "Manager, Taralyn Roewood": two or three words between two marks, and nothing else.
_MARKS = re.compile(r"\s[-–—]+\s?|\s?[-–—]+\s|[–—_]|[:;,()/|…]")
_ONLY_NAMES = re.compile(rf"{_WORD}{_NEXT_WORD}{_WORD}")
#: "(Greg)", "(Khush & Carol)", "(Nan/Declan)", "(PWD Roewood)".
_ASIDE = re.compile(rf"\((?:[A-Z]{{2,5}} )?({_WORD}(?:(?: ?[,/&] ?| and | ){_WORD}){{0,3}})\)")
#: "Jerry/Alex", "Absent: Luis)", "meeting with Keith…", "Antoinette "Macky" Roewood": a first name with no word after it.
_ALONE = re.compile(r"(?<!\bof )(?<!\bin )(?<!\bat )(?<!\bnear )(?<!\bSan )(?<!\bSanta )\b([A-Z][a-z]+)(?=\s?[/)…\"“]|$)")
#: "Greg to provide an update", "Maureen sees small amounts", "an update from Frank about the library", "Tom A.- request": a first name
#: with what a person does, or an initial, after it.
_DOES = re.compile(
    r"(?<!\bof )(?<!\bin )(?<!\bat )(?<!\bfrom )(?<!\bbetween )\b([A-Z][a-z]+) "
    r"(?:to|and talk|about|will|has|is|was|sees|made|said|says|asks|asked|quotes|gave|gives|presents|presented|requests|requested|interested)\b"
    r"|\bfrom ([A-Z][a-z]+)(?= [a-z]|[.,;]? ?$)|\b([A-Z][a-z]+) [A-Z](?:\.? ?(?:[-–—](?=\s)|[,;:)]|$))"
)
#: "City Clerk Roewood", "Commission: Chairman DiRoewood".
_TITLED = re.compile(
    rf"\b(?:Clerk|Attorney|Planner|Engineer|Recorder|Treasurer|Assessor|Inspector|Chairman|Chairwoman|Chairperson|Chair|Congress(?:man|woman)|Delegate|"
    rf"Governor|Judge|Justice|Mayor|Manager|Director|Administrator|Commissioner|Captain|Lieutenant|Sergeant|Officer|Alderperson|Council ?member|Trustee|Supervisor|Selectman|Pastor|Rev\.|Reverend|Coach|Professor)s?"
    rf"[:,]? ({_WORD})\b(?: ([A-Za-z.]+))?"
)

#: "Roewood - Provide an update", "Grant update- Roewood", "Map amendment, Roewood": the first or the last word, cut off by a mark.
_FIRST_OR_LAST = re.compile(rf"^({_WORD})(?: ?[-–—]|;) |(?:[a-z)\d] ?[-–—] | [-–—] ?|, )({_WORD})$")
#: "Roewood rezone", "the Roewood annexation": a case called by its owner's name. "Youngroe's class": something of a person's.
_WHOSE = re.compile(
    rf"({_WORD}) (?:(?:Rezon(?:e|ing)|Annexation|Administrative|Replat|Lot Split|Short Plat)\b|(?:rezon(?:e|ing)|annexation|replat|lot split)\b)"
    r"|([A-Z][a-z]+(?:-[A-Z][a-z]+)?)['’]s (?:class|request|proposal|presentation|report|letter|email|home|house|property|idea|suggestion|concerns?|complaint)\b"
)
#: "(GREG)" in a line that is not all in capitals.
_CAPS_ASIDE = re.compile(r"\(([A-Z]{3,}(?:(?: ?[,/&] ?| AND | and )[A-Z]{3,})*)\)")
#: "Rezoning request for Roewood, Town of ...": whose request it is.
_REQUEST_FOR = re.compile(rf"\b(?:[Rr]equest|[Pp]ermit|[Ee]xemption|[Aa]pplication|[Rr]ezon(?:e|ing))s? for ({_WORD})(?=[,.;)]|$| (?:in|for|to|at|on)\b)")

_FIRMS = frozenset(
    """
    advisors advisory associates bros brothers bus capital communications companies const consultants consulting contractor contractors
    contracting dba dealership electric engineers enterprise environmental equipment excavating excavation financial fiber hardware
    hardwoods inc incorporated international landscaping leasing llc llp logistics lp ltd mechanical nurseries paving pllc plumbing
    products psychological radios rental rentals restoration roofing sales solutions supply surveying systems tech technologies technology
    telecom tractor trucking underground utility utilities ventures
    """.split()  # noqa: SIM905
)
#: What can follow a person's name as well as a firm's or a place's says nothing ("Donnalee Roewood Award", "Mico Roewood Property").
_PLACES_AND_FIRMS = (
    ENTITY_WORDS
    - set("act award awards bill care day health law medical month plan program project properties property scholarship senior service week year".split())  # noqa: SIM905
) | _FIRMS | frozenset(
    """
    acres addition addn alley annex ave basin bay bayou beach bldg borough causeway cemetery cir cities city cliffs commons counties county
    cove cres crescent crossing ct dam dr elementary estate falls ferry forest garden gardens gorge grove harbor heights highlands hill
    hills hollow hwy island isle islands junction lakes landing library line lines ln loop manor meadow meadows mountain mountains parish
    pike pines pkwy plaza pond prairie preserve ranch rapids rd region reservoir ridge row run section shores skatepark spring springs
    square st statutes strut subdivision swamp ter terrace town township townhomes trace turnpike valley villa villas village vista
    watershed way wetlands wetland woods zone
    """.split()  # noqa: SIM905
)
#: What a place's name starts with ("San Mateo", "Fort Myers", "West Fargo", "New Rochelle").
_STARTS_A_PLACE = frozenset(
    """
    baton bel bella camp cape cle contra corpus del des eau east el fort fox glen grand great isle la lake las little los lower mount new
    north northeast northwest old palo point port porto puerto rancho rio saint san santa santo sault south southeast southwest st ste terre
    the upper villa vista west
    """.split()  # noqa: SIM905
)
_STATES = frozenset(
    """
    alabama alaska arizona arkansas california carolina colorado connecticut dakota delaware florida georgia hawaii hampshire idaho illinois
    indiana iowa jersey kansas kentucky louisiana maine maryland massachusetts mexico michigan minnesota mississippi missouri montana
    nebraska nevada ohio oklahoma oregon pennsylvania tennessee texas utah vermont virginia washington wisconsin wyoming america american
    """.split()  # noqa: SIM905
)
_DATES = frozenset(
    """
    january february march april may june july august september october november december monday tuesday wednesday thursday friday saturday
    sunday christmas easter halloween thanksgiving juneteenth
    """.split()  # noqa: SIM905
)
#: "City of Mount Pleasant", "Town of Fort Myers Beach": whose government it is.
_GOVERNMENT = re.compile(
    r"\b((?:City|Town|Village|County|Borough|Township|Parish)(?:s|ies)? [Oo]f )(?:the )?[A-Z][\w'’.]*(?: (?:[A-Z][\w'’]*(?=[,;:.)]|$| [a-z])|(?:Beach|City|Falls|Grove|Groves|Heights|Hills|Lake|Park|Springs)\b))*"
)


def _low(word: str) -> str:
    return re.sub(r"['’]s$", "", word).lower()


def _names_something(word: str) -> bool:
    """A word that is a name: we never write it in lower case, and it is no month, state or kind of place or firm."""
    low = _low(word)
    if low in _STATES or low in _DATES or low in _PLACES_AND_FIRMS or low in ENTITY_WORDS:
        return False
    return not all(is_ordinary(part) for part in re.split(r"[-'’]", low))


def _first_name(word: str) -> bool:
    low = _low(word)
    return low in given_names() and low not in AMBIGUOUS_GIVEN and low not in _STATES and not is_ordinary(low)


def _surname(word: str) -> bool:
    return leanings().get(_low(word), 0) < 0 and _low(word) not in _PLACES_AND_FIRMS


def _two_names(text: str) -> bool:
    for m in _TWO.finditer(text):
        first, last, after = m.groups()
        before = _BEFORE.search(text[: m.start()])
        if last.isupper() and not (_names_something(last) and _surname(last)):
            continue
        if not (_names_something(first) and (_names_something(last) or (_first_name(first) and _surname(last)))):
            continue
        if _low(first) in _STARTS_A_PLACE or (before and before[1].lower() in _STARTS_A_PLACE - {"the", "old", "new"}):
            continue
        if after and after.lower().strip(".") in _PLACES_AND_FIRMS:
            continue
        return True
    return False


def names_somebody(text: str) -> bool:
    """True when the text seems to hold a person's name, in capitals and small letters. A text all in capitals can't be read."""
    said = _GOVERNMENT.sub(r"\1it", text)
    if _two_names(said):
        return True
    for part in _MARKS.split(said):
        words = part.strip(" .")
        # "Policy exemption - Roewood - snow retention": a last name by itself.
        if re.fullmatch(_WORD, words) and _names_something(words) and (_surname(words) or _first_name(words)) and words != said.strip(" ."):
            return True
        if _ONLY_NAMES.fullmatch(words):
            each = [w for w in words.split() if len(w.strip(".")) > 1]
            if (
                any(map(_names_something, each))
                and _low(each[0]) not in _STARTS_A_PLACE
                and not any(_low(w) in _PLACES_AND_FIRMS or _low(w) in _STATES or _low(w) in _DATES for w in each)
            ):
                return True
    for m in _ASIDE.finditer(said):
        each = [w for w in re.split(r"[ ,/&]+", m[1]) if w and w != "and"]
        if any(map(_names_something, each)) and not any(_low(w) in _PLACES_AND_FIRMS for w in each) and _low(each[0]) not in _STARTS_A_PLACE:
            return True
    if any(_names_something(m[1] or m[2]) for m in _FIRST_OR_LAST.finditer(said.strip(" ."))):
        return True
    if any(_names_something(m[1] or m[2]) for m in _WHOSE.finditer(said)):
        return True
    for m in _CAPS_ASIDE.finditer(said):
        # "Special Improvement District (SID)" is no Sid.
        initials = "".join(w[0] for w in re.findall(r"[A-Za-z]+", said[: m.start()])).upper()
        if not initials.endswith(m[1]) and any(map(_first_name, re.findall(r"[A-Z]{3,}", m[1]))):
            return True
    if any(_names_something(m[1]) and _surname(m[1]) for m in _REQUEST_FOR.finditer(said)):
        return True
    if any(_first_name(m[1] or m[2] or m[3]) for m in _DOES.finditer(said)):
        return True
    if any(_first_name(m[1]) for m in _ALONE.finditer(said)):
        return True
    return any(
        (_names_something(m[1]) or (_low(m[1]) in given_names() and (m[2] or "")[:1].isupper()))
        and (m[2] or "").lower().strip(".") not in _PLACES_AND_FIRMS
        for m in _TITLED.finditer(said)
    )
