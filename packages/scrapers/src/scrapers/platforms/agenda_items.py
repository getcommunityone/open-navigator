"""What is on an agenda, in its own words (#5814): up to three items for a meeting's card.

``doctext`` keeps the text of the agendas and minutes governments post. This module picks the items a neighbour would look
for out of an agenda's text (an ordinance, a public hearing, a rezoning, a contract) with plain rules, no model:

1. The text is split into items at its own numbering ("8.", "E.1.", "(a)") and blank lines.
   Only what stands between "Call to order" and "Adjournment" is read when the text has them (#5889).
2. An item is kept only when it names something to decide or hear, in words of its own ("Ordinance Granting Rezone" has none).
   Form fields, the board's own duties, the next meeting's date, headings, lines broken off by a page, roll call, minutes,
   reports, public comment, closed sessions, bills to pay and anything about one person's job are left out.
3. An item the shared privacy filter would change (a person's name, a home address), one with a name or a house number that
   filter lets by, or one that touches health or another sensitive matter, is left out whole. The full text stays in bronze;
   only what passes is written here.

An agenda whose items can't be told apart gives none. Nothing is guessed, summed up or filled in: words are only taken off the
front ("Discuss and take action on") and the end, and an item in capitals is set in title case.

    python -m scrapers.platforms.agenda_items [--limit N] [--redo] [--workers N]

SOURCE : bronze.bronze_meeting_document_text (doc_type 'agenda').
TARGET : bronze.bronze_meeting_agenda_item, one row per agenda read (PK url_sha256); ``items`` is empty when none was found.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from typing import Any

from core_lib.privacy.given_names import given_names
from core_lib.privacy.name_shapes import names_somebody
from core_lib.privacy.names import default_redactor
from core_lib.privacy.sensitive import is_sensitive
from loguru import logger

from scrapers.suiteone.scrape import _resolve_dsn
from scrapers.youtube.schema_guard import is_base_table, set_local_lock_timeout

#: Raise it when a rule changes: every agenda is then read again.
RULES_VERSION = 9
MAX_ITEMS = 3
MAX_CHARS = 150
MIN_CHARS = 18
#: The agenda itself; what follows in a long packet is staff reports and exhibits.
READ_CHARS = 20_000

_MARK = r"(?:\(?(?:\d{1,3}|[A-Za-z]|[ivxIVX]{1,5})(?:[.\-]\d{1,3}|\.[A-Za-z](?=[.)\s]))*[.)]|\d{1,2}(?:\.\d{1,2})+|[•▪●○◦‣*\-–])"
_MARK_ALONE = re.compile(rf"^{_MARK}$")
_MARK_FIRST = re.compile(rf"^{_MARK}\s+(?=\S)")

#: Something to decide or hear, best first. The number is its place when an agenda has more than three.
_SUBSTANCE: tuple[tuple[int, re.Pattern[str]], ...] = tuple(
    (rank, re.compile(pattern, re.IGNORECASE))
    for rank, pattern in (
        (1, r"\b(?:moratorium|data cent(?:er|re)s?|short[- ]term rentals?|eminent domain|annex(?:ation|ing)?|re-?zon(?:e|ing)|millage|"
            r"property tax|tax (?:rate|levy|increase)|bond (?:issue|issuance|election|sale|ordinance|resolution)|surveillance|"
            r"license plate|affordable housing|homeless\w*|rate (?:increase|study|change)s?|tax (?:increment|abatement)|(?:fy|fiscal year|annual|"
            r"20\d\d) ?[\w\-/ ]{0,12}budget)\b"),
        (2, r"\b(?:public hearing (?:on|for|to|regarding|concerning|and)|ordinance|zoning|text amendment|comprehensive plan|master plan|"
            r"general plan|subdivision|preliminary plat|site plan|development (?:agreement|plan)s?|planned (?:unit )?development|(?:conditional|special) use|variance|"
            r"right[- ]of[- ]way)\b"),
        (3, r"\b(?:resolution|contracts?|agreements?|memorandum of understanding|award(?:ing)? (?:of )?(?:the )?bid|bids? for|purchase|"
            r"grant (?:application|agreement|award|funding)|lease (?:of|with|agreement)|construction (?:of|contract|services|project)|improvements? (?:project|program|plan|grant)|(?:roof|bridge|sewer|water|pipe|playground|equipment) \w* ?replacement|policy|franchise|"
            r"budget (?:amendment|adjustment|workshop|hearing))\b"),
        # Everyday matters with no ordinance or contract in their words ("Parking times on Lane Park Road").
        (4, r"\b(?:parking|streets?|roads?|sidewalks?|crosswalks?|traffic|speed limits?|stop signs?|bike|trails?|parks?|playgrounds?|library|"
            r"trash|recycling|garbage|stormwater|drainage|flood\w*|sewer|water|noise|trees?|remote work|fire station|police|ambulance|"
            r"schools?|housing|surplus property|liquor license|fees?|taxes|budget|solar|broadband|cemetery|airport|transit|bus)\b"),
    )
)
_ROUTINE = re.compile(
    r"\b(?:minutes|roll call|pledge|invocation|moment of silence|call(?:ed)? to order|adjourn\w*|quorum|"
    r"(?:public|citizens?'?|audience|visitor|resident) (?:comments?|input|participation|forum|to be heard)|open forum|"
    r"approv\w+ (?:of )?(?:the )?(?:consent |meeting |regular |amended )*agenda|agenda (?:approval|amendments?|changes)|consent (?:agenda|calendar) ?$|"
    r"closed (?:session|meeting)|executive session|attorney[- ]client|litigation|legal counsel|"
    r"real property|real estate|exchange,|claims|accounts payable|payroll|warrants?|vouchers?|check register|pay(?:ment of)? (?:the )?bills|treasurer'?s|financial (?:report|statement)s?|"
    r"proclamations?|recogni\w+|presentation of (?:colors|awards?)|swear\w*|oath|"
    r"personnel|confirm\w*|classifications?|certif(?:y|ies|ied)|employ(?:ee|ment)s?|resignations?|retirements?|retire[ed]*|hir(?:e|ed|ing)|appoint\w*|re-?appoint\w*|nominat\w*|interviews?|"
    r"leave of absence|terminations?|transfers? of (?:personnel|staff)|volunteers?|substitutes?|stipends?|salar(?:y|ies) (?:of|for)|"
    r"students?|expulsions?|suspensions?|field trips?|scholarships?|"
    r"damages?|invoices?|code of conduct|americans with disabilities|accommodations?|pursuant to (?:the )?(?:texas|open)|livestream|zoom|webinar|"
    r"gov(?:ernment|['’]?t)\.? code|related actions|following (?:zoning )?(?:cases|items)|voter registration|"
    r"next (?:regular )?meeting|future agenda|email|https?|www)\b|@",
    re.IGNORECASE,
)
#: A sentence of the notice around the agenda ("All items under the consent agenda are ..."), not an item on it.
_NOTICE = re.compile(
    r"\b(?:will be (?:held|enacted|considered|limited|heard)|may (?:be|address|attend|submit|speak|contact)|members of the public|"
    r"any(?:one|person| person| member)|persons? (?:wishing|desiring|with)|please|you |your |shall be|is posted|are (?:considered|available|welcome)|"
    r"in accordance with|if you|(?:is|are|was|were|has|have|had|can|must|should|will|does|did|said|says|explained|reported|stated|noted|asked|indicated|"
    r"provided|reviewed|discussed|informed|told|seconded|moved|motioned|carried) (?!vote\b)|\.(?:pdf|docx?|xlsx?|pptx?)|to be placed|copies of|speakers?)\b",
    re.IGNORECASE,
)
#: One household's or one owner's case. The person asking is often named in a way no filter can tell from a firm
#: ("Scott and Lee Doe - Variance"), so these are left out whole.
_ONE_PERSONS_CASE = re.compile(
    r"\b(?:variances?|applicants?|petition(?:er|ed)?s?|appellants?|claimants?|appeal(?:s|ing)? (?:of|by|from)|filed by|submitted by|"
    r"appli(?:cation|ed) (?:from|of|by)|request(?:s|ed|ing)? (?:of|by|from)|on behalf of|property owners?|et al|owners?:|owned by|"
    r"home occupation|special exceptions?|certificates? of appropriateness|setbacks?|easements?|demoli\w+|nuisances?|liens?|code enforcement|abatement of)\b",
    re.IGNORECASE,
)
#: "... by Jane Roe" and "Zoning update - Jane Roe" end in the name of whoever asked or speaks.
_ENDS_IN_A_NAME = re.compile(r"(?:\bby|[-–—:,(])\s*([A-Z][a-z]+)(?: [A-Z]\.)? [A-Z][A-Za-z'’\-]+\)?$")
#: Who put the item on the list ("submitted by Jane Roe, City Manager, on 5/20/2026,"): a clerk's note, not the item.
_CLERKS_NOTE = re.compile(r",?\s*\(?submitted by [^,]{3,40}, [A-Za-z ]{3,40},(?: (?:on|dated))? \d{1,2}/\d{1,2}/\d{2,4},?", re.IGNORECASE)
_AFTER_THE_ITEM = re.compile(r"(?-i:\s[A-Z][a-z]+ (?:[A-Z]\. )?[A-Z][a-z'’\-]+, (?:[A-Z]{2,5}, )?(?:[A-Z][a-z]+ ){0,3}(?:Director|Manager|Clerk|Chief|Engineer|Attorney|Administrator|Planner|Superintendent|Officer|Coordinator)\b).*$|\s*[(,;–-]?\s*(?:Presenters?|Sponsors?|Sponsored by|Presented by|Presentation by|Requested by|Staff contact|Contact)\b\s*:?.*$|\s+o\s.*$|\s+(?:View Item Details|See attached|Motion (?:by|made)|Moved by|Documents?:)\b.*$|\.? ?\.(?:pdf|docx?)$|\s+(?:[\w-]+\s+)?Sponsors?:.*$|\s+Page \d+ .*$", re.DOTALL | re.IGNORECASE)
#: The file's own number in front of the words ("25 - 407 ", "260974 ", "26-1316 ", "191 PH-"). A year, a size or a time stays.
_FILE_NUMBER = re.compile(
    r"^(?:(?!(?:19|20)\d\d(?:\s?[-–/]\s?(?:19|20)?\d\d)?\s)(?!(?:19|20)\d\d\s?[-–/])(?:\d{4,}|\d{2,4}(?:\s?[-–]\s?\d{2,})+)|"
    r"\d{1,3}(?=\s+(?:consider|resolution|ordinance|public hearing|a resolution|an ordinance|an act|(?:ph|res|reso|ord|act|ima|local law)\b)))"
    r"\s*[-–:]?\s*(?:(?:PH|RESO?|ORD|ACT)\s?-\s?)?(?=[A-Za-z])",
    re.IGNORECASE,
)
#: Where the agenda ends and the papers behind it start: a resolution's text, or the last meeting's minutes.
_PAPERS_BEHIND = re.compile(r"\bWHEREAS\b|^\s*MINUTE BOOK\b|^\s*(?:DRAFT )?MINUTES OF THE\b|\bmet (?:informally |in (?:regular|special) )", re.MULTILINE)
#: Written afterwards, about what happened: minutes, not an agenda.
_AFTERWARDS = re.compile(r"^(?:requested|discussed|approved|suggested|presented|stated|explained|this (?:ordinance|resolution|policy))\b|\b(?:suggested|requested|recommended|agreed) that\b", re.IGNORECASE)
#: "- Steve Doe, City Manager" at the end: who presents the item.
_PRESENTER = re.compile(r"\s*[-–—(]\s*([A-Z][a-z]+)(?: [A-Z]\.?)? [A-Z][A-Za-z'’\-]+(?:, [A-Z][A-Za-z ]{2,40})?\)?$")
#: "Utility rate change (Roewood)" at the end: the same.
_LAST_ASIDE = re.compile(r"\s*\([A-Z][A-Za-z'’ /&,-]{1,40}\)$")
#: How an item with no number of its own begins. Other loose lines are headings, menus and notices.
_OPENS = re.compile(
    r"^(?:(?:an?|the|first|second|third|final|proposed) )*(?:ordinance|resolution|public hearing|hearing on|approv|adopt|consider|discuss|award|amend|"
    r"authoriz|accept|contract with|agreement|memorandum|re-?zon|annex|purchase|request (?:for|to|by|from)|recommend|presentation|introduction|"
    r"zoning|conditional use|special use|variance|site plan|(?:preliminary |final )?plat|budget|establish|\d{4}[- ]?(?:\d{2,4})? budget|fy ?\d)",
    re.IGNORECASE,
)
#: Only the name of a group or a department, or a heading with nothing under it.
_HEADING = re.compile(r"(?:committee|commission|subcommittee|council|board|department|division|authority|report|update|workshop|documents?|ordinances|resolutions|policy|zoning|plan|trust)$|(?:board|commission|committee) of [a-z ]+$|^zoning cases", re.IGNORECASE)
#: An agenda's own first and last lines: "Call to order" and "Adjournment". What stands before is the notice, what stands
#: after is staff reports, forms and minutes (#5889).
_LINE_START = rf"^[ \t]*(?:{_MARK}[ \t]*)?"
_CALLED_TO_ORDER = re.compile(rf"{_LINE_START}(?:meeting )?call(?:ed)?(?: meeting)? to order\b", re.IGNORECASE | re.MULTILINE)
_ADJOURNED = re.compile(rf"{_LINE_START}(?:motion (?:to|for) )?adjourn(?:ment)?(?: of (?:the )?meeting)?[ \t]*[^A-Za-z\n]{{0,30}}$", re.IGNORECASE | re.MULTILINE)
#: Says nothing about this meeting: a form's field, the board's own duties, its name or address, its calendar, who works there, or a
#: heading over the items (#5889).
_SAYS_NOTHING = re.compile(
    r"^(?:(?:current|existing|present|proposed|requested) (?:zoning|land use|use|district)s?\s*:|(?:name|type|number|size|location|date|description) of\b|"
    r"detailed description|upcoming\b|introducing\b|in[- ]person\b|remote (?:participation|access)|referrals?\b|thank|matters\b|related to\b|"
    r"(?:the )?[\w &,]*(?:board|commission|committee|council)\b(?: of [\w ]+)?(?:\s*[-–—,/|]\s*(?:town|city|village|county|township|chair\w*)\b.*| (?:matters|business|items|reports?|agenda\b.*|members?.*|meetings?.*|bylaws?.*))$)|"
    r"\bcheck (?:all|one|here)\b|\bthat apply\b|\bas (?:presented|required|applicable)$|\b(?:as|if) (?:needed|necessary)\b|^any\b|^how to\b|^sign up\b|\bcompl(?:y|ies) with\b|"
    r"(?-i:\bmay [a-z]|\bwould\b|\bpertaining thereto\b|^[A-Z]\. ?[a-z]|\b[A-Z]?[a-z]+E[a-z]+|[A-Za-z]0[A-Z]|[A-Z]{2,}[a-z][A-Z]{2,})|\brelated thereto\b|\bnext (?:\w+ ){0,5}meeting\b|"
    r"\b(?:meeting|hearing) (?:dates?|schedules?|calendar)\b|\bschedule of meetings\b|\bmeets\b|\bshall\b|\btook (?:part|place)\b|"
    r"\bfollowing (?:ordinance|resolution|chapter|item|section|application|case|matter)s?\b|\bnon-substantive\b|\bofficers?\b|\belection of\b|"
    r"\bfinancial totals\b|\b(?:first|second|third|fourth) (?:mon|tues|wednes|thurs|fri|satur|sun)day\b|\b\d{1,2}:\d\d\b|\[(?!amend)|"
    r"(?:coordinator|engineer|solicitor|attorney|manager|clerk|auditor|consultant|inspector|secretary|liaison)s?[\w &]*:|"
    r"\b(?:subject to|conditions? of approval)\b.{0,60}$|"
    # A plan's goals and a packet's own words, not something on this agenda.
    r"^(?:provid|promot|expand|encourag|increas|develop|coordinat|support|ensur|improv(?!ements?\b)|maintain|preserv|protect|minimi[sz]|continu|identif|creat|secur|bring|foster|enhanc|reduc|strengthen|deliver|engag|achiev|address|shar|examin|schedul)(?:e|es|ing|s)?\b|"
    r"^[“\"]|\bprepared by\b|\b(?:new|old|unfinished) business$|\b(?:director|chair\w*|staff)['’]s?\b|[\u2192à]|\?$|^council on aging\b|\bcouncil on aging,|\b(?:and|&) recreation$|^short course|^from:|^needed\b|\bphotos?\b|^includ(?:e|es|ing)\b|â€|^uses\. |^(?:section|chapter|article) [\d.]+ ?[:(]|\bremote attendance\b|\bpayments? (?:finalized|list)|\bexpenditures? (?:detail|report)|\brev(?:enues?)? (?:&|and) exp|\blot[- ]line\b|^bills for\b|\*? ?\bapproved$|\bextended to \d|^sec\. ?\d|^reports? from\b|^(?:installation and maintenance of|line(?:al|ar) feet)\b|\*\*|\battachments?\b|\bincluding but not limited\b|"
    r"\b(?:regarding|concerning) the same$|\bweb ?(?:page|site)\b|\bdue today\b|^type\s*:|\b\d+ feet$|(?:\d+ ){3,}\d+$|\bper section\b|\bnewspapers?\b|^introductions\b|\b\d{2}-\d{3}-\d{3}\b|\b(?:committee|meeting) notes\b|\bfigures\b|\bchair(?:man|woman|person)?$|\bvacanc(?:y|ies)\b|\bwith (?:the )?(?:city|town|county|village) attorney\b|\badvice from\b|\bcondemnation\b|"
    r"\bupdates?\b.*\bupdates?\b|^amended,|\bapproximately [\d.]+$|\bcommittee to\b|\bfor posting\b|\b(?:board|commission|council|committee) calendar\b|\bthis (?:ordinance|resolution|item)\b|\bsite (?:walk|visit)s?\b|\bliaisons?\b|\breminders?\b|^(?:new|old) and (?:new|old) business|§ ?24-6-402|\bthe (?:Texas|State|North|South|New)$|^(?:acres?|tour|recitation|roles?|details|guidelines|findings|statistics|status|effectiveness|decisions?)\b|\bstatistics\b|\bdate certain\b|\bto be (?:on|held)\b|"
    r"\b(?:\w+[- ]year|unexpired) terms?\b|\b(?:solicitor|attorney|engineer|auditor|director|coordinator|manager|clerk|reports?|statements?)$|_{2,}|"
    r"\b\d+ ?min(?:ute)?s?\b|\bno items\b|\bno (?:possible |formal )?action\b|\bas defined in\b|\bstaff report\b|\battachment\b|\binformational\b|^zoning\s*:|"
    r"\bas shown on\b|\bby calling\b|\(\d{3}\) ?\d{3}[-.]\d{4}|\bat[- ]large\b|^recite\b|\bland (?:of such|necessary)\b|\btraining\b|\bcell ?phones?\b|\bordered that\b|^[A-Z]{1,2}\d{3,4}\.\d|"
    # Broken off by a page or a column.
    r"\b(?:an?|the|of|for|and|to|or|with|by|one|two|in|on|from|as|current|revised|codified|certain|various|authorizing|ratifying|adopting|approving|amending|providing|establishing)$|['’]s 20\d\d$|\((?:none|n/a)\)|\bform$|"
    # "Jane Roe 2026-40/C": a register's line, which starts with whoever asked.
    r"(?-i:^[A-Z][a-z]+ [A-Z][a-z]+,? #?\d{2,4}-\d)|^, |"
    r"\brecruitment\b|\bholidays?\b|\b(?:if|see|note)$|"
    # Set the same way every January.
    r"\bdepositor(?:y|ies)\b|\bsignator(?:y|ies)\b|\bposting (?:place|location)|\bofficial newspaper|\blegal (?:publication|notices?)\b|\bcash management\b|\brules (?:and|of) procedures?\b|"
    r"\bencumber|\btransfer to reserve|"
    # Broken off, cut out of a report, or a form's line (#5889, on agendas of past meetings).
    r"^(?:agreement|contract|lease) with [\w'’.-]+$|\b(?:containing|including|regarding|concerning|described as)$|\s[-–—]\s\d{1,5}$|\$-?0(?:\.00)?$|^fund \d|^site location\b|\bthereon\b|\bauthorized signatures?$|\bboiler ?plate\b|^waive (?:full |the |further )|\bchapter$|\b(?:uses|applications|permits|plans|changes) require\b|^\w+ §|\b(?:mr|mrs|ms|dr)$|\b(?:regular|special) meeting agenda\b|\b([a-z]{5,}) \1\b|"
    r"(?-i:(?<!\bas )\b(?:[Ii]t|[Ww]e|[Tt]hey)\b(?!['’]?[A-Z]))|\b(?:helps?|shows)\b|^(?:thick|thin|black|red|dashed) |"
    # A file whose letters didn't come through, or not in English.
    r"[a-z]\([a-z]|[^\x00-\u017f\u2010-\u2122]|(?-i:\b[A-Z]{2}[a-z]{3,})|^[^\[]*\]",
    re.IGNORECASE,
)
#: An official by title and name ("Commissioner Doe"): no name of a person goes on a card.
_TITLED_NAME = re.compile(
    r"\b(?:Ald\.|Commissioner|Council(?:or|lor|man|woman|person|member)|Council Member|Alder(?:man|woman|person)?|Mayor|Supervisor|Trustee|Selectman|Chief|Sheriff|"
    r"Director|Manager|Administrator|Secretary|President|Chair(?:man|woman|person)?|Officer|Superintendent|Senator|Representative|Judge|Mr\.?|Mrs\.?|Ms\.?|Dr\.?) (?!of\b|to\b|for\b|and\b|or\b|Office|Dep|Services|Position|Contract|Vehicle|Agreement|Report)(?:[A-Z]\. ?)?[A-Z][a-z]{2,}"
    r"|\b[A-Z]\. ?[A-Z][a-z]{2,}\b(?! (?:St|Street|Ave|Avenue|Rd|Road|Dr|Drive|Blvd|Boulevard|Ln|Lane|Way|Park|Hwy|Highway)\b)"
)
#: A house number and its street. It can be somebody's home, so it stays only when the words say it is a business or a public place.
_HOUSE = re.compile(
    r"(?<![\w$.])\d{1,5}(?:[-–]\d{1,5})? (?:[NSEW]\.? |North |South |East |West )?(?:[A-Z0-9][\w.'’]* ){1,4}(?:St|Street|Ave|Avenue|Rd|Road|Dr|Drive|Blvd|Boulevard|"
    r"Ln|Lane|Ct|Court|Cir|Circle|Pl|Place|Ter|Terrace|Way|Trail|Pike|Hwy|Highway|Pkwy|Parkway)\b"
)
_AT_A_NUMBER = re.compile(r"\b(?:property|located|home|house|residence|address|lot|parcel)(?: is)?(?: located)?(?: at|:) \d|(?<![\w$.])(?!(?:19|20)\d\d )\d{2,5} (?-i:(?:North|South|East|West) [A-Z][a-z]+)", re.IGNORECASE)
_NOT_A_HOME = re.compile(
    r"\b(?:commercial|business|industrial|office|mixed[- ]use|multi-?family|apartments?|hotel|restaurant|store|warehouse|school|church|park|library|city hall|"
    r"town hall|fire station|police|plant)\b",
    re.IGNORECASE,
)
#: An address that ends an item, with what joins it on: "... development plan for the townhome project - 3793 Fairhaven Drive".
_ADDRESS_LAST = re.compile(
    r"[\s,;(]*(?:[-–—:]|\b(?:on |for )?(?:the )?(?:property |propert(?:y|ies) |parcel |lot )?(?:located |situated |known as )?(?:at|as)\b)?[\s(]*(?:the )?(?=" + _HOUSE.pattern + r").*$", re.DOTALL
)
#: A sentence that only led up to the address: "... for a Short-Term Rental. The physical address is".
_ADDRESS_FOLLOWS = re.compile(
    r"(?:\. ?(?:the )?(?:(?:physical |street |site )?(?:address|property|site|parcel)(?: is)?|located)(?: located)?(?: at)?|[.\s–-]*\b(?:(?:general|site|property) )?(?:location|located generally|generally located))\s*:?$",
    re.IGNORECASE,
)
_BROKEN_OFF = re.compile(
    r"(?:\b(?:located|addressed|known|situated|portions?|property|parcel|near|behind|at|is|are|be|and|or|of|the|a|an|to|for|from|on|in|by|with|as|between|owned|cityowned|address|real|rezone|rezoning|"
    r"acquire|lease|multi|single|city|generally)|&|\d)$",
    re.IGNORECASE,
)
#: A lot in a subdivision or a parcel number finds the house as an address does.
_LOT = re.compile(r"\b(?:lots?|block|parcel(?: (?:no\.?|number|id))?|tax map|apn)[ #:]*\d", re.IGNORECASE)
#: How far from a house number the words that say what stands there are looked for.
NEAR_CHARS = 60
#: "All business not reasonably anticipated to be discussed": the meeting's business, not one at the address before it.
_BUSINESS_OF_THE_MEETING = re.compile(r"\b(?:all|any|other|new|old|unfinished|such|no) (?:other )?(?:business|matters?)\b.*", re.IGNORECASE)
#: Words every agenda uses. An item made only of these ("Ordinance Granting Rezone", "Discuss Budget Schedule") tells nobody what it is about.
_COMMON_WORDS = frozenset(
    """
    a accept acknowledgement action activities adding additional adjustment adjustments administrative adopt adopting adoption advocacy agenda agreement agreements
    all allocation amend amending amendment amendments an and annual any application applications appropriating approval approvals approve
    approved approving april article articles as at attorney august authorize authorizing award bid bids bill blanket board boards budget
    budgets business by bylaw bylaws calendar capital case cases central certain certificate certificates change changes changing citizens
    chapter chapters city code commercial commissioners commission committee communication communications comprehensive concerning conditional consent consider
    consideration consistent continued contract contracts council county current dated december decision declare definitive department
    departments development dimensional discuss discussion district documents draft entering entitled environmental execute executing execution
    exhibit exhibits february final
    finalization find finding finance financial first fiscal for force form four framework from funding funds general goals grant granting grants group
    hearing hearings held hold improvement improvements in information inter introduce introducing introduction issues item items january july june known land law
    laws legislative less letter list local located lot lots making march master materials matter matters meet meeting meetings memo mid
    modification modifications modify money month more motion municipal name names naming needed new notice november number numbers october of official old on only or order orders
    ordinance ordinances other outreach overall packet parcel permit permits pertaining plan planning plans plat point policies policy
    position possible potential preliminary presentation presented previous procedures process professional program project projects
    properties property proposal proposed providing public purchase purpose pursuant ratifying reading readings recommendation recommendations recommended recommending recommends
    regarding regional regular regulation regulations regulatory related relating repeal replace report reports request requests
    requirements resolution resolutions review reviews revision revisions rewrite rezone rezoning right rule rules schedule second section
    sections senior september services session set site special staff state status subcommittee subdivision subject submitted sums take task
    text that the third thru timeline title to town township tract transfer transfers unified update updated updates use various village
    vote waive waiving walks way whole with work workshop year zoning
    """.split()  # noqa: SIM905
)
#: An everyday matter says where or for what ("Parking times on Lane Park Road"); a bare name ("Cemetery Management Software") doesn't.
_PLACED = re.compile(r"\b(?:on|at|for|near|along|between|from|to|in|with|street|road|lane|drive|avenue|boulevard|lake)\b", re.IGNORECASE)
#: "Jane Roe": a first name and a word that isn't a place or a thing named after somebody.
_FIRST_AND_LAST = re.compile(r"\b(?=([A-Z][a-z]+) (?:[A-Z]\.? )?(?:and |& )?([A-Z][a-z'’]+))")
_FIRST_NAME_ALONE = re.compile(r"^([A-Z][a-z]+)(?: ?[-–—:,(]| (?:to|will|and|has|is)\b)")
#: "... in front of the library Jane": a note of who will do it. A place reads "in Jackson" or "of Madison".
_LAST_WORD = re.compile(r"(?<!\bof)(?<!\bin)(?<!\bat)(?<!\bto)(?<!\bthe)(?<!\bby)(?<!\bfor)(?<!\bfrom)(?<!\bwith)(?<!\bnear) ([A-Z][a-z]+)$")
_ALSO_WORDS = frozenset(
    """
    grant will may art mark charity brook dale glen lane bill hunter summer april june august autumn harbor north south east west royal park
    major case van rose ivy olive hope faith grace joy melody penny sandy ray gene pat gay sky ocean chance price chase cliff heath miles
    rich skip rusty merit rock stone reed cash justice precious destiny trinity unity honor liberty legacy golden kelly star sunny sterling
    santa san saint st la el de del los las
    """.split()  # noqa: SIM905
)
_NAMED_AFTER = re.compile(
    r"^(?:Street|St|Road|Rd|Avenue|Ave|Drive|Dr|Lane|Ln|Court|Ct|Place|Way|Boulevard|Blvd|Highway|Pike|Trail|Circle|Terrace|Square|Plaza|Parkway|Bridge|"
    r"County|City|Town|Township|Village|Parish|Borough|District|Park|School|Elementary|Middle|High|College|University|Library|Hospital|Center|Centre|"
    r"Creek|River|Lake|Pond|Bay|Beach|Island|Hill|Hills|Mountain|Valley|Farm|Farms|Ranch|Field|Fields|Woods|Forest|Springs|Falls|Point|Landing|Heights|"
    r"Subdivision|Addition|Estates|Acres|Manor|Commons|Crossing|Station|Airport|Cemetery|Church|Building|Hall|House|Tower|Mill|Dam|Reservoir|Basin|"
    r"Company|Co|Corporation|Corp|Inc|Llc|Group|Partners|Associates|Engineering|Construction|Foundation|Trust|Fund|Act|Code|Department|Police|Fire|Water|"
    r"Public|Independent|Unified|Community|Municipal|Regional|Housing|Economic|Development|Zoning|Planning|Avenue|Resolution|Ordinance|Texas|North|South|East|West)$"
)
#: "Final Review by Jane Park, an agent for ...": after "by", a last name that is also a kind of place is a last name.
_BY_SOMEBODY = re.compile(
    r"\bby ([A-Z][a-z]+) (?:[A-Z]\.? )?(?:Park|Hall|Hills?|Fields?|House|Church|Lake|Forest|Woods|Bridge|Mill|Pond|Bay|Falls|West|North|East|South|Lane|Court|Way|Place|Point|Farm|Station)\b"
    r"|, (?:an? )?(?:agent|attorney|representative) (?:for|of)\b"
)
#: The government's own name says nothing about the item ("Resolution of the City of Testville").
_GOVERNMENT = re.compile(r"\b(?:City|Town|Village|County|Borough|Township) of (?:the )?(?:(?:City|Town|Village|County|Borough|Township) of )?[A-Z][\w'’.]*(?: [A-Z][\w'’]*)?(?:, [A-Z][a-z]+(?: County)?)*|\b[A-Z][a-z]+ County\b")
#: "Doe, Jane & John/Mill Surveying": a register's way of writing a person's name.
_LAST_NAME_FIRST = re.compile(r"\b[A-Z][A-Za-z'’\-]+, ([A-Z][a-z]+)\b")
#: Enough by itself: everybody knows what a year's budget or fee schedule is.
_KNOWN_BY_NAME = re.compile(r"\b(?:20\d\d|fy ?\d\d)[\w /–-]{0,24}\b(?:budget(?! ?/?(?:schedule|calendar|format|discussion|update|review|status|sub))|fee schedule|tax levy)\b", re.IGNORECASE)
_WEBSITE_MENU = re.compile(r"skip to (?:main )?(?:content|menu|navigation)", re.IGNORECASE)
_LEAD = re.compile(
    r"^(?:[/,&]\s*|(?:recommend(?:ation|ed|s)?|introduction of|presentation|review|discussion?|discuss|consider(?:ation)?|hold|conduct|receive|deliberat\w+|possible|and|or|"
    r"(?:possible |take |any |appropriate |potential )*(?:action|vote)|take|approval|approve|adopt(?:ion)?|motion to|request(?: for)?|"
    r"staff recommends)(?![A-Za-z])[\s,/&]*)*"
    r"(?:(?:regarding|relating to|concerning|related to|on|of|to|for)\b|[:\-–])?\s*(?:(?:the approval of|approving|approval of|approve|the adoption of|adoption of|adopting|a|an|the)\b)?\s*",
    re.IGNORECASE,
)
_CASE_NUMBER_ONLY = re.compile(r"^(?:ordinance|resolution|bill|case|contract|agreement)s?\s*(?:no\.?|number|#)?\s*[\w\-./]*\.?$", re.IGNORECASE)
_SMALL = frozenset(["a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "nor", "of", "on", "or", "per", "the", "to", "via", "with"])
_CAPS_KEPT = frozenset(
    ["ada", "arpa", "cdbg", "cip", "cup", "dot", "ems", "epa", "fema", "fy", "hoa", "hud", "hvac", "id", "ii", "iii", "iv", "it", "llc", "lp", "mou", "moa", "pud", "rfp", "rfq", "row", "suv", "tif", "tiff", "us", "usa", "usda", "vfw", "wwtp"]
)


def _lines(text: str) -> list[str]:
    return [re.sub(r"[ \t\u00a0\u00ad]+", " ", line).strip() for line in text.split("\n")]


def split_items(text: str) -> list[tuple[bool, str]]:
    """The agenda's items: each starts at its own number or letter (True), or after a blank line (False), and runs until the next."""
    out: list[tuple[bool, str]] = []
    current: list[str] = []
    numbered = False

    def close() -> None:
        if current:
            out.append((numbered, re.sub(r"(?<=[a-z])- (?=[a-z])", "", " ".join(current))))
            current.clear()

    after_mark = False
    for line in _lines(text[:READ_CHARS]):
        if _MARK_ALONE.match(line):
            close()
            after_mark = True
            continue
        if not line:
            # A number on its own line is often followed by a blank one, then its words.
            # A long line with no full stop goes on after a page break or a stray blank line.
            if not after_mark and not (numbered and current and len(current[-1]) >= 70 and current[-1][-1] not in ".;:"):
                close()
            continue
        if _MARK_FIRST.match(line):
            close()
            line = _MARK_FIRST.sub("", line)
            numbered = True
        elif after_mark:
            numbered = True
        elif not current:
            numbered = False
        elif _starts_anew(current, line, numbered):
            close()
            numbered = False
        after_mark = False
        current.append(line)
    close()
    return out


def _starts_anew(current: list[str], line: str, numbered: bool) -> bool:
    """A line with no number that is not the rest of the one before it."""
    before = current[-1]
    if before.endswith((",", "-", ";", "&", "/")) or re.search(r"\b(?:and|or|of|the|to|for|in|on|with|by|at|from|a|an|no\.?)$", before, re.IGNORECASE):
        return False
    if before.isupper() != line.isupper() and any(c.isalpha() for c in line):
        return True
    ended = before.endswith(":") or re.search(r"[a-z0-9)]{3}\.$", before) is not None
    return ended or (not numbered and len(before) < 60 and line[:1].isupper())


def _title_case(text: str) -> str:
    """An item in capitals, readable. Which words are names can't be told from capitals, so every main word keeps one."""

    def word(m: re.Match[str]) -> str:
        w, low = m.group(0), m.group(0).lower()
        in_brackets = len(w) <= 5 and text[m.start() - 1 : m.start()] == "(" and text[m.end() : m.end() + 1] == ")"
        if in_brackets or low in _CAPS_KEPT or (len(w) > 1 and not re.search(r"[aeiouy]", low) and low not in {"st", "mr", "ms", "dr", "nd", "rd", "th"}):
            return w
        if low in _SMALL and m.start() > 0 and text[m.end() : m.end() + 1] != ".":
            return low
        return w[0] + low[1:]

    return re.sub(r"[A-Z][A-Z'’]*", word, text)


def _without_presenter(item: str) -> str:
    aside = _LAST_ASIDE.search(item)
    if aside and len(item) - len(aside[0]) >= MIN_CHARS and names_somebody(aside[0]):
        item = item[: aside.start()]
    who = _PRESENTER.search(item)
    return item[: who.start()] if who and who.group(1).lower() in given_names() else item


def tidy(item: str) -> str:
    """The item's own words, without the opening every item on the list shares, cut at a word when long."""
    said = re.sub(r"\s+", " ", item).strip(" .;:-–/")
    said = re.sub(r"\s*\([A-Z]{1,5}-\s?\d{2,4}-\d+\)(?:\.? P\d+)?", "", said)  # a clerk's file code
    said = _without_presenter(said)
    said = _FILE_NUMBER.sub("", re.sub(r"(?:\.{4,}|…).*$", "", said).strip(" .;:-–/"))
    said = re.sub(r"^case\s*(?:no\.?|number|#)?\s*[A-Z]{0,6}-?\d[\w\-./]*\s*[:–]\s*", "", said, flags=re.IGNORECASE)
    said = re.sub(r"^(?:item|subject|new business|old business|unfinished business)\s*[:–-]\s*", "", said, flags=re.IGNORECASE)
    short = re.sub(r"^(?:an?|the) ", "", _LEAD.sub("", _LEAD.sub("", said)).strip(), flags=re.IGNORECASE)
    if len(short) >= MIN_CHARS:
        said = short
    # "Resolution No. 2026-12, a Resolution adopting ..." says it twice.
    said = re.sub(r"^(resolution|ordinance)\s*(?:no\.?|number|#)?\s*[#\w.\-]*\d[\w.\-]*\s*[-–:,.]*\s*(?:an?\s+)?(?=\1\b)", "", said, flags=re.IGNORECASE)
    letters = [c for c in said if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.7:
        said = _title_case(said)
    said = said[:1].upper() + said[1:]
    if len(said) > MAX_CHARS:
        first = re.match(rf"^(.{{40,{MAX_CHARS}}}?[^A-Z. ]{{3}})[.;] ", said)
        said = first.group(1) if first else said[: MAX_CHARS - 1].rsplit(" ", 1)[0]
        # An aside cut in half ("(Doe/…") is left off: it often starts with who asked.
        said = re.sub(r"\s*\([^)]{0,40}$", "", said).rstrip(" ,;:-–") + "…"
    return re.sub(r"[\s,;]+(?:and|or|of|the|to|for|with|by|in|on)?$", "", said).lstrip(" :;,*")


def _own_words(item: str) -> int:
    """How many different words say what this item, and no other, is about."""
    return len(set(re.findall(r"[a-z]{3,}", _GOVERNMENT.sub(" ", item).lower())) - _COMMON_WORDS)


def _is_a_home(item: str) -> bool:
    """A house number whose own words don't say it is a business or a public place. Words farther off are about something else."""
    item = _BUSINESS_OF_THE_MEETING.sub(" ", item)
    for m in _AT_A_NUMBER.finditer(item):
        if not _NOT_A_HOME.search(item[max(0, m.start() - NEAR_CHARS) : m.end() + NEAR_CHARS]):
            return True
    for m in _HOUSE.finditer(item):
        near = _HOUSE.sub("", item[max(0, m.start() - NEAR_CHARS) : m.start()] + " " + item[m.end() : m.end() + NEAR_CHARS])
        if not _NOT_A_HOME.search(near) or re.search(r"\b(?:single[- ]family|dwelling|R-?\d)\b", near, re.IGNORECASE):
            return True
    return False


def _without_address(item: str) -> str:
    """The item up to the home address that ends it (#5889): the request can be told, the place can't. What follows an address
    (an owner, an applicant) goes with it. An item that opens with its address, or that breaks off without it ("rezone a parcel
    located"), or that still gives the lot, keeps it, and is then left out."""
    if not _is_a_home(item):
        return item
    end = _ADDRESS_LAST.search(item)
    said = _ADDRESS_FOLLOWS.sub("", item[: end.start()]).rstrip(" ,;:-–—(") if end else ""
    return item if len(said) < MIN_CHARS or _BROKEN_OFF.search(said) or _BROKEN_OFF.search(tidy(said)) or _LOT.search(said) else said


def _rank(item: str) -> int | None:
    if len(item) < MIN_CHARS or len(item) > 900 or _ROUTINE.search(item) or _NOTICE.search(item[:300]):
        return None
    words = len(re.findall(r"[A-Za-z]{3,}", item))
    if item.count("(") < item.count(")") or (item[-1:] != "…" and item.count("(") > item.count(")")) or item.startswith(("(", "* *")):
        return None
    if _AFTERWARDS.search(item) or re.search(r"^zoning district:|\bbeing a resurvey|property line|square feet$|^[\w ]+ \((?:\w+ \d{1,2}, )?\d{4}\)$", item, re.IGNORECASE):
        return None
    if _ONE_PERSONS_CASE.search(item) or len(re.findall(r"\d", item)) > len(item) * 0.3:
        return None
    if words < 3 or _CASE_NUMBER_ONLY.match(item) or (words < 6 and _HEADING.search(item)) or re.search(r"\d [NSEW]$", item):
        return None
    if _SAYS_NOTHING.search(item) or _TITLED_NAME.search(item) or _is_a_home(item):
        return None
    rank = next((rank for rank, pattern in _SUBSTANCE if pattern.search(item)), None)
    if rank is None or (_own_words(item) < (3 if rank == 4 else 2 if item.endswith("…") else 1) and not _KNOWN_BY_NAME.search(item)):
        return None
    return None if rank == 4 and not _PLACED.search(item) else rank


def is_private(item: str) -> bool:
    """The shared filter would take something out of it, or it touches a sensitive matter. Read as written and, for an item in
    capitals, in title case too: a name in capitals doesn't look like one."""
    couple = re.search(r"\b([A-Z][a-z]+) (?:and|&) ([A-Z][a-z]+) [A-Z]", item)
    if couple and any(name.lower() in given_names() for name in couple.groups()):
        return True
    if any(m[1].lower() in given_names() for m in _LAST_NAME_FIRST.finditer(item)):
        return True
    by = _BY_SOMEBODY.search(item)
    if by and (by[1] is None or by[1].lower() in given_names()):
        return True
    last = _LAST_WORD.search(item)
    if last and last[1].lower() in given_names() - _ALSO_WORDS:
        return True
    alone = _FIRST_NAME_ALONE.search(item)
    if alone and alone[1].lower() in given_names() - _ALSO_WORDS:
        return True
    if any(m[1].lower() in given_names() and m[1].lower() not in _ALSO_WORDS and not _NAMED_AFTER.match(m[2]) for m in _FIRST_AND_LAST.finditer(item)):
        return True
    ends = _ENDS_IN_A_NAME.search(item)
    if ends and (ends.group(0).lower().startswith("by") or ends.group(1).lower() in given_names()):
        return True
    redactor = default_redactor()
    for said in {item, _title_case(item) if item.upper() == item else item}:
        if is_sensitive(said) or names_somebody(said) or redactor.redact(said) != said:
            return True
    return False


def agenda_items(text: str | None) -> list[str]:
    """Up to three items, in the agenda's order; empty when none can be told from the notices around them."""
    whole = (text or "").replace("\ufb01", "fi").replace("\ufb02", "fl").replace("\u200b", "")
    if not _is_an_agenda(whole):
        return []
    opened = _CALLED_TO_ORDER.search(whole[:READ_CHARS])
    whole = whole[opened.end() :] if opened else whole
    for ends in (_ADJOURNED, _PAPERS_BEHIND):
        if behind := ends.search(whole):
            whole = whole[: behind.start()]
    return _pick_items(whole)


#: What only an agenda has. A zoning code, a plan or an application form filed as an agenda has none of it (#5889).
_RUNS_A_MEETING = re.compile(
    r"\b(?:call(?:ed)? (?:the meeting )?to order|roll call|pledge of allegiance|invocation|adjourn(?:ment)?|(?:approv\w+|review|reading|acceptance) (?:of )?(?:the )?(?:[\w,/]+ ){0,5}minutes|"
    r"minutes (?:of|from)|(?:public|citizens?'?|audience|visitors?'?) (?:comments?|participation|forum|input)|consent (?:agenda|calendar)|(?:new|old|unfinished|other) business|executive session)\b",
    re.IGNORECASE,
)


def _is_an_agenda(text: str) -> bool:
    """A long text shows one of the things every meeting does. A short one is a notice or a bare list, and is read."""
    return len(text) < 10_000 or _RUNS_A_MEETING.search(text[:READ_CHARS]) is not None or "agenda" in text[:3000].lower()


def _pick_items(text: str) -> list[str]:
    found: list[tuple[int, int, str]] = []
    seen: set[str] = set()
    menu = bool(_WEBSITE_MENU.search(text[:3000]))
    for i, (numbered, item) in enumerate(split_items(text)):
        item = re.sub(r"\s+", " ", item)  # an address with two spaces in it is an address
        item = _without_presenter(_AFTER_THE_ITEM.sub("", _CLERKS_NOTE.sub("", item)).strip())
        item = _without_address(item)
        said = tidy(item)
        rank = _rank(said)
        if rank is None or _rank(item) is None or (not numbered and (rank == 4 or menu or not _OPENS.match(item))):
            continue
        key = re.sub(r"\W+", "", said.lower())[:60]
        if any(key.startswith(k[:35]) for k in seen) or is_private(said):
            continue
        seen.add(key)
        found.append((rank, i, said))
    best = sorted(found)[:MAX_ITEMS]
    return [said for _, _, said in sorted(best, key=lambda f: f[1])]


_TABLE = "bronze.bronze_meeting_agenda_item"
_DDL = f"""
CREATE TABLE IF NOT EXISTS {_TABLE} (
    jurisdiction_id text NOT NULL,
    url_sha256      char(64) NOT NULL,
    url             text NOT NULL,
    items           text[] NOT NULL,
    rules_version   integer NOT NULL,
    read_at         timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (jurisdiction_id, url_sha256)
);
COMMENT ON TABLE {_TABLE} IS
    'Up to three items per agenda, in its own words, picked by rules and passed by the privacy filter (#5814)';
"""
# An agenda whose text was read again since, or read under older rules, is picked again. Under 200 characters is a blank page.
_TODO_SQL = f"""
SELECT t.jurisdiction_id, t.url_sha256, t.url, t.content
FROM bronze.bronze_meeting_document_text t
LEFT JOIN {_TABLE} i USING (jurisdiction_id, url_sha256)
WHERE t.doc_type = 'agenda' AND t.content_length >= 200
  AND (%(redo)s OR i.url_sha256 IS NULL OR i.rules_version <> %(version)s OR i.read_at < t.extracted_at)
ORDER BY t.meeting_date DESC NULLS LAST
"""
_SAVE_SQL = f"""
INSERT INTO {_TABLE} (jurisdiction_id, url_sha256, url, items, rules_version) VALUES %s
ON CONFLICT (jurisdiction_id, url_sha256) DO UPDATE SET
    url = EXCLUDED.url, items = EXCLUDED.items, rules_version = EXCLUDED.rules_version, read_at = now()
"""


def _pick(row: tuple[str, str, str, str]) -> tuple[str, str, str, list[str], int]:
    jurisdiction_id, sha, url, content = row
    return jurisdiction_id, sha, url, agenda_items(content), RULES_VERSION


def _rows(cur: Any, workers: int) -> Iterator[tuple[str, str, str, list[str], int]]:
    if workers == 1:
        yield from map(_pick, cur)
        return
    with ProcessPoolExecutor(workers) as pool:
        while rows := cur.fetchmany(500):  # a batch at a time, so the texts don't pile up in memory
            yield from pool.map(_pick, rows, chunksize=25)


def run(dsn: str, limit: int | None = None, redo: bool = False, workers: int = 1) -> tuple[int, int]:
    """(agendas read, agendas with items). Nothing is fetched: the text is already in the warehouse."""
    import psycopg2
    from psycopg2.extras import execute_values

    read = found = 0
    started = time.monotonic()
    reading, writing = psycopg2.connect(dsn), psycopg2.connect(dsn)
    try:
        if not is_base_table(writing, _TABLE):  # no DDL on a table others are reading (#5725)
            with writing, writing.cursor() as w:
                set_local_lock_timeout(w)
                w.execute(_DDL)
        with reading.cursor("agenda_text") as cur:
            cur.itersize = 200
            cur.execute(_TODO_SQL + (" LIMIT %(limit)s" if limit else ""), {"redo": redo, "version": RULES_VERSION, "limit": limit})
            batch: list[tuple[str, str, str, list[str], int]] = []

            def save() -> None:
                if batch:
                    with writing, writing.cursor() as w:
                        execute_values(w, _SAVE_SQL, batch, template="(%s, %s, %s, %s::text[], %s)")
                    batch.clear()

            for row in _rows(cur, workers):
                read += 1
                found += bool(row[3])
                batch.append(row)
                if len(batch) >= 500:
                    save()
                    logger.info("{:,} agendas read, {:,} with items, {:.0f} s", read, found, time.monotonic() - started)
            save()
    finally:
        reading.close()
        writing.close()
    return read, found


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Pick up to three items from each agenda's text, by rules; nothing is fetched.")
    p.add_argument("--limit", type=int, default=None, help="cap agendas this run")
    p.add_argument("--redo", action="store_true", help="read every agenda again, not only new or changed ones")
    p.add_argument("--workers", type=int, default=1, help="agendas picked at once (default 1)")
    p.add_argument("--dsn", default=None, help="Postgres DSN (default: the local warehouse)")
    args = p.parse_args(argv)
    read, found = run(args.dsn or _resolve_dsn(), args.limit, args.redo, max(args.workers, 1))
    logger.success("Read {:,} agendas; items from {:,} ({:.0f}%).", read, found, 100.0 * found / read if read else 0.0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
