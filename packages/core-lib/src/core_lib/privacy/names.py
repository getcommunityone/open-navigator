"""Shorten private people's names, and drop home addresses, in meeting text we serve (#1468).

Transcript excerpts, public-comment quotes and search snippets are verbatim, so they can carry a resident's full name
("Next, John Smith of 412 Elm Street", "my name is Mary Ann Smith", "my neighbour Bob Jones") even when the speaker
label beside them is already "First L.". The privacy rule (AGENTS.md, "Privacy and data ethics") is that a private
resident appears only as "First L." and is never enriched, and that a home address is never shown.

``NameRedactor.redact`` rewrites a piece of text so that:

- a probable person's name becomes "First L." ("John Smith" -> "John S.", "Mary Ann Smith" -> "Mary S.") and a
  surname after a courtesy title becomes its initial ("Mr. Smith" -> "Mr. S.");
- a street address after "I live at", "my address is", or "of / at / from <number> <street>", or with no word before it,
  becomes "(address removed)", unless its sentence is about a business or public place and not a home (#4420, owner
  2026-12-17: "we dont want personal adresses. In general business addresses i think are ok"). An address after a
  first-person cue ("I live at") or a speaker's name is always removed. The older mask "[address]", already in stored
  text, is shown as "(address removed)" too;
- the names of public officials are kept: a name that matches a roster official of the meeting's own government
  (the caller passes them), a name right after an office title ("Councilman Joe Roe", "Mayor Jane Doe"), and widely
  known public figures on the reviewed allow-list (``trending_term_public_figure`` seed);
- ``<mark>``/``</mark>`` highlighting from ``ts_headline`` survives: tags are lifted out before matching and put back
  around the same characters (a shortened name that was highlighted stays highlighted).

How a name is found (no model, no network, no lookup about anyone):

- **after a cue**: "my name is", "name's", "next speaker is", "speaker will be", "calling up", "I'm", "I am",
  "this is", "thank you", "thanks", "welcome", "Mr./Ms./Mrs./Dr./Miss". After a strong cue ("my name is", "next
  speaker") the words are taken even in lower-case captions; after a weak one ("I'm", "this is", "thank you") the
  first word must be capitalised or a known given name, so "I'm going to" is left alone.
- **anywhere**: a known given name (the aggregate list in ``given_names.py``) followed by one to three capitalised
  words that aren't ordinary words, places or roles ("Bob Jones said", "my neighbour Bob Jones").

It is deliberately conservative: when a pair might be a name, it is shortened. A name followed by an organisation or
place word ("John Smith Park", "Jones Construction") is an entity's name and is kept. A lone first name is already
"First" and is kept.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Mapping, Optional

from core_lib.privacy.given_names import given_names
from core_lib.privacy.ordinary_words import is_ordinary

ADDRESS_MASK = "(address removed)"
# The mask stored text may already carry (the dbt macro, the comment scrubbers, older rows): served as ADDRESS_MASK.
LEGACY_ADDRESS_MASK = "[address]"
NAME_MASK = "[name]"

# A school board's meeting (the rule meeting_speaker_intro and the topic routes use): named residents may be students.
SCHOOL_RE = re.compile(
    r"(school|\bisd\b|\busd\b|board\s+of\s+ed|schools?\s+board|school\s+committee|\bboe\b)", re.I
)

_MARK_RE = re.compile(r"</?mark>", re.I)
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’\-]*")

# --------------------------------------------------------------------------------------------------------------------
# Vocabulary
# --------------------------------------------------------------------------------------------------------------------

# Never part of a name: function words, fillers, pronouns, common verbs and adjectives that follow the cues.
STOPWORDS = frozenset(
    """
    a an the and or but nor so yet for of to in on at by with from into onto about above after again against all
    also am any are as be because been before being below between both can cannot could did do does doing done
    down during each few further had has have having he her here hers herself him himself his how i if is it its
    itself just me more most my myself no not now off once only other our ours ourselves out over own same she
    should some such than that their theirs them themselves then there these they this those through too under
    until up very was we were what when where which while who whom why will would you your yours yourself
    yourselves um uh er ah oh okay ok yes yeah well like really actually basically sure thanks thank please sorry
    hello hi hey good evening morning afternoon night everyone everybody all folks guys ladies gentlemen
    sir madam maam going gonna gotta wanna trying try want wanted here's there's it's that's i'm i've i'll i'd
    we're we've you're they're he's she's let's calling call called speaking speak spoke talk talking asking ask
    asked coming come came glad happy proud excited honored honoured pleased grateful today tonight tomorrow
    yesterday just still again back currently retired new old long life lifelong born raised one two three four
    five six seven eight nine ten little bit lot much many least whole entire part not never nothing something
    anything everything someone anyone nobody somebody anybody concerned worried disappointed sad tired confused
    curious upset angry frustrated aware afraid able unable mad sick unanimous unanimously moving move moved
    second seconded motion vote voted approve approved deny denied yes no aye ayes nay nays opposed abstain
    so-called
    """.split()
)

# Roles, bodies and generic nouns: a capitalised one is not a surname ("Will Council", "Mary Public").
ROLE_WORDS = frozenset(
    """
    mayor council councilman councilwoman councilmember councilmembers councilor councillor councilors chair
    chairman chairwoman chairperson president vice commissioner commissioners board members member staff city town
    county village state township district school schools public resident residents citizen citizens neighbor
    neighbour neighbors neighbours speaker speakers item agenda meeting hearing comment comments session minutes
    committee commission department office division government federal national american united states america
    attorney manager director clerk secretary treasurer engineer planner applicant developer consultant
    representative senator governor judge sheriff chief officer police fire sergeant lieutenant captain detective
    superintendent principal teacher student students pastor reverend father mother parent parents family
    january february march april june july august september october november december monday tuesday wednesday
    thursday friday saturday sunday
    """.split()
)

_DAYS_AND_MONTHS = frozenset(
    "monday tuesday wednesday thursday friday saturday sunday january february march april june july august september october "
    "november december".split()
)

# A name followed by one of these is an entity's name, not a person's ("John Smith Park", "Jones Construction").
ENTITY_WORDS = frozenset(
    """
    park parks center centre centers school schools elementary middle high academy college university library
    bridge boulevard blvd drive street road avenue lane way place court circle highway parkway building hall
    stadium field fields arena memorial foundation fund company co corp corporation construction inc llc lp llp
    ltd associates group law firm realty homes properties property development developments church ministries
    ministry award awards act bill scholarship day week month plan program project trail lake river creek
    museum theater theatre hospital clinic airport station tower towers apartments village estates subdivision
    farms farm industries enterprises partners holdings bank trust insurance motors auto services service
    institute society club league association council committee commission board authority district
    cemetery healthcare health medical care senior refinery point plant mill mills market store shop restaurant
    cafe grill pharmacy energy power electric water gas oil solar wind utilities media news press times gazette
    tribune herald journal post radio tv network studios studio games team center's hall's
    shelter rescue alliance coalition partnership initiative campaign festival fair parade conference summit
    animal animals affairs relations resources works safety transit transportation housing phase
    catholic episcopal lutheran methodist presbyterian
    """.split()
)

# Words after which a name is a public official's in their role: kept as said.
OFFICE_TITLES = frozenset(
    """
    mayor councilman councilwoman councilmember councilor councillor alderman alderwoman alderperson commissioner
    supervisor senator representative rep congressman congresswoman congressperson governor lieutenant judge
    justice sheriff chief superintendent president chairman chairwoman chairperson chair delegate assemblyman
    assemblywoman assemblymember secretary treasurer clerk comptroller auditor director administrator manager
    attorney officer sergeant captain detective deputy trustee gov sen
    """.split()
)
# A title before a name ("Sen. Jane Doe") and a surname after one ("Maria Sen") (#5570).
_TITLES_THAT_ARE_SURNAMES = frozenset({"sen"})
_TWO_WORD_OFFICES = ("council member", "vice mayor", "vice chair", "board member", "city manager", "city attorney",
                     "city clerk", "county judge", "state senator", "state representative", "attorney general",
                     "police chief", "fire chief", "mayor pro")

COURTESY_TITLES = ("mr", "mrs", "ms", "miss", "mister", "dr", "doctor", "mx")

# Given names that are also ordinary words: they start a name only after a cue, never on their own.
AMBIGUOUS_GIVEN = frozenset(
    """
    art bill chance chase dawn faith grant guy hope joy june king lane major mark may page precious price ray rich
    rose sterling summer will april august autumn ivy jewel penny amber crystal ruby pearl angel honor patience
    glory harmony hunter mason cooper carter marshall miles pierce reed noble justice royal queen baby young brown
    white black green gray grey long short little star sky victory destiny trinity duke lord prince christian
    junior senior georgia carolina virginia santa san ed ally
    """.split()
)
# The ones people are commonly called: they start a name on their own too when a surname that is no ordinary word follows
# ("Mark Doe asked", not "Grant Agreement") (#5570). Left out: titles, colours, states and words that open a headline ("Will",
# "Long").
_NAMES_THAT_ARE_WORDS = frozenset(
    """
    ally amber angel april art bill carter chase christian cooper crystal dawn ed faith grant guy hope hunter ivy jewel joy june
    mark marshall mason may miles pearl penny pierce precious ray reed rich rose ruby sterling
    """.split()
)
# The ones that are things as well: a capitalised word before them makes a longer name of a thing ("Public Art Tacoma", "House
# Bill Quenby"), unless it says who the person is ("Director Bill Doe").
_NAMES_THAT_ARE_THINGS = frozenset(
    "ally angel art bill chase christian cooper crystal ed faith grant hope hunter ivy jewel pearl pierce rose ruby sterling".split()
)
_WHO_THEY_ARE = OFFICE_TITLES | frozenset(
    """
    applicant architect captain chair citizen commenter consultant coordinator engineer father homeowner member mother neighbor
    neighbour owner parent pastor planner president principal resident reverend speaker student teacher treasurer veteran
    """.split()
)
# Months that are first names: a name only with a surname after it, and not after a word that makes it a date (#5570).
_MONTHS_THAT_ARE_NAMES = frozenset({"april", "june", "may"})
# What follows a first name that is a word, and is no surname: "Mark Juneteenth", "April Ramadan dinner", "Faith Baptist".
_NOT_SURNAMES = frozenset(
    "assembly baptist christmas diwali easter eid halloween hanukkah juneteenth kwanzaa mall passover pentecostal plaza ramadan "
    "tabernacle temple thanksgiving".split()
)
# The start of a place's name: "Lake Ray Hubbard".
_BEFORE_A_PLACE = frozenset("camp fort ft lake mount mt point port saint san santa st".split())
# Said for short, on a roster in full: "Bill Doe" is the council's William Doe.
_SHORT_FOR = {
    "art": ("arthur",), "bill": ("william",), "billy": ("william",), "ed": ("edgar", "edmund", "edward", "edwin"),
    "fred": ("alfred", "frederick"), "kelly": ("kelley",), "penny": ("penelope",), "ray": ("raymond",), "rich": ("richard",),
    "rose": ("rosemary",), "sally": ("sarah",), "ted": ("edward", "theodore"), "wally": ("wallace", "walter"),
}
# --- Surnames that are common words, or that end a place's name (#5574): "Susan Hall", "Mary Lane" ---
# ``_word_surname`` decides, in this order: a certain sign of a person, an institution's name, another sign of a person's role, a
# sign of a place, a weaker sign of a person, and with no sign at all what our own text shows for that word.
#
# In our own text a first name before one of these is nearly always a person's, so with no sign it is shortened.
_SURNAMES_MOSTLY_PEOPLE = frozenset(
    "banks bridges day fields good hall law laws little long mills parks powers rivers short waters weeks".split()
)
# Of those, the ones that end the name of a day, a law or a city's department about as often: with no sign, "Franklin Day" and
# "Houston Parks" stay.
_MIXED_SURNAMES = frozenset("day law laws parks".split())
# Here it is nearly always a place or a thing ("Tyler Lane", "Willis Towers"), so with no sign it stays.
_SURNAMES_MOSTLY_PLACES = frozenset(
    "bank bridge church court fair field justice lake lane mill park place plant point post power river store street towers way".split()
)
_WORD_SURNAMES = _SURNAMES_MOSTLY_PEOPLE | _SURNAMES_MOSTLY_PLACES
# Of the places, the ones that are hardly ever a surname: "this is Taylor Street" is a street.
_HARDLY_A_SURNAME = frozenset("bank bridge court plant point power river store street towers".split())

# The signs of a person (``_person_sign``).
# What a person does, right after the name. A church or a town may do it too, so a sign of a place comes first.
_ONLY_A_PERSON = frozenset(
    """
    accused addressed argued asked clarified commented complained criticised criticized defended described emphasised emphasized
    explained expressed lives motioned noted objected opposed opposes praised presented questioned raised reported requested said
    says seconded speaks spoke stated suggested supported supports testified testifies thanked told urged urges voiced wondered
    """.split()
)
_THEN = re.compile(
    r"(?:,?[^\S\n]+(?:Jr|Sr|II|III|IV)\b\.?,?)?[*_:]*(?:[^\S\n]*\([^()\n]{1,60}\))?[*_:]*[^\S\n]*(?:[-–—][^\S\n]+)?"
    r"(?:(?:also|then|again|later|briefly)\s+)?([A-Za-z]+)(?!\s+(?:by|due)\b)"
)
_WHO = r"(?:resident|neighbou?r|homeowner|parent|student|mother|father|wife|husband|son|daughter|widow|petitioner|applicant)"
_WHO_ENDS = r"\b(?=\s*(?:[,;:.)]|$)|\s+(?:of|at|from|in|on|near|and|since|for|who|with)\b)"
# "Mary Hall (mother of a commissioner)", and "Susan Lane, a Ward 2 resident,"
_WHO_IN_BRACKETS = re.compile(rf"[*_:]*\s*\((?:[\w'’\-]+\s+){{0,4}}{_WHO}{_WHO_ENDS}", re.IGNORECASE)
_WHO_AFTER_A_COMMA = re.compile(
    rf"[*_]*,\s+(?:(?:also\s+)?(?:an?|another|longtime|lifelong|local|area|nearby)\s+(?:[\w'’\-]+\s+){{0,4}}{_WHO}|resident|homeowner)"
    rf"{_WHO_ENDS}", re.IGNORECASE,
)
# Right before the name: only a person is one of these, and the others may be a church or a company.
_ONLY_A_PERSON_IS = frozenset(
    "citizen coach commenter deacon father firefighter homeowner incumbent mother neighbor neighbour nurse parent resident student "
    "teacher veteran".split()
)
_WHO_BEFORE = (_WHO_THEY_ARE - {"member"}) | _ONLY_A_PERSON_IS | frozenset(
    "appellant claimant defendant homeowners neighbors neighbours petitioner plaintiff residents speakers".split()
)
# The ones an apposition names: "The applicant, Susan Lane, asked". Not "Judge, Quenby Municipal Court" or "Resident, Taylor Lane".
_WHO_APPLIES = frozenset("appellant applicant claimant commenter defendant petitioner plaintiff speaker".split())
# Second first names we hear most: "Susan Ann Lane" is a person, and "Jim Marshall Way" a street named for one. Not "Lee": "Tom Lee
# Park", "Robert E. Lee Day".
_MIDDLE_NAMES = frozenset(
    "ann anne beth elizabeth ellen jane jean jo joy kay louise lynn mae marie michelle nicole ray renee rose sue".split()
)
_PERSON_BEFORE = re.compile(
    r"\b(?:(?:seconded|moved|motioned|motion|second|said|asked)\s+by|(?:behalf|estate|memory)\s+of|according\s+to|the\s+late|name\s+is\s+\w+,)\s+[*_]*$",
    re.IGNORECASE,
)
_ENDS_AN_ASIDE = re.compile(r"[*_]*(?:[,.;)]|$)")
_JUNIOR = re.compile(r",?\s+(?:Jr|Sr)\b")
_WHO_AFTER = re.compile(r",\s+who(?:se)?\b")
_TO_AN_ADDRESS = re.compile(r"[*_\s,;:(–—-]*(?:(?:of|at|from)\s+)?")
_HOUSE_NUMBER_BEFORE = re.compile(r"(?<![\w.#-])\d{1,6}[A-Za-z]?\s+$")
_SAID_BEFORE = re.compile(r"[,?!”\"]\s*sa(?:id|ys)\s+$", re.IGNORECASE)

# The signs of a place, a day, a law or a building (``_place_sign``).
_BEFORE_A_PLACES_NAME = frozenset(
    """
    abutting across along at behind between demolish east existing fronting historic in inside into little near new north off old on
    onto outside past renovate restore south through toward towards west
    """.split()
)
_BEFORE_A_DAYS_NAME = frozenset(
    "a an annual as celebrate celebrates celebrating declare declared declares declaring designate designating one proclaim proclaims "
    "proclaimed proclaiming".split()
)
_A_YEAR = re.compile(r",?\s+(?:19|20)\d\d\b")
_BEFORE_A_LAWS_NAME = frozenset("under via violate violated violates violating".split())
# "The Town of Hope Mills", "Residents of Maggie Lane", "Renovation of Perry Hall"
_HAS_A_PLACES_NAME = frozenset(
    """
    borough city closure college construction county demolition expansion lease maintenance municipality portion reconstruction
    redevelopment rehabilitation renovation renovations reopening repair repairs replacement republic residents restoration
    sections town township university use village
    """.split()
)
# "The Susan Hall case", and not "the Mark Hall gym"
_A_PERSON_HAS = frozenset(
    "appeal application case claim family lawsuit letter matter petition request residence settlement variance".split()
)
_AFTER_A_PLACES_NAME = frozenset(
    """
    abatement access amenities annex apartments area art assessments basement bids block booth budget building campus
    celebration celebrations closure compensation complex concert concerts construction corridor crossing culvert dam
    demolition department design drainage dribblers enforcement entrance event events exhibit exhibits expansion extension
    exterior facility festival firm flooding foundation golf greenway grounds groundwater gym gymnasium history hydro
    hydroelectric improvement improvements interchange intersection irrigation lease library lighting lot maintenance manor
    mansion museum music neighborhood neighbors observance parade parking path patrons pavilion paving playground pond pool
    proclamation program project reconstruction redevelopment regulations rehabilitation renovation renovations rental
    reopening repair repairs replacement residents restoration restroom restrooms roof ruling schedule sewer sidewalk
    sidewalks sign site staff stormwater streetscape students subdivision tenants tract traffic trail trails turbine turf
    utilities venue zone
    """.split()
)
_GOES_ON_AS_A_PLACE = re.compile(
    r"\s+of\s+(?:Administration|Fame|Honor|Justice|Records)\b|\s+at\s+the\s+Capitol\b|"
    r"(?<=parks)(?:,\s+(?:Recreation|Trails)|(?:\s*&|\s+and)\s+(?:Community|Open\s+Space|Rec|Recreation|Trails))\b", re.IGNORECASE,
)
# A capitalised ordinary word goes on to name a thing ("Martin Hall Basketball", "Dorothy Day House"), and these don't: "Susan Hall
# Present", "Susan Banks White", "Susan Little Wolf".
_CARRIES_ON_A_PERSON = (AMBIGUOUS_GIVEN - {"summer", "autumn"}) | frozenset("absent excused next present upon".split())
_LITTLE_WHAT = frozenset("bear eagle elk hawk moon owl soldier thunder wolf".split())
# On the list of first names, and hardly anyone's: "Kohaniki Beach Park", "Elder Law".
_NO_FIRST_NAME = frozenset("beach case efficiency elder ocean".split())
# "Smith and Jefferson Parks": one word for several places.
_SEVERAL_PLACES = frozenset("bridges fields mills rivers towers".split())
# The first word of an institution's name, though the list of first names has it: "Grace Church", "Chase Bank", "Supreme Court".
_INSTITUTIONS = {
    "bank": frozenset("chase dakota webster".split()),
    "church": frozenset(
        "baptist bethany bethel calvary chapel christian emanuel emmanuel faith family grace guadalupe hope immanuel jesus king "
        "lutheran methodist missionary temple trinity xavier zion".split()
    ),
    "court": frozenset("superior supreme".split()),
    "power": frozenset("carolina duke georgia marietta ontario".split()),
}
# First names that are better known as a city's, a state's or a president's.
_BETTER_KNOWN_AS_PLACES = frozenset(
    """
    allen austin brooklyn carolina cheyenne chino cleveland dakota dallas davis draper edmond everett franklin georgia hamilton
    houston india jackson jefferson kennedy kirkland laurel lincoln london madison ontario orlando roosevelt sierra virginia
    washington
    """.split()
)
# "Allen Park asked the county for funding", "Crystal Lake asked", and not "Austin Lane asked"
_ENDS_A_TOWNS_NAME = frozenset("lake mill park point river".split())
_TO_A_PLACE = frozenset("adjacent close moved moving next relocated relocating renamed renaming".split())
_STARTS_A_TOWNS_NAME = frozenset("beach crystal diamond ocean rocky".split())
# Real towns, laws, halls and a company whose name reads as a person's. A sign of a person still wins: "Perry Hall objected".
_PLACES_LIKE_PEOPLE = frozenset(
    pair.strip()
    for pair in """
    barrett law, brady law, charlotte hall, clark mills, clay banks, colton hall, hope mills, jackson mills, jd powers,
    laurel fields, lincoln day, london mills, may day, milton mills, perry hall, red banks, taft law, taft mills, taylor law,
    tracy towers, warner parks, weston mills, wilson mills
    """.replace("\n", " ").split(",")
)
# Known to everyone: never shortened.
_KNOWN_NAMES = frozenset(
    {"rosa parks", "gordon parks", "sandra day o'connor", "frederick law olmsted", "malcolm x", "mother teresa day",
     "peeping tom law"}
)
_STARTS_A_KNOWN_NAME = frozenset(name.split()[0] for name in _KNOWN_NAMES)
# "Thank you Mr. Hall Next speaker", "Next is Mr. Hall Ms. Doe is after"
_NEXT_PERSON = frozenset(["next", *COURTESY_TITLES])
# After "Mr. Good" or "my name is susan long" in captions, these carry on a phrase that isn't a name.
_RUNS_ON = frozenset("afternoon ago back bit day down evening morning more night off out over term time too up while".split())
# In captions, right before the verb: "we miss long lines", and not "thank you miss hall". Not "I" or "to": there it is nearly always
# the title ("aye miss little", heard as "I", and "congratulations to miss long").
_BEFORE_THE_VERB_MISS = frozenset("do just might never not really they we who will would you".split())
_BEFORE_A_MONTH = frozenset("during each early every in last late mid next since the this through thru until".split())
# Pairs that look like a person and are not: real towns whose first word is a first name (from ``public.jurisdictions``), a few
# neighborhoods, companies, a style of building, a talk. Whole pairs only, never an ending: "Mary Falls" and "John Hills" are
# people. Left out: towns that read as a person ("James Hill", "Taylor Springs", "Patrick Springs"). A pair is not kept where the
# text says it is a person: after "my name is", "Ms.", "Applicant" or a zoning case number, before "(resident)", or in a school
# board's text (#5570).
_NOT_A_PERSON = frozenset(
    pair.strip()
    for pair in """
    ash hill, ashley heights, augusta springs, belle valley, benton heights, beverly hills, beverly shores, bonita springs,
    bradley gardens, brooklyn heights, carolina shores, carson valley, chapel hill, cherry hill, cherry hills, cherry ridge,
    cherry valley, chester heights, chino hills, chino valley, clay springs, cleveland heights, clifton gardens, clifton heights,
    crystal falls, crystal hill, crystal springs, dakota ridge, dalton gardens, diamond ridge, diamond springs, ford heights,
    glen acres, glen ridge, glenn heights, gordon heights, holly hill, holly hills, holly ridge, holly springs, hope valley,
    houston acres, jackson heights, jefferson heights, jefferson hills, kelly ridge, kent acres, la valley, lake hill, lake ridge,
    lake valley, lamar heights, laurel heights, lawson heights, leon valley, lincoln heights, lincoln valley, long hill,
    long valley, madison heights, maggie valley, marion heights, mitchell heights, morgan heights, myrtle springs, norton shores,
    ocean acres, ocean ridge, ocean shores, ocean springs, perry heights, porter heights, preston heights, queen valley, red hill,
    red springs, rocky hill, rocky ridge, rocky springs, roosevelt gardens, rose hill, rose valley, ruby hill, rush springs,
    russell gardens, sandy ridge, sandy springs, sandy valley, shaw heights, sierra ridge, sterling downs, sterling heights,
    taft heights, temple hills, temple terrace, vernon hills, virginia gardens, wayne heights, woodson terrace,
    ally financial, art deco, fred meyer, grant thornton, sally beauty, ted talk, ted talks
    """.replace("\n", " ").split(",")
)
_SAID_TO_BE_A_PERSON = re.compile(r"[*_]*\s*\((?:an?\s+|the\s+)?(?:\w+\s+)?(?:resident|neighbou?r|homeowner|applicant|parent|student)", re.IGNORECASE)
# A speaker in a list, in bold, said to be a resident: "**Jane Doe** (resident)", "**Jane Doe (resident of Ward 2)**", "**Jane Doe**,
# a Ward 2 resident". Any first name, not only a known one (#5574).
_LISTED_RESIDENT = re.compile(
    r"\*\*([A-Z][A-Za-z'’\-]+\s+(?:[A-Z][A-Za-z'’\-]*\.?\s+)?[A-Z][A-Za-z'’\-]+)"
    r"(?=(?::?\*\*:?)?\s*\((?:[\w'’\-]+\s+){0,4}(?i:resident|neighbou?r|homeowner)" + _WHO_ENDS + r"|:?\*\*:?,\s+an?\s+(?:[\w'’\-]+\s+){0,4}"
    r"(?:resident|neighbou?r|homeowner)" + _WHO_ENDS + r")"
)
_NOT_NAMED = frozenset("anonymous multiple several unidentified unknown unnamed".split())
_STREET_SHORT = frozenset("st ave rd dr ln ct pl blvd hwy".split())
# Words that end like these are mostly ordinary ("planning", "monthly", "denied"), and some are names ("Fleming", "Kelly",
# "Jared"). The stored list of ordinary words tells which (#5570).
_WORD_ENDING = re.compile(r"(?:ed|ly|ing|ful|ous|ness)$")
# Names the list can't settle: they are words, or parts of words, as well.
_NAMES_WITH_THAT_ENDING = frozenset({"ally", "ed", "precious"})

_SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}
# What a headline may say in capitals right before a person's name: "Approve Jane Doe Settlement", "Resolution Honoring Jane
# Doe", "Applicant Jane Doe" (#5548).
_BEFORE_A_NAME = frozenset(
    """
    accept accepts adopt adopts advance advances appoint appointing appoints approve approves approving authorize authorizes
    authorizing award awards back backs commend commending commends congratulate congratulates congratulating consider considering
    considers decline declines delay delays deny denies denying discuss discusses discussing fire fires grant granting grants hear
    hears hire hires hiring honor honoring honors name names naming ok oks postpone postpones promote promotes promoting
    recognize recognizes recognizing reject rejects rejecting remember remembering remembers review reviews settle settles
    settling sue sues suing table tables thank thanking thanks uphold upholds
    appellant applicant claimant defendant employee owner petitioner plaintiff resident
    """.split()
)
# What a Title Case headline says happened, right after a name: "Jane Doe Settlement Authorized" is about Jane Doe, not about
# something called that (#5548). No word here may be part of a park's, street's, company's or program's name.
RESULT_WORDS = frozenset(
    """
    adopted appeal appeals appealed approval approved authorized claim claims contested continued deferred delayed denial denied
    dismissed granted lawsuit lawsuits litigation passed postponed postpones rejected rescinded revoked settled settlement
    settles sued sues suit tabled terminated upheld variance variances vetoed withdrawn wrongful
    """.split()
)
# What a matter before a council is about, between the name and the result: "Jane Doe Operator License Granted" (#5548).
_MATTER_WORDS = frozenset(
    "discharge employment fence height injury licence license licenses operator operator's permit permits setback termination".split()
)
# "Jane Doe and Associates", "Doe & Sons": a firm, not a person.
_FIRM_AFTER = re.compile(r"\s+(?:&|and)\s+(?:Associates|Sons|Partners|Company|Co)\b")
# Ordinary words of a headline that are nobody's surname: "Mary Ellen Doe Appointment" names Mary Ellen Doe, and "Austin Lease
# Agreement" names no one (#5548). Taken from the commonest words of our own headlines. Leave out words that are surnames too
# (Bond, Levy, Price).
_THING_WORDS = _MATTER_WORDS | frozenset(
    """
    accountability agreement agreements amendment amendments annexation application applications appointment appointments
    area areas assessment audit ave bid bids blvd budget ceasefire ceremony condominiums consent contract contracts demands
    discussion drainage drive-thru easement election elections equipment evaluation event events expansion extension facilities
    facility fee fees focus full hearing hearings hwy improvement improvements interview launch lease leases loan maintenance
    medal modification nomination order ordinance ordinances petition petitions policies policy position presentation
    proclamation proposal proposals ramp rate rates rd reappointment recognition redevelopment removal renewal renovation repair
    replacement report reports request requests resignation resolution resolutions retirement review revision rezoning salary
    sewer sidewalk site sites stormwater suspension tax taxes townhomes traffic update updates wastewater zone zoning
    """.split()
)

STREET_SUFFIX = (
    r"(?:street|st|avenue|ave|road|rd|drive|dr|lane|ln|court|ct|boulevard|blvd|way|place|pl|circle|cir|parkway|"
    r"pkwy|highway|hwy|terrace|ter|trail|trl|loop|run|pike|square|sq|crossing|xing|cove|cv|ridge|point|pt)"
)
# #2607: captions split a house number ("160. 60 Brierfield Avenue", "1 20 Oak St"), so a second short group of digits after
# a period, comma or space still belongs to the number.
_HOUSE_NUM = r"\d{1,6}(?:[.,]?\s\d{1,5})?[A-Za-z]?"
# A name word may itself be a suffix ("Oak Ridge Drive") only when another suffix follows it. Otherwise the first
# suffix ends the address, so "45 Elm Street said the road floods" stops at Street (#4621). The match leaves a
# following full stop in the quote.
_STREET_NAME_WORD = (
    rf"(?:(?!{STREET_SUFFIX}\b)[A-Za-z0-9.'’\-]+|{STREET_SUFFIX}(?=\s+{STREET_SUFFIX}\b))"
)
_NUM_ADDR = rf"{_HOUSE_NUM}(?:\s+{_STREET_NAME_WORD}){{0,4}}\s+{STREET_SUFFIX}\b"
# A full date before a name that ends in a street word is no address: "5-26-26 Example County Fiscal Court Meeting" (#5551).
_FULL_DATE = re.compile(
    r"\b(?:\d{1,2}([-/.])\d{1,2}\1(?:(?:19|20)\d\d|\d\d)|(?:19|20)\d\d([-/.])\d{1,2}\2\d{1,2}"
    r"|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:\s*,\s*|\s+)(?:19|20)\d\d)\b",
    re.I,
)
# "I live at 412 Elm", "my address is 412 Elm Street": the number and up to four words (or up to the suffix).
_ADDR_PERSONAL = re.compile(
    rf"(\b(?:i\s+live\s+(?:over\s+)?at|i\s+live\s+on|i\s+reside\s+at|i'm\s+at|i\s+am\s+at|my\s+address\s+is|"
    rf"(?:my\s+)?home\s+address\s+is|my\s+home\s+is\s+at|my\s+house\s+is\s+at|lives?\s+at|residing\s+at|resides\s+at|"
    rf"address\s+of)[,:]?\s+)"
    rf"((?:{_NUM_ADDR})|\d{{1,6}}[A-Za-z]?(?:\s+(?!and\b|i\b)[A-Za-z][A-Za-z'’\-]*){{1,4}})",
    re.I,
)
# "John Smith of 412 Elm Street", "from 1200 Oak Ridge Drive".
_ADDR_PREP = re.compile(rf"(\b(?:of|at|from|on)\s+)({_NUM_ADDR})", re.I)
# #2607: any house-number street address, with no cue before it ("the rental coming up 160 Brierfield Avenue"), as the
# ingestion scrubber already does (comment_segments rule 2). Words that make it a measurement or a count are not a street.
_NOT_STREET_WORD = (
    r"(?!(?:acres?|feet|foot|miles?|megawatts?|mw|gallons?|on|of|the|from|to|at|and|in|near|off|along|by|units?"
    r"|homes?|houses?|people|jobs|years?|percent|minutes?|trucks?|lanes?)\b)"
)
# #5543: a numbered street counts too ("2310 41st Street demolition ordered"), as it already did after "at".
_ORDINAL = r"\d{1,3}(?:st|nd|rd|th)"
_ADDR_BARE = re.compile(
    rf"()(\b{_HOUSE_NUM}\s+(?:(?:[NSEW]\.?|north|south|east|west)\s+)?"
    rf"(?:{_NOT_STREET_WORD}(?:(?!{STREET_SUFFIX}\b)[A-Za-z][A-Za-z'’\-]*|{_ORDINAL}|{STREET_SUFFIX}(?=\s+{STREET_SUFFIX}\b))\s+){{1,4}}"
    rf"{STREET_SUFFIX}\b)",
    re.IGNORECASE,
)
# "41 19th Alley", and "near 41 Example Alley" with its capitals. Not every number before an alley: "Ordinance 1234 vacating an
# alley", "10 ft Alley" and "2026 Green Alley Program" give no address (#5570).
_ADDR_ALLEY = re.compile(rf"()(\b\d{{1,6}}[A-Za-z]?\s+(?:[NSEW]\.?\s+)?{_ORDINAL}\s+alley\b)", re.IGNORECASE)
_ADDR_NAMED_ALLEY = re.compile(
    r"(\b(?:at|from|near|of|on|to)\s+)((?!(?:19|20)\d\d\b)\d{1,5}\s+(?:(?!(?:Feet|Foot|Ft|Public|Private|Wide)\b)[A-Z][a-z'’\-]+\s+){1,2}Alley\b)"
)
# #5543: an address said without its street word ("Short-term rental at 12 Example Hollow", "12 Brookfield demolition"). A
# number and a capitalised word are more often a count, a time or a route, so it counts only with capitals, after "at" or
# "for" or at the start of a sentence, in a sentence about a home, and never before a word in ``_COUNTED``.
_ADDR_NO_STREET_WORD = re.compile(
    r"(\b[Aa]t\s+|\b[Ff]or\s+|^|(?<=[.!?;:\n]\s))"
    r"((?!(?:19|20)\d\d\b)\d{1,5}\s+(?:(?:North|South|East|West|[NSEW]\.?)\s+)?(?:The\s+)?[A-Z][a-z'’\-]{2,}"
    r"(?:\s+(?!(?:Approved|Denied|Deferred|Tabled|Granted|Continued|Rejected|Upheld|Ordered|Extended|Postponed|Withdrawn|Passe[ds]"
    r"|Fail(?:s|ed)|Despite|After|Amid|Over|With|Until|Pending|Demolition|Variance|Property|Request|Requires|Due|Following)\b)[A-Z][a-z'’\-]{2,})?)"
)
# #5684: the same after a person's name ("Jane Doe of 12 Example Hollow", "from 12 The Example"). The name says whose it is, so
# no word about a home is needed. "12 Example South", "13550 South 1300 West" and "12 East 104th" are streets too.
_ADDR_PERSON_NO_STREET_WORD = re.compile(
    r"((?<=[a-z'’.,]\s)(?:of|from|at)\s+)"
    r"(\d{1,5}[A-JL-Z]?\s+((?:[Tt]he\s+|(?:St|Mt|Ft)\.\s+)?[A-Z][A-Za-z'’\-]+(?:\s+(?:[A-Z][A-Za-z'’\-]+|\d{1,3}(?:st|nd|rd|th)|(?<=North\s)\d{2,5}"
    r"|(?<=South\s)\d{2,5}|(?<=East\s)\d{2,5}|(?<=West\s)\d{2,5})\b){0,2}))"
)
# What makes "12 Example ..." after a name a company, a group or a clock time instead ("Jane Doe of 12 Example LLC", "from 9 AM").
_NOT_AN_ADDRESS = re.compile(
    r"\b(?:llc|inc|corp|co|ltd|lp|llp|group|partners|associates|hospitality|solutions|enterprises|holdings|ventures|capital|"
    r"coalition|foundation|initiative|committee|project|program|plan|am|pm)\b",
    re.IGNORECASE,
)
# Two capitalised words that open a clause, before "of" or "from" and a home's address.
_NAME_OF_A_HOME = re.compile(
    r"(?:^|(?<=[.;:!?\n]\s)|(?<=\n)|(?<=[-*•]\s)|(?<=,\s)|(?<=\band\s)|(?<=\bby\s))"
    r"([A-Z][a-z'’\-]{2,})\s+([A-Z][A-Za-z'’\-]{2,}),?\s+(?:of|from)\s+"
)
# A street's own name, which every other house on it shares: not "SW", "South Main Street" (the rules for a street word, which
# keep a business's address, decide that one) or "St".
_STREET_BY_NAME = re.compile(rf"(?!.*\b(?:{STREET_SUFFIX[3:-1]}|alley)\b)(?=.*(?!(?:north|south|east|west)\b)\b[a-z'’\-]{{4,}})", re.IGNORECASE)
_COUNTED = re.compile(
    r"\b(?:acres?|affordable|apartments?|beds?|bedrooms?|blighted|block|condos?|days?|dogs?|feet|guests?|homes?|hours?|houses?|"
    r"highway|hwy|interstate|route|lots?|minutes?|months?|more|new|additional|nuisances?|vacant|abandoned|dilapidated|dangerous|"
    r"others?|parcels?|people|percent|properties|rooms?|structures?|town\s?homes?|townhouses?|units?|unsafe|votes?|weeks?|years?|"
    r"noon|midnight|eastern|central|mountain|pacific|"
    r"(?:mon|tues|wednes|thurs|fri|satur|sun)day|"
    r"january|february|march|april|may|june|july|august|september|october|november|december)\b",
    re.IGNORECASE,
)
_HOME_MATTER = re.compile(
    r"\b(?:demolish(?:ed|ing)?|demolition|nuisance|dilapidated|septic|setbacks?|groundwater|home\s+occupation|attic|residence|"
    r"homeowners?|single[-\s]family|duplex|fence|garage|driveway|backyard|deck|porch|shed|carport|short[-\s]term\s+rentals?|airbnb)\b",
    re.IGNORECASE,
)


def _home_without_street_word(plain: str, start: int, end: int, opens: bool) -> bool:
    """Whether ``plain[start:end]``, a number and a name, is a home's address and not a count, a time or a route.

    ``opens``: it opens its sentence, where an agenda's own numbering stands too ("39 Appeal of ..."), so the word about a
    home has to follow at once ("12 Brookfield demolition").
    """
    next_word = re.match(r"\s+[A-Za-z\-]+", plain[end:])
    if _COUNTED.search(plain[start:end] + (next_word.group(0) if next_word else "")):
        return False
    if opens:
        return bool(_HOME_MATTER.search(re.match(r"(?:\s+[A-Za-z\-]+){0,3}", plain[end:end + 60]).group(0)))
    # The sentence around it, at most 300 characters each way: captions can run for pages with no full stop.
    before = re.split(_SENTENCE_END, plain[max(0, start - 300):start])[-1]
    after = re.split(_SENTENCE_END, plain[end:end + 300], maxsplit=1)[0]
    return bool(_HOME_MATTER.search(before) or _HOME_MATTER.search(after))


# #4420: an address is kept when its sentence names a business or public place and nothing about a home. Conservative:
# a sentence with both ("rezoning 12 Main St from residential to commercial") still loses the address.
_BUSINESS_WORDS = re.compile(
    r"\b(?:llc|l\.l\.c|inc|incorporated|corp|corporation|company|business(?:es)?|store|shop|restaurant|grill|cafe|"
    r"bar|tavern|hotel|motel|bank|pharmacy|clinic|offices?|plaza|shopping|retail|commercial|industrial|warehouse|"
    r"data\s+center|gas\s+station|dealership|brewery|distillery|factory|plant|headquarters|car\s+wash|"
    r"liquor|tenant\s+space|city\s+hall|town\s+hall|courthouse|fire\s+station|police\s+station|library|"
    r"school|hospital|church|post\s+office)\b",
    re.I,
)
# Meeting places named in a notice ("City Hall Council Chambers, 2201 University Blvd."). Place nouns only: an event
# phrase ("public hearing") would also keep "At the public hearing, Mike Smith of 45 Elm Street". They count only in the
# capitalised name just before an address (``_named_place_before``), never anywhere in the sentence, so "In the council
# chambers tonight, Jane Doe at 12 Oak Avenue" still loses the address. "Annex" needs a second word: "John Annex" is a
# surname.
_MEETING_PLACE_WORDS = re.compile(
    r"\b(?:council\s+chambers?|municipal\s+(?:building|complex|center)|civic\s+center|community\s+center|"
    r"government\s+(?:center|building|plaza)|administration\s+building|annex\s+building|"
    r"(?:county|city|courthouse|government)\s+annex|auditorium|recreation\s+center|board\s+room|"
    r"county\s+(?:building|commission\s+chambers?))\b",
    re.IGNORECASE,
)
_HOME_WORDS = re.compile(
    r"\b(?:i|i'm|i’m|me|my|mine|we|our|us|live|lives|living|reside|resides|residence|residential|resident|residents|"
    r"homeowners?|(?<!funeral\s)(?<!nursing\s)homes?|houses?|single[-\s]family|duplex|apartments?|condo|"
    r"townhomes?|neighbou?rs?|fence|garage|driveway|yard|backyard|deck|porch|pool|shed|carport|"
    r"accessory|short[-\s]term\s+rentals?|airbnb|family|families|variances?)\b",
    re.I,
)
# #5989: a business's everyday name after "doing business as" is no person's, even when it starts like one ("doing business
# as Miss Tea House"). It runs to its last shop word, before any comma, stop or "the agent": a person named after it is
# still shortened, and so is a name with no shop word ("doing business as Jane Doe").
_TRADE_NAME = re.compile(
    r"\b(?:doing\s+business\s+as|trading\s+as|d\s*/\s*b\s*/\s*a|d\.b\.a\.|dba)\s+"
    r"((?:(?!the\s+agent\b)[^\s,.;:!?]+\s+){0,11}"
    r"(?:house|kitchen|bar|grill|cafe|bakery|deli|diner|restaurant|lounge|pub|tavern|pizza|pizzeria|sushi|tacos?|bbq|"
    r"barbecue|coffee|tea|market|mart|store|shop|salon|spa|liquors?|package|club|hotel|inn|brewery|bistro|steakhouse|"
    r"buffet|express|foods?|wings))\b",
    re.I,
)
_SENTENCE_END = re.compile(r"[!?;\n]|\.(?=\s+[A-Z])")


def _business_address(plain: str, start: int, end: int, public_place: bool = False) -> bool:
    """True when the sentence around ``plain[start:end]`` names a business or public place and no home (#4420).

    ``public_place``: the caller already knows the address is a public place (a meeting notice, or a named public place
    just before it), so only the home-word veto applies.
    """
    before = [m.end() for m in _SENTENCE_END.finditer(plain, 0, start)]
    s = before[-1] if before else 0
    # A known public place's address that ends a sentence ("... Municipal Building, 100 Main Street. Residents are
    # invited") swallows its period; the next sentence's words must not decide it. Any other address keeps the next
    # sentence, so "John Smith at 45 Elm Street. We live there." still loses it.
    rest = plain[end:].lstrip()
    if public_place and plain[end - 1:end] == "." and (not rest or rest[0].isupper()):
        e = end
    else:
        after = _SENTENCE_END.search(plain, end)
        e = after.start() if after else len(plain)
    window = plain[s:start] + " " + plain[end:e]
    return (public_place or bool(_BUSINESS_WORDS.search(window))) and not _HOME_WORDS.search(window)


# The capitalised words directly before a comma or preposition: "City Hall Council Chambers" in "City Hall Council
# Chambers, 2201 University Blvd.", "Acme Paving LLC" in "Acme Paving LLC of 300 Industrial Parkway". No comma or
# period inside, at most five words, so "At City Hall, Mike Smith, 96 Maple Street" gives "Mike Smith".
_CAP_RUN_END = re.compile(r"(?:\b[A-Z][A-Za-z'’\-]*\s+){0,4}\b[A-Z][A-Za-z'’\-]*$")
# A meeting notice: "The meeting will be held at 2201 University Blvd."
_HELD_AT = re.compile(r"\b(?:is|are|will\s+be)\s+held\s+at\s+$", re.IGNORECASE)


def _cap_run_before_span(plain: str, pos: int) -> tuple[str, int] | None:
    """The run of capitalised words ending just before ``pos`` (a comma between is skipped) and its start index."""
    base = max(0, pos - 160)
    tail = plain[base:pos].rstrip()
    if tail.endswith(","):
        tail = tail[:-1].rstrip()
    m = _CAP_RUN_END.search(tail)
    return (m.group(0), base + m.start()) if m else None


def _cap_run_before(plain: str, pos: int) -> str | None:
    """The run of capitalised words ending just before ``pos`` (a comma between is skipped), or None."""
    hit = _cap_run_before_span(plain, pos)
    return hit[0] if hit else None


def _is_place_name(run: str) -> bool:
    return bool(_BUSINESS_WORDS.search(run) or _MEETING_PLACE_WORDS.search(run))


# Single-word business/place nouns that are also surnames (#4616). A "First Last" (or "First M. Last" / "Mr. Last")
# ending in one of these counts as a speaker rather than a business, unless a place prefix ("St.", "Mt.", "Ft."),
# an article ("the", "a"), or a place-modifier first word ("Power", "Baptist", "Grace") marks it as a place.
_BUSINESS_SURNAMES = frozenset(
    {"church", "plant", "bank", "store", "shop", "grill", "cafe", "bar", "tavern", "plaza"}
)
# Words in the aggregate given-names list (outside AMBIGUOUS_GIVEN) that mark a place before a business noun
# ("Power Plant", "Baptist Church", "Grace Church", "Ford Plant") rather than a person's first name.
_PLACE_MODIFIER_GIVEN = frozenset(
    {"baptist", "bethany", "chapel", "ford", "grace", "jesus", "lake", "power", "realty", "temple", "utilities"}
)
# Of the first names that are words, the ones that hardly ever start a place's name: "Ed Church, 45 Elm Street" (#5570).
_SURELY_PEOPLE = frozenset("ally april bill ed june mark may penny ray".split())
_PLACE_PREFIX = re.compile(r"\b(?:st|mt|ft|ste|saint|mount|fort)\.?\s+$", re.IGNORECASE)
_ARTICLE_PREFIX = re.compile(r"\b(?:the|a|an|this|that)\s+$", re.IGNORECASE)
_COURTESY_PREFIX = re.compile(r"\b(?:" + "|".join(COURTESY_TITLES) + r")\.?\s+$", re.IGNORECASE)
_MIDDLE_INITIAL_PREFIX = re.compile(r"\b([A-Z][a-z'’\-]+)\s+[A-Z]\.\s+$")


def _person_with_place_surname(plain: str, run: str, run_start: int, given: frozenset[str]) -> bool:
    """True when ``run`` is a person's name whose surname happens to be a business/place word (#4616)."""
    if _MEETING_PLACE_WORDS.search(run):
        return False
    words = run.split()
    if _norm(words[-1]) not in _BUSINESS_SURNAMES:
        return False
    prefix = plain[max(0, run_start - 40):run_start]
    if len(words) == 1:
        if _COURTESY_PREFIX.search(prefix):
            return True
        m = _MIDDLE_INITIAL_PREFIX.search(prefix)
        if m:
            first = _norm(m.group(1))
            return first in given and (
                first in _SURELY_PEOPLE or first not in AMBIGUOUS_GIVEN | _PLACE_MODIFIER_GIVEN | STOPWORDS | ROLE_WORDS
            )
        return False
    if len(words) == 2:
        if "'" in words[0] or "’" in words[0]:
            return False  # possessive ("Joe's Grill", "Mary's Cafe")
        if _PLACE_PREFIX.search(prefix) or _ARTICLE_PREFIX.search(prefix):
            return False
        first = _norm(words[0])
        if first in _SURELY_PEOPLE:
            return True
        if first in AMBIGUOUS_GIVEN or first in STOPWORDS or first in ROLE_WORDS or first in _PLACE_MODIFIER_GIVEN:
            return False
        return first in given
    return False


_SHORT_NAME_END = re.compile(r"\b[A-Z][a-z'’\-]+\s+[A-Z]\.,?\s*$")


def _known_person_before(plain: str, pos: int, given: frozenset[str]) -> bool:
    """True when a person's name ends just before ``pos``: a first name we know, or a name already shortened ("Jane D.")."""
    if _SHORT_NAME_END.search(plain[max(0, pos - 60):pos]):
        return True
    hit = _cap_run_before_span(plain, pos)
    if not hit:
        return False
    run, run_start = hit
    if _is_place_name(run) and not _person_with_place_surname(plain, run, run_start, given):
        return False
    return any(w.strip("'’-").lower() in given for w in run.split()[:-1])


def _named_place_before(plain: str, pos: int, given: frozenset[str] = frozenset()) -> bool:
    """True when the run of capitalised words ending just before ``pos`` names a business or public place."""
    hit = _cap_run_before_span(plain, pos)
    if not hit:
        return False
    run, run_start = hit
    return _is_place_name(run) and not _person_with_place_surname(plain, run, run_start, given)


def _name_before(plain: str, pos: int, given: frozenset[str] = frozenset()) -> bool:
    """True when capitalised words that name no business or public place end just before ``pos``: a speaker's name
    ("Jane Doe at 12 Oak Avenue", "Mike Smith 45 Elm Street"), whose address never stays."""
    hit = _cap_run_before_span(plain, pos)
    if not hit:
        return False
    run, run_start = hit
    return not _is_place_name(run) or _person_with_place_surname(plain, run, run_start, given)


# The chair's sign-up sheet: "Mike Smith, 96 Maple Street".
_ADDR_AFTER_NAME = re.compile(rf"((?:\b[A-Z][a-z'’\-]+|\b[A-Z]\.),\s+)((?i:{_NUM_ADDR}))")
# #5345: a speaker giving an address with no street word ("Pat Example, 12 Brookfield."). Only right after a full name,
# only when the number isn't a year and the one or two capitalised words end the clause.
_ADDR_AFTER_NAME_NO_SUFFIX = re.compile(
    r"((?:\b[A-Z][a-z'’\-]+)\s+(?:[A-Z]\.|[A-Z][a-z'’\-]+),\s+)"
    rf"((?!(?:19|20)\d\d\b)\d{{1,5}}(?:\s+(?!(?i:{STREET_SUFFIX})\b)[A-Z][a-z'’\-]{{2,}}){{1,2}})(?=\s*(?:[.,;!?]|$))"
)

# Cues before a name. Strong ones take lower-case words; weak ones need a capitalised or known given name.
_STRONG_CUE = re.compile(
    r"\b(?:my\s+name(?:'s|’s|\s+is)|name\s+is|names\s+are|"
    r"(?:next|first|last|final)\s+(?:speaker|person|commenter)(?:\s+(?:is|will\s+be|we\s+have\s+is|i\s+have\s+is|would\s+be))?|"
    r"speaker\s+(?:is|will\s+be)|signed\s+up\s+(?:is|was))[,:]?\s+(?:(?:uh|um|er|ah)[,.]?\s+)?",
    re.I,
)
# Weak cues about the speaker or someone they know: any capitalised first word.
_WEAK_CUE = re.compile(
    r"\b(?:i'm|i’m|i\s+am|neighbou?rs?|my\s+(?:friend|neighbou?r|husband|wife|son|daughter|"
    r"mother|father|brother|sister))[,:]?\s+(?:(?:uh|um|er|ah)[,.]?\s+)?",
    re.I,
)
# Weak cues that also precede places and events ("welcome Christmas Extravaganza", "this is Main Street"): the first
# word must be a known given name.
_GREETING_CUE = re.compile(
    r"\b(?:this\s+is|thank\s+you(?:\s+(?:so|very)\s+much)?|thanks|welcome|hello|calling\s+(?:up\s+)?|call\s+up|"
    r"followed\s+by|recogni[sz]e|next\s+up(?:\s+is)?|"
    r"good\s+(?:evening|morning|afternoon))[,:]?\s+(?:(?:uh|um|er|ah)[,.]?\s+)?",
    re.I,
)
# The applicant right after a zoning board's case number: "ZBA 12-26, Jane Doe: variance …", "BZA-13-26 Doe fence", "ZBA Case No.
# 12-26 - Doe" (#5570). The next case number in a list is not an applicant: "ZBA-113-26, ZBA-116-26" (#5822).
_BOARD_CASE = re.compile(
    r"\b(?:ZBA|BZA|ZBOA|BOZA)(?:\s+(?:Case|Appeal|Application|Docket|File|Petition))?(?:\s+(?:No\.?|Number))?[-\s#]*"
    r"\d[\d\-/]*[A-Za-z]?(?:\s*[,:]|\s+[-–—])?\s+(?=[A-Z]['’]?[A-Za-z])(?![A-Z]{2,6}[-\s#]*\d)"
)
# After a last name that is also a word ("Hall", "Young"), what shows that it is the person: "Hall said the yard is small" (#5822).
_ACTS = re.compile(
    r"\s+(?:also\s+|then\s+|later\s+)?(?:said|says|asked|asks|told|stated|states|noted|explained|added|agreed|accepted|requested|sought|seeks"
    r"|proposed|proposes|plans|planned|wants|wanted|urged|argued|spoke|opposed|supported|cited|described|replied|answered|testified"
    r"|confirmed|thanked|offered|presented|appealed|applied|expressed|raised|questioned)\b"
)
# "in Jackson", "near Jackson": the town, even when a Jane Jackson was named before.
_WHERE_WORDS = frozenset("in at near to from around outside downtown".split())
# What makes "Dr. King" the speaker and not Martin Luther King.
_INTRODUCES = re.compile(r"\b(?:name(?:'s|’s|\s+is)|speaker(?:\s+is|\s+will\s+be)?|i'm|i’m|i\s+am)[,:]?\s+$", re.IGNORECASE)
_COURTESY_RE = re.compile(r"\b(" + "|".join(COURTESY_TITLES) + r")(\.?)\s+", re.I)


def _norm(word: str) -> str:
    return word.lower().replace("’", "'").strip("'-")


def _is_cap(word: str) -> bool:
    return word[:1].isupper()


@lru_cache(maxsize=1)
def _default_public_figures() -> frozenset[str]:
    """The reviewed public-figure allow-list (a generated copy of the ``trending_term_public_figure`` seed)."""
    from core_lib.privacy._public_figures_data import PUBLIC_FIGURES

    return PUBLIC_FIGURES


def load_public_figures_csv(path: Path | str) -> frozenset[str]:
    """Lower-case terms and labels from ``trending_term_public_figure.csv`` ("trump", "donald trump", ...)."""
    out: set[str] = set()
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            for key in ("term", "label"):
                v = (row.get(key) or "").strip().lower()
                if v:
                    out.add(re.sub(r"[^a-z' ]", "", v).strip())
    return frozenset(v for v in out if v)


_INNER_DOT = re.compile(r"(?<=[a-z])\.(?=[a-z])")
_NOT_IN_NAME = re.compile(r"[^a-z' \-]")
_NAME_GAP = re.compile(r"[\s\-]+")


def official_name_key(full_name: str) -> Optional[str]:
    """ "first last", lower-case, from an official's full name (middle names and suffixes dropped)."""
    cleaned = (full_name or "").lower()
    words = cleaned.split()
    if not (cleaned.isascii() and "".join(words).isalpha()):  # most names are plain words, and need no patterns (#6054)
        cleaned = _INNER_DOT.sub("", cleaned)  # "a.j." -> "aj."
        words = [w for w in _NAME_GAP.split(_NOT_IN_NAME.sub(" ", cleaned)) if w]
    words = [w.strip("'") for w in words if w.strip("'") not in _SUFFIXES]
    if len(words) < 2:
        return None
    return f"{words[0]} {words[-1]}"


@dataclass
class _Tok:
    text: str
    start: int
    end: int

    @property
    def low(self) -> str:
        return _norm(self.text)


class _Toks(list[_Tok]):
    """The words of one text, and what the surname rules need to know about it (#5574)."""

    school: bool = False
    homes: frozenset[int] = frozenset()  # where each removed address starts


# How sure the words before a name make it that a person is meant.
_GREETED, _CUED = 1, 2  # "this is", "ZBA 12-26": it may still be a place. "My name is", "I'm", "Mrs.": it can't.


def _after_date(plain: str, start: int, end: int, dates: list[tuple[int, int]]) -> Optional[int]:
    """Where an address really starts when its number is part of a date: after the date if a house number follows
    ("5-26-26 412 Example Street"), else nowhere (None)."""
    for a, b in dates:
        if a <= start < b:
            rest = re.match(r"\W*(?=\d)", plain[b:end])
            return b + rest.end() if rest else None
    return start


def _after_money(plain: str, start: int, end: int) -> Optional[int]:
    """Where an address really starts when its number is part of an amount: at the next number if there is one
    ("$1,500 412 Example Street"), else nowhere (None): "$1,500 Example Street repairs" gives no house number (#5560)."""
    if not re.search(r"\$[\d,.]*$", plain[:start]):
        return start
    rest = re.search(r"\s(?=\d)", plain[start:end])
    return start + rest.end() if rest else None


@dataclass
class NameRedactor:
    """Shortens names in served text. Officials are passed per call, so one instance serves every jurisdiction."""

    given: frozenset[str] = field(default_factory=given_names)
    public_figures: frozenset[str] = field(default_factory=_default_public_figures)

    # ----------------------------------------------------------------------------------------------------------------
    def redact(
        self, text: Optional[str], *, official_names: Iterable[str] = (), school: bool = False
    ) -> Optional[str]:
        """``text`` with private names shortened and addresses masked. ``official_names`` are "first last" keys
        (see ``official_name_key``) of the roster officials of the text's government; they are kept as said.

        ``school``: the text is from a school-board meeting, where a named resident may be a student (AGENTS.md:
        never name a minor). Every private name, a lone first name after a cue included, becomes ``[name]``."""
        if not text:
            return text
        text = text.replace(LEGACY_ADDRESS_MASK, ADDRESS_MASK)
        plain, marked = _lift_marks(text)
        edits = self._edits(plain, frozenset(official_names), school)
        if not edits:
            return text
        return _rebuild(plain, marked, edits)

    def redact_segments(
        self, texts: list[str], *, official_names: Iterable[str] = (), school: bool = False
    ) -> list[str]:
        """Redact a timed transcript's cues as one text, so a name split over two cues ("next speaker is John" |
        "Smith of Elm Street") is still found. A replacement lands in the cue where the name starts; the rest of the
        name is removed from the following cue(s). Returns one string per input cue."""
        if not texts:
            return list(texts)
        texts = [t.replace(LEGACY_ADDRESS_MASK, ADDRESS_MASK) if t else t for t in texts]
        starts: list[int] = []
        pos = 0
        for t in texts:
            starts.append(pos)
            pos += len(t) + 1
        plain = " ".join(texts)
        edits = self._edits(plain, frozenset(official_names), school)
        if not edits:
            return list(texts)
        out: list[str] = []
        for k, t in enumerate(texts):
            cs, ce = starts[k], starts[k] + len(t)
            pieces: list[str] = []
            cur = cs
            touched = False
            for s, e, new in edits:
                if e <= cs or s >= ce:
                    continue
                touched = True  # the end of a name alone counts: "John" | "Doe of Elm Street" (#5570)
                if s >= cs:
                    pieces.append(plain[cur:s])
                    pieces.append(new)
                cur = max(cur, min(e, ce))
            pieces.append(plain[cur:ce])
            out.append("".join(pieces).strip() if touched else t)
        return out

    def removed_addresses(self, text: Optional[str]) -> list[str]:
        """The addresses ``redact`` takes out of ``text``, as said (#5543): a record's other fields must not show them."""
        if not text:
            return []
        plain, _ = _lift_marks(text)
        return [plain[s:e] for s, e, _new in self._address_edits(plain)]

    def _address_edits(self, plain: str) -> list[tuple[int, int, str]]:
        edits: list[tuple[int, int, str]] = []
        dates = [m.span() for m in _FULL_DATE.finditer(plain)]
        for rx in (_ADDR_PERSONAL, _ADDR_PREP, _ADDR_AFTER_NAME, _ADDR_AFTER_NAME_NO_SUFFIX, _ADDR_BARE, _ADDR_ALLEY,
                   _ADDR_NAMED_ALLEY, _ADDR_NO_STREET_WORD):
            for m in rx.finditer(plain):
                start = _after_date(plain, m.start(2), m.end(2), dates)
                if start is not None:
                    start = _after_money(plain, start, m.end(2))
                if start is None:
                    continue
                if rx is _ADDR_NO_STREET_WORD and not _home_without_street_word(
                    plain, m.start(2), m.end(2), opens=not m.group(1)
                ):
                    continue
                # A business's or public place's address stays (#4420); one after "I live at" or a name never does.
                # "Mike Smith, 96 Maple Street" is a person's; "Main Street Grill, 45 Broad Street" is the business's.
                # "Name of/from <address>" is how a speaker is introduced, so after "of" or "from" the address is kept
                # only when the words just before name a business or public place ("Acme Paving LLC of 300 ...").
                # After "at", "on" or no word at all, a speaker's name just before means a home ("Jane Doe at 12 Oak
                # Avenue", "Mike Smith 45 Elm Street"), even when the sentence names a public place.
                prep = m.group(1).strip().lower() if rx is _ADDR_PREP else ""
                named_place = False
                if rx in (_ADDR_BARE, _ADDR_ALLEY, _ADDR_NAMED_ALLEY, _ADDR_NO_STREET_WORD) or prep in ("at", "on"):
                    cue = m.start(1)
                    named_place = _named_place_before(plain, cue, self.given)
                    maybe_business = not _name_before(plain, cue, self.given)
                elif rx is _ADDR_AFTER_NAME:
                    maybe_business = named_place = _named_place_before(plain, m.start(2), self.given)
                elif prep in ("of", "from"):
                    maybe_business = named_place = _named_place_before(plain, m.start(1), self.given)
                else:
                    maybe_business = False
                notice = maybe_business and bool(_HELD_AT.search(plain[max(0, m.start(2) - 40):m.start(2)]))
                public_place = notice or named_place
                if maybe_business and _business_address(plain, m.start(2), m.end(2), public_place=public_place):
                    continue
                if not _overlaps(edits, start, m.end(2)):
                    edits.append((start, m.end(2), ADDRESS_MASK))
        self._person_place_edits(plain, edits)
        return edits

    def _person_place_edits(self, plain: str, edits: list[tuple[int, int, str]]) -> None:
        """Add the addresses said without a street word right after a person's name (#5684), and then every other number
        on the same named street, whoever it follows."""
        streets: set[str] = set()
        for m in _ADDR_PERSON_NO_STREET_WORD.finditer(plain):
            after = re.match(r"(?:\s+[A-Za-z\-]+)?", plain[m.end(2):]).group(0)
            if _NOT_AN_ADDRESS.search(m.group(2) + after) or _COUNTED.search(m.group(2) + after):
                continue
            if re.match(r"(?:19|20)\d\d\s", m.group(2)) and is_ordinary(m.group(3).split()[0].lower()):
                continue  # "Jane D. of 2026 Presentation"
            if _BUSINESS_WORDS.search(m.group(2) + after) or not _known_person_before(plain, m.start(1), self.given):
                continue
            if _STREET_BY_NAME.match(m.group(3)):
                streets.add(m.group(3))
            if not _overlaps(edits, m.start(2), m.end(2)):
                edits.append((m.start(2), m.end(2), ADDRESS_MASK))
        for street in streets:
            for m in re.finditer(rf"\b\d{{1,5}}[A-Z]?\s+{re.escape(street)}\b", plain, re.IGNORECASE):
                if not _overlaps(edits, m.start(), m.end()):
                    edits.append((m.start(), m.end(), ADDRESS_MASK))

    def _edits(self, plain: str, officials: frozenset[str], school: bool = False) -> list[tuple[int, int, str]]:
        edits = self._address_edits(plain)
        # A trade name is read as "llc," of the same length: never a name itself, nor the start of the next one (#5989).
        plain = _TRADE_NAME.sub(lambda m: m.group(0)[: m.start(1) - m.start()] + "llc,".ljust(len(m.group(1)))[: len(m.group(1))], plain)
        toks = _Toks(_Tok(m.group(0), m.start(), m.end()) for m in _WORD_RE.finditer(plain))
        toks.school, toks.homes = school, frozenset(e[0] for e in edits)
        cased = _is_cased(plain, toks)
        names = [e for e in self._name_edits(plain, toks, officials, cased, school) if not _overlaps(edits, e[0], e[1])]
        edits.extend(names)
        self._last_names_alone(plain, toks, names, officials, edits)
        # "Mr. Smith." -> "Mr. S." rather than "Mr. S..".
        edits = [
            (s, e + 1, new) if new.endswith(".") and plain[e:e + 1] == "." else (s, e, new) for s, e, new in edits
        ]
        return sorted(edits)

    def _last_names_alone(
        self, plain: str, toks: _Toks, names: list[tuple[int, int, str]], officials: frozenset[str],
        edits: list[tuple[int, int, str]],
    ) -> None:
        """Add the later uses of a resident's last name by itself: "ZBA 12-26: Jane Doe asked for a fence. Doe said ..." (#5822).

        Only for someone the text shows to be a resident: the applicant after a zoning case number, or a person named with
        their home. A roll of officials is often incomplete, so any other last name alone may be a member's vote ("passed 3-2,
        Doe and Roe opposed") and stays. Not an official's last name, nor the word inside a longer name: a business, a street, a place ("Doe Automotive", "Doe
        Road", "Mount Doe"). A last name that is an ordinary word is taken only where the person speaks or acts."""
        first_said: dict[str, int] = {}
        applicants = {m.end() for m in _BOARD_CASE.finditer(plain)}
        for start, end, _new in names:
            if start not in applicants and not any(end < h <= end + 6 for h in toks.homes):  # "Jane Doe of 12 Oak St"
                continue
            words = [t for t in toks if start <= t.start and t.end <= end and t.low.rstrip(".") not in _SUFFIXES]
            if words and (len(words) > 1 or toks[0].start < start):
                low = _possessive(words[-1].low)[0]
                if len(low) > 2 and _is_cap(words[-1].text):
                    first_said[low] = min(end, first_said.get(low, end))
        titled = {b.low for a, b in zip(toks, toks[1:]) if a.low.rstrip(".") in OFFICE_TITLES}
        for low in [w for w in first_said if w in titled or any(o.split(" ")[-1] == w for o in officials)]:
            del first_said[low]
        if not first_said:
            return
        for i, t in enumerate(toks):
            low = _possessive(t.low)[0]
            if first_said.get(low, len(plain)) >= t.start or not _is_cap(t.text) or _overlaps(edits, t.start, t.end):
                continue
            before = toks[i - 1] if i and not plain[toks[i - 1].end:t.start].strip() else None
            after = toks[i + 1] if i + 1 < len(toks) and not plain[t.end:toks[i + 1].start].strip() else None
            if after and _is_cap(after.text):
                continue
            if before and (before.low in _WHERE_WORDS or (_is_cap(before.text) and before.low not in STOPWORDS)):
                continue
            if (is_ordinary(low) or low in _WORD_SURNAMES) and not _ACTS.match(plain, t.end):
                continue
            edits.append((t.start, t.end, NAME_MASK if toks.school else _initial(t.text)))

    # ----------------------------------------------------------------------------------------------------------------
    def _name_edits(
        self, plain: str, toks: _Toks, officials: frozenset[str], cased: bool, school: bool = False
    ) -> list[tuple[int, int, str]]:
        by_start = {t.start: i for i, t in enumerate(toks)}
        edits: list[tuple[int, int, str]] = []
        taken: set[int] = set()

        def tok_at(pos: int) -> Optional[int]:
            return by_start.get(pos)

        # 1. Courtesy titles: "Mr. Smith" -> "Mr. S."; "Dr. Jane Smith" -> "Dr. Jane S.".
        for m in _COURTESY_RE.finditer(plain):
            i = tok_at(m.end())
            if i is None or i in taken:
                continue
            span = self._span(plain, toks, i, strong=True, after_title=True, officials=officials)
            if not span:
                continue
            a, b = span
            words = [toks[k] for k in range(a, b + 1)]
            speaks = bool(_INTRODUCES.search(plain[max(0, m.start() - 40):m.start()]))
            if self._keep(plain, toks, a, b, officials, courtesy=True, person=speaks):
                taken.update(range(a, b + 1))
                continue
            if school:
                new = NAME_MASK
            elif len(words) == 1:
                new = _initial(words[0].text)
            else:
                new = _first_l(words[0].text, words[-1].text)
            edits.append((words[0].start, words[-1].end, new))
            taken.update(range(a, b + 1))

        # 2. Cued names.
        # In mixed-case text every cue needs a capitalised name; lower-case captions rely on strong cues.
        for rx, strong, need_given in ((_STRONG_CUE, True, False), (_WEAK_CUE, False, False), (_GREETING_CUE, False, True)):
            for m in rx.finditer(plain):
                i = tok_at(m.end())
                if i is None or i in taken:
                    continue
                # "The park's name is Lincoln Park"
                cue = _GREETED if need_given or m.group(0)[:4].lower() == "name" else _CUED
                if need_given and toks[i].low not in self.given:
                    continue
                # A title after the cue: an office keeps the name; a courtesy title was handled above.
                if toks[i].low.rstrip(".") in COURTESY_TITLES:
                    continue
                if self._title_at(plain, toks, i) or _two_word_office(toks, i):
                    span = self._span(plain, toks, i + (2 if _two_word_office(toks, i) else 1), strong=True)
                    if span:
                        taken.update(range(span[0], span[1] + 1))
                    continue
                span = self._span(plain, toks, i, strong=strong, need_cap=cased and not strong, officials=officials, cue=cue)
                if span and not self._shorten(plain, toks, span, officials, edits, taken, school=school, cued=True):
                    self._look_again(plain, toks, span, officials, taken)

        # 3. The applicant after a zoning board's case number, whatever the first name is, or by surname only.
        for m in _BOARD_CASE.finditer(plain):
            i = tok_at(m.end())
            if i is not None and i not in taken:
                self._applicant(plain, toks, i, officials, edits, taken, school=school)

        # 4. "**Jane Doe** (resident)" in a list of speakers.
        for m in _LISTED_RESIDENT.finditer(plain):
            a = tok_at(m.start(1))
            b = next((k for k in range(a, len(toks)) if toks[k].end >= m.end(1)), None) if a is not None else None
            if a is None or b is None or b <= a or any(k in taken for k in range(a, b + 1)):
                continue
            a = self._listed_name(toks, a, b)
            if a is None:
                continue
            self._shorten(plain, toks, (a, b), officials, edits, taken, school=school, person=True)

        # 4b. "Zorblat Doe of 12 Example Street": the words before "of" and a home are a person's, known first name or not (#5684).
        for m in _NAME_OF_A_HOME.finditer(plain):
            if m.end() not in toks.homes:
                continue
            a, b = tok_at(m.start(1)), tok_at(m.start(2))
            if a is None or b is None or any(k in taken for k in range(a, b + 1)) or self._listed_name(toks, a, b) != a:
                continue
            if is_ordinary(toks[b].low):  # "Final Approval of", "Zoning Appeal of"
                continue
            self._shorten(plain, toks, (a, b), officials, edits, taken, school=school, person=True)

        # 5. Bare names: a known given name + capitalised surname(s), anywhere.
        for i, t in enumerate(toks):
            if i in taken or not _is_cap(t.text):
                continue
            if t.low in AMBIGUOUS_GIVEN:
                if t.low not in _NAMES_THAT_ARE_WORDS or not self._surname_follows(plain, toks, i):
                    continue
            elif t.low not in self.given:
                continue
            if t.low in STOPWORDS or (t.low in ROLE_WORDS and t.low not in _MONTHS_THAT_ARE_NAMES):
                continue
            span = self._span(plain, toks, i, strong=False, need_cap=True, officials=officials)
            if span and span[1] > span[0]:
                if not self._shorten(plain, toks, span, officials, edits, taken, school=school):
                    self._look_again(plain, toks, span, officials, taken)
        return edits

    def _listed_name(self, toks: _Toks, a: int, b: int) -> Optional[int]:
        """Where the name starts in the words from ``a`` to ``b``, in bold in a list of speakers: after "Deacon" in "Deacon Jane
        Doe". None when they name no one ("Anonymous Caller", "Quenby Farms"), or an official by title."""
        while b - a > 1 and (toks[a].low in _WHO_BEFORE | ROLE_WORDS | set(COURTESY_TITLES) or (
            is_ordinary(toks[a].low) and toks[a].low not in self.given and toks[a + 1].low in self.given
        )):
            a += 1
        first, last = toks[a].low, toks[b].low
        if first in _NOT_NAMED | OFFICE_TITLES or (_is_entity(last) and last not in _WORD_SURNAMES):
            return None
        if last in _WHO_THEY_ARE and first not in self.given and is_ordinary(first):  # "Concerned Citizen", "Community Member"
            return None
        if any(toks[k].low in _INSTITUTIONS.get(last, ()) for k in range(a + 1, b)):
            return None
        for w in (toks[k].low for k in range(a, b)):
            if w not in _WORD_SURNAMES | AMBIGUOUS_GIVEN and (_is_entity(w) or w in STOPWORDS | _THING_WORDS):
                return None
        return a

    def _look_again(
        self, plain: str, toks: list[_Tok], span: tuple[int, int], officials: frozenset[str], taken: set[int]
    ) -> None:
        """Free the words after the first of a phrase that was kept, so a name inside it is still found: "Grant Maria Doe
        Permit" isn't a person's name, and "Maria Doe" is (#5570). Not when the phrase starts with a plain first name ("Jane
        Mary Doe Medal"), and never for an official or a public figure."""
        a, b = span
        low = toks[a].low
        plain_first_name = low in self.given and low not in AMBIGUOUS_GIVEN and not _WORD_ENDING.search(low)
        if b > a and not plain_first_name and not self._public_person(plain, toks, a, b, officials):
            taken.difference_update(range(a + 1, b + 1))

    @staticmethod
    def _title_at(plain: str, toks: list[_Tok], k: int) -> bool:
        """Whether token ``k`` is an office's title. "Sen" is one in "Sen. Jane Doe", and a surname in "Maria Sen"."""
        if toks[k].low not in OFFICE_TITLES:
            return False
        if toks[k].low not in _TITLES_THAT_ARE_SURNAMES:
            return True
        after = toks[k + 1] if k + 1 < len(toks) else None
        if not after or plain[toks[k].end:after.start].strip() not in ("", ".") or after.low in STOPWORDS:
            return False  # "my name is Sen, Maria Sen", "my name is Sen and"
        if not k:
            return True
        before = toks[k - 1]
        if plain[before.end:toks[k].start].strip() not in ("", ".") or not _is_cap(before.text):
            return True
        return is_ordinary(before.low) and before.low not in _NAMES_THAT_ARE_WORDS and before.low not in COURTESY_TITLES

    def _another_person(self, plain: str, toks: list[_Tok], k: int) -> bool:
        """Whether someone else's name starts at token ``k``, right after a name: "Maria Doe John Q. Smith is next", as
        captions and lists run people together (#5570). Not when the capitals end in an entity's name."""
        if k >= len(toks) or toks[k].low not in self.given or toks[k].low in AMBIGUOUS_GIVEN or not _is_cap(toks[k].text):
            return False
        n, last = k + 1, None
        while n < len(toks) and plain[toks[n - 1].end:toks[n].start].strip() in ("", "."):
            initial = len(toks[n].text) == 1
            if not _is_cap(toks[n].text) or (toks[n].low in STOPWORDS and not initial) or _is_entity(toks[n].low):
                break
            if not initial and last is None:
                last = n
            if "\n" in plain[toks[n].end:toks[n].end + 1]:
                n += 1
                break
            n += 1
        if last is None or last > k + 2 or not _nameish(toks[last].low):
            return False
        low = _possessive(toks[last].low)[0]
        if (is_ordinary(low) and last == k + 1) or low in _THING_WORDS | RESULT_WORDS | _NOT_SURNAMES:
            return False  # "Jane A. Hills" is a person, and "Luke Doe Fletcher Operator License": Fletcher is nobody's first name here
        return n >= len(toks) or not (_is_cap(toks[n].text) and _is_entity(toks[n].low))

    @staticmethod
    def _saint(plain: str, toks: list[_Tok], k: int) -> bool:
        """Whether token ``k`` starts a surname in two words: "Jane St. Clair", not "James St. paving" (#5570)."""
        if k + 1 >= len(toks) or toks[k].low.rstrip(".") != "st" or not _is_cap(toks[k].text):
            return False
        after = toks[k + 1]
        low = _possessive(after.low)[0]
        return (
            _is_cap(after.text) and plain[toks[k].end:after.start].strip() in ("", ".")
            and not (is_ordinary(low) or _is_entity(low) or low in STOPWORDS | ROLE_WORDS)
        )

    def _surname_follows(self, plain: str, toks: _Toks, i: int, cue: int = 0) -> bool:
        """Whether token ``i``, a first name that is also a word, has a surname after it: "Mark Doe asked", and not "Grant
        Agreement", "Rose Garden" or "Public Art Tacoma" (#5570)."""
        if i + 1 >= len(toks):
            return False
        last = toks[i + 1]
        if plain[toks[i].end:last.start].strip() or not _is_cap(last.text):
            return False
        if last.text.isupper() and len(last.text) > 1 and (not toks[i].text.isupper() or len(last.text) < 3):
            return False  # "Mark HB 12", "HOPE VI"
        if i and toks[i - 1].low in _BEFORE_A_PLACE and _is_cap(toks[i - 1].text):
            # "Lake Ray Hubbard", and not "Paving on Elm St. Mark Doe objected"
            street = i > 1 and toks[i - 1].low == "st" and _is_cap(toks[i - 2].text) and toks[i - 2].low not in STOPWORDS
            if not (street and not plain[toks[i - 2].end:toks[i - 1].start].strip()):
                return False
        # "Motion to Grant Maria Doe a variance"
        if toks[i].low == "grant" and last.low in self.given and i + 2 < len(toks) and _is_cap(toks[i + 2].text):
            if plain[last.end:toks[i + 2].start].strip() in ("", "."):
                return False
        if toks[i].low in _MONTHS_THAT_ARE_NAMES and i and toks[i - 1].low in _BEFORE_A_MONTH:
            return False  # "in June Quenby asked"
        if i and not plain[toks[i - 1].end:toks[i].start].strip() and _is_cap(toks[i - 1].text):
            if toks[i].low in _NAMES_THAT_ARE_THINGS and (
                toks[i - 1].low not in STOPWORDS | RESULT_WORDS | _BEFORE_A_NAME | _WHO_THEY_ARE
            ):
                return False
        low = _possessive(last.low)[0]
        if low.rstrip(".") in _STREET_SHORT:  # "Pierce St. paving", not "Mark St. Clair"
            return self._saint(plain, toks, i + 1)
        if low in _WORD_SURNAMES:
            return self._word_surname(plain, toks, i, i + 1, cue)  # "Mark Hall asked" (#5574)
        if is_ordinary(low) or _is_entity(low) or low in _THING_WORDS | RESULT_WORDS | _NOT_SURNAMES:
            # "Mark Wood asked": an ordinary word, and then something only a person does (#5574).
            after = toks[i + 2] if i + 2 < len(toks) else None
            return (
                after is not None and after.low in _ONLY_A_PERSON and not plain[last.end:after.start].strip() and last.low == low
                and not _is_entity(low) and toks[i].low not in _STARTS_A_TOWNS_NAME
                and not self._place_sign(plain, toks, i, i + 1, low)
                and low not in _THING_WORDS | RESULT_WORDS | _NOT_SURNAMES | STOPWORDS | ROLE_WORDS
            )
        return True

    def _applicant(
        self, plain: str, toks: _Toks, i: int, officials: frozenset[str], edits: list[tuple[int, int, str]],
        taken: set[int], *, school: bool,
    ) -> None:
        """Shorten the applicant named from token ``i``, right after a zoning board's case number (#5570)."""
        span = self._span(plain, toks, i, strong=False, need_cap=True, officials=officials, cue=_GREETED)
        if not span and toks[i].low in AMBIGUOUS_GIVEN and self._surname_follows(plain, toks, i):
            span = (i, i + 1)  # "Will Doe": here it can only be a person.
        if not span:
            return
        a, b = span
        # "BZA 12-26 Special Exception", "Front Yard Reduction"
        named = toks[a].low in self.given or toks[a].low in _NAMES_THAT_ARE_WORDS
        if not named and all(is_ordinary(toks[k].low) for k in range(a, b + 1)):
            return
        if any(
            toks[k].low in _THING_WORDS | RESULT_WORDS
            or (_is_entity(toks[k].low) and not (k > a and _possessive(toks[k].low)[0] in _WORD_SURNAMES))  # "Susan Hall variance"
            for k in range(a, b + 1)
        ):
            return
        if b > a:
            if not self._shorten(plain, toks, span, officials, edits, taken, school=school, person=True):
                self._look_again(plain, toks, span, officials, taken)
            return
        # "Michael Long": a surname no other rule takes, because it is a very common word.
        k = a + 2 if a + 2 < len(toks) and len(toks[a + 1].text) == 1 else a + 1  # "Michael J. Long"
        if toks[a].low in self.given and k < len(toks) and toks[k].low in AMBIGUOUS_GIVEN:
            last = toks[k]
            if _is_cap(last.text) and re.fullmatch(r"\s+(?:[A-Z]\.?\s+)?", plain[toks[a].end:last.start]):
                taken.update(range(a, k + 1))
                edits.append((toks[a].start, last.end, NAME_MASK if school else _first_l(toks[a].text, last.text)))
                return
        # One word: a surname, unless it is a word ("Fence variance"), the first of two people ("John and Amy Q.") or a
        # business's name ("Doe tree service"). A surname can be a first name too ("Nolan nonconforming structure").
        if is_ordinary(toks[a].low) or self._keep(plain, toks, a, b, officials):
            return
        if toks[a].low in self.given and a + 1 < len(toks) and toks[a + 1].low == "and":
            return
        if any(_is_entity(t.low) for t in toks[a + 1:a + 3]):
            return
        taken.add(a)
        edits.append((toks[a].start, toks[a].end, NAME_MASK if school else _initial(toks[a].text)))

    # ----------------------------------------------------------------------------------------------------------------
    def _span(
        self,
        plain: str,
        toks: _Toks,
        i: int,
        *,
        strong: bool,
        need_cap: bool = False,
        after_title: bool = False,
        officials: frozenset[str] = frozenset(),
        cue: int = 0,
    ) -> Optional[tuple[int, int]]:
        """(first, last) token index of the name starting at token ``i``, or None when it isn't a name."""
        cue = cue or (_CUED if strong or after_title else 0)
        if i >= len(toks):
            return None
        first = toks[i]
        if after_title and self._titled_word(plain, toks, i):
            return i, i
        month = first.low in _MONTHS_THAT_ARE_NAMES and (strong or after_title or self._surname_follows(plain, toks, i, cue))
        if not (month or _nameish(first.low)) or len(first.low) < 2 or (_is_entity(first.low) and first.low != "bill"):
            return None
        if not strong and not after_title and not (_is_cap(first.text) or first.low in self.given):
            return None
        if need_cap and not _is_cap(first.text):
            return None
        # Mixed-case text: a capitalised first word takes only capitalised words after it ("Ms. Jane Doe said").
        # Lower-case captions: only a strong cue, or a title before a known given name, carries on past one word.
        case_locked = _is_cap(first.text)
        if not case_locked and after_title and first.low not in self.given:
            return i, i
        j = i
        # At most three words (first, middle, last): a longer capitalised run is a title or an entity's name.
        while j + 1 < len(toks) and j - i < 2:
            nxt = toks[j + 1]
            gap = plain[toks[j].end:nxt.start]
            if gap.strip() not in ("",):
                break
            low = nxt.low.rstrip(".")
            if low in _SUFFIXES:
                j += 1
                continue
            if j > i and "\n" in gap and self._another_person(plain, toks, j + 1):
                break
            if j == i and self._saint(plain, toks, j + 1):
                j += 2
                break
            if j - i < 2 and self._middle_initial(plain, toks, i, j + 1, spoken=strong and not case_locked, cue=cue):
                # After one first name, or two: "Jane A. Doe", "Emily Ann Q. Doe" (#5570).
                if j == i or nxt.low in self.given or toks[j].low in self.given:
                    j += 2
                    break
            if self._word_surname(plain, toks, i, j + 1, cue, spoken=strong or after_title):
                j += 1
                continue
            if not _nameish(nxt.low) or len(nxt.low) < 2 or _is_entity(low):
                break
            # "JOHN STANDS": an all-capitals word after a normal one is shouting or a heading, not a surname.
            if nxt.text.isupper() and len(nxt.text) > 1 and not first.text.isupper():
                break
            # After a weak cue or bare given name, the surname must look like one (capitalised).
            if (need_cap or not strong or case_locked) and not _is_cap(nxt.text):
                break
            # "Jane Doe Settlement Authorized": the third word says what happened, it isn't her surname. "Hamilton Appeal
            # Continued": neither is the second (#5548).
            matter = self._matter_at(plain, toks, j + 1, words=2) if j > i else self._result_at(plain, toks, j + 1)
            if matter and self._starts_alone(plain, toks, i):
                break
            j += 1
        if j - i == 2 and self._fourth_name(plain, toks, i, j, officials, cue):
            j += 1
        elif j - i == 2 and toks[j - 1].low not in self.given and len(toks[j - 1].text) > 1 and self._another_person(plain, toks, j):
            j -= 1  # "Maria Doe John Q. Smith is next"
        # Drop trailing generational suffixes from the span.
        while j > i and toks[j].low.rstrip(".") in _SUFFIXES:
            j -= 1
        # A weak cue with a lone lower-case word is not a name ("I'm happy").
        if not strong and not after_title and j == i and not _is_cap(first.text):
            return None
        return i, j

    def _middle_initial(self, plain: str, toks: _Toks, i: int, k: int, *, spoken: bool, cue: int = 0) -> bool:
        """Whether token ``k``, in the name from token ``i``, is a middle initial with a surname after it: "Jane A. Doe", "Jane A
        Doe" (#5548). ``spoken``: lower-case captions after "my name is", where "a" and "i" are words ("my name is jane i live
        here")."""
        if k + 1 >= len(toks) or len(toks[k].text) != 1 or toks[k - 1].low == "ward":  # "Ward I Vacancy"
            return False
        last = toks[k + 1]
        low = last.low.rstrip(".")
        if plain[toks[k].end:last.start].strip() not in ("", ".") or len(low) < 2:
            return False
        if spoken:
            if toks[k].low in ("a", "i"):
                return False
        elif not (_is_cap(toks[k - 1].text) and _is_cap(toks[k].text) and _is_cap(last.text)):
            return False
        elif last.text.isupper() and not toks[k - 1].text.isupper():
            return False
        if self._word_surname(plain, toks, i, k + 1, cue, spoken=spoken):
            return True  # "Susan J. Hall" (#5574)
        return _nameish(last.low) and not _is_entity(low) and low not in _SUFFIXES | _THING_WORDS | RESULT_WORDS

    # --- Surnames that are common words (#5574) ---------------------------------------------------------------------
    @staticmethod
    def _titled_word(plain: str, toks: _Toks, i: int) -> bool:
        """Whether token ``i``, right after a courtesy title, is a surname that is a common word: "Mr. Hall"."""
        low = _possessive(toks[i].low)[0]
        if low not in _WORD_SURNAMES or _GOES_ON_AS_A_PLACE.match(plain, toks[i].end):
            return False
        title = toks[i - 1]
        short = title.low.rstrip(".")
        after = toks[i + 1] if i + 1 < len(toks) and not plain[toks[i].end:toks[i + 1].start].strip() else None
        if after and (after.low in _RUNS_ON or after.low in _WORD_SURNAMES):
            return False  # "mr good evening", "mr long lane"
        ends = not after or after.low in STOPWORDS | _ONLY_A_PERSON | _NEXT_PERSON
        if title.text == "MS" and plain[title.end:title.end + 1] != "." and low in _MIXED_SURNAMES | {"power", "river", "rivers"}:
            return False  # Mississippi's law, a "MS Day" for multiple sclerosis
        if not _is_cap(toks[i].text):  # "mr hall asked", "thank you miss hall"
            said = [t.low for t in toks[max(i - 3, 0):i - 1]]
            if short == "miss" and (
                low in _HARDLY_A_SURNAME or (said and said[-1] in _BEFORE_THE_VERB_MISS and said != ["thank", "you"])
            ):
                return False  # "to miss court", "we miss long lines"
            return low in _SURNAMES_MOSTLY_PEOPLE or (short in ("miss", "mr", "mrs", "ms", "mister") and ends)
        if short == "doctor" and low == "day":
            return False
        if short == "dr" and low in _SURNAMES_MOSTLY_PLACES and i > 1 and not plain[toks[i - 2].end:title.start].strip():
            before = toks[i - 2]
            if _is_cap(before.text) and before.low not in STOPWORDS | ROLE_WORDS | _WHO_THEY_ARE | _BEFORE_A_NAME:
                return False  # "Elm Dr. Park improvements"
        return ends or not _is_cap(after.text)

    def _word_surname(
        self, plain: str, toks: _Toks, a: int, b: int, cue: int = 0, *, spoken: bool = False
    ) -> bool:
        """Whether token ``b`` is the surname of the person named from token ``a``, though it is a common word or ends many
        places' names: "Susan Hall asked", "my name is Mary Lane", and not "at Colton Hall" or "Tyler Lane closure"."""
        first, last = toks[a], toks[b]
        low = _possessive(last.low)[0].rstrip(".")
        if low not in _WORD_SURNAMES:
            return False
        if {first.low, toks[max(a - 1, 0)].low} & _STARTS_A_KNOWN_NAME and any(
            " ".join(t.low for t in toks[n:m] if len(t.low.rstrip(".")) > 1 or t.low == "x") in _KNOWN_NAMES
            for n, m in ((a, b), (a, b + 1), (max(a - 1, 0), b + 1), (a, b + 2))
        ):
            return False
        surely = first.low in _SURELY_PEOPLE or first.low in ("al", "drew", "max")
        if not surely and (first.low in _THING_WORDS | ROLE_WORDS or _is_entity(first.low)):
            return False  # "Family Law", "Power Plant"
        if cue < _CUED and first.low not in self.given and first.low not in _NAMES_THAT_ARE_WORDS:
            return False
        after = toks[b + 1] if b + 1 < len(toks) and not plain[last.end:toks[b + 1].start].strip() else None
        if after and _is_cap(after.text) and _is_entity(after.low) and not (cue >= _CUED and after.low in _WORD_SURNAMES):
            return False  # "Pat Quenby Little League": the league's name, and the words before "Little" are looked at without it
        middle = [toks[n].low for n in range(a + 1, b) if len(toks[n].low.rstrip(".")) > 1]
        title = toks[a - 1].low.rstrip(".") if a else ""
        if cue >= _CUED and title in COURTESY_TITLES and self._an_abbreviation(plain, toks, a - 1):
            cue = 0
        if after and _is_cap(after.text) and _is_cap(last.text) and after.low not in STOPWORDS:
            longer = self._person_sign(plain, toks, a, b + 1, after.low, [low], 0)
            if longer == 3 or _WHO_AFTER_A_COMMA.match(plain, after.end):
                return True  # "Susan Hall Wood (resident)"
            if longer and _nameish(after.low) and not is_ordinary(after.low) and not self._place_sign(plain, toks, a, b, low):
                # "Susan Lane Quenby spoke", and not "First Baptist Church Quenby said" or "Benton Lake Elem asked"
                return first.low not in _INSTITUTIONS.get(low, ()) and after.low != "elem"
            if (cue < _CUED or title == "miss") and self._names_a_thing(toks, b, low):
                return False
        if not _is_cap(last.text):
            if cue < _CUED and first.low in _BETTER_KNOWN_AS_PLACES:
                return False
            return spoken and not _is_cap(first.text) and self._spoken_surname(plain, toks, b, low, middle)
        initials = len(first.text) == 2 and first.text.isupper() and "j" in first.low  # "AJ Hall", "TJ Lane"
        if last.text.isupper() != first.text.isupper() and not initials:
            return False  # "ADA Day"
        named_for = bool(middle) and not _MIDDLE_NAMES.issuperset(middle)
        if (
            (named_for and (low in ("day", "law") or title in ("coach", "dr") or (title == "miss" and any(map(is_ordinary, middle)))))
            or (low == "day" and title in COURTESY_TITLES and a > 1 and toks[a - 2].low in _BEFORE_A_DAYS_NAME)
        ):
            # "Recognizing Dr. Susan Quenby Day", "Jenna Quinn Law": named for someone, unless it does what only a person does
            does = _THEN.match(plain, last.end)
            if (cue < _CUED or title in COURTESY_TITLES) and not (does and does.group(1).lower() in _ONLY_A_PERSON):
                return False
        if low in _MIXED_SURNAMES | _SURNAMES_MOSTLY_PLACES and title not in COURTESY_TITLES and (
            first.low not in self.given and first.low not in _NAMES_THAT_ARE_WORDS and is_ordinary(first.low)
        ):
            return False  # "I Am Enough Day"
        sign = self._person_sign(plain, toks, a, b, low, middle, cue)
        if cue < _CUED and any(w in _INSTITUTIONS.get(low, ()) for w in middle):
            return False  # "Pilgrim Baptist Church (next-door neighbor)"
        if sign >= 3:
            return True
        if any(w in _INSTITUTIONS.get(low, ()) for w in (first.low, *middle)):
            return False
        if low in _SURNAMES_MOSTLY_PLACES | _MIXED_SURNAMES and any(is_ordinary(w) and w not in _MIDDLE_NAMES for w in middle):
            return False  # "Grace Community Church", "Austin Municipal Court", "Cleveland Metro Parks"
        if sign == 2:
            return True
        if self._place_sign(plain, toks, a, b, low):
            return False
        known = f"{first.low} {low}" in _PLACES_LIKE_PEOPLE and not middle and not (
            after and _is_cap(after.text) and not is_ordinary(after.low)  # "Charlotte Hall Quenby"
        )
        like_a_place = first.low in _BETTER_KNOWN_AS_PLACES
        if sign and not (known and (like_a_place or first.low in _NAMES_THAT_ARE_WORDS)):
            return True
        named_after = any(w not in self.given for w in middle)
        if toks.school:  # It may be a student, unless it reads as a place's name: "Floyd Lamb Park", "May Day", "Elder Law"
            return not (
                (low in _SURNAMES_MOSTLY_PLACES and named_after) or (low == "day" and known) or first.low in _NO_FIRST_NAME
            )
        if known or low in _SURNAMES_MOSTLY_PLACES:
            return False
        if named_after:
            return low in STOPWORDS  # "Susan Quenby Long", or it would read "Susan Q. Long"; "Lawrence Quenby Hall" stays
        if low in _MIXED_SURNAMES:  # not "Greater Augusta Day" or "Rose Day", and "Demographer Susan Parks"
            alone = self._starts_alone(plain, toks, a) or (
                low != "day" and not last.text.isupper() and toks[a - 1].low not in ("discover", "the") and is_ordinary(toks[a - 1].low)
                and not plain[toks[a - 1].end:first.start].strip()
            )
            return alone and not (
                like_a_place or is_ordinary(first.low) or first.low in _NAMES_THAT_ARE_WORDS - _SURELY_PEOPLE | _MONTHS_THAT_ARE_NAMES
            )
        return surely or not (first.low in _NAMES_THAT_ARE_WORDS or is_ordinary(first.low))

    @staticmethod
    def _an_abbreviation(plain: str, toks: _Toks, k: int) -> bool:
        """Whether token ``k`` only looks like a courtesy title: "a MS Day" for multiple sclerosis, "CDBG-DR Local Street"."""
        title = toks[k]
        return title.text.isupper() and plain[title.end:title.end + 1] != "." and not (
            k + 1 < len(toks) and toks[k + 1].text.isupper()
        )

    @staticmethod
    def _names_a_thing(toks: _Toks, b: int, low: str) -> bool:
        """Whether the word after token ``b`` goes on to name a thing: "Martin Hall Basketball", "Dorothy Day House"."""
        after = toks[b + 1]
        if toks[b].text.isupper() or not is_ordinary(after.low):
            return False
        if after.low in STOPWORDS | ROLE_WORDS | _WHO_THEY_ARE | RESULT_WORDS | _ONLY_A_PERSON | _CARRIES_ON_A_PERSON:
            return False
        if after.low in _THING_WORDS:  # "Susan Hall Variance Request", and "Miss Quenby Court Presentation"
            return low in _SURNAMES_MOSTLY_PLACES
        return not (after.low in _LITTLE_WHAT and low in ("little", "long"))

    @staticmethod
    def _spoken_surname(plain: str, toks: _Toks, b: int, low: str, middle: list[str]) -> bool:
        """The same in lower-case captions, after "my name is" or a title: "mary lane and i live here", and not "susan good
        evening" or "susan way over there"."""
        after = toks[b + 1] if b + 1 < len(toks) and not plain[toks[b].end:toks[b + 1].start].strip() else None
        if after and after.low in _RUNS_ON:
            return False
        if low in _SURNAMES_MOSTLY_PEOPLE and not middle:
            return True
        if low in STOPWORDS:  # "susan ann long and i live here", and not "susan quenby good to be here"
            return _MIDDLE_NAMES.issuperset(middle) and (not after or after.low in ("and", "from", "i", "i'm", "with"))
        return not after or after.low in STOPWORDS | _ONLY_A_PERSON

    def _person_sign(
        self, plain: str, toks: _Toks, a: int, b: int, low: str, middle: list[str], cue: int
    ) -> int:
        """How surely the words around the name from token ``a`` to ``b`` say that it is a person's: 3 when it can be nothing
        else, 2 for a role that a church or a company can have too, 1 for a sign that yields to one of a place, 0 for none."""
        end = toks[b].end
        if cue >= _CUED or _WHO_IN_BRACKETS.match(plain, end):
            return 3
        before = toks[a - 1] if a else None
        gap = plain[before.end:toks[a].start].strip(" *_") if before else "."
        if before and before.low in _WHO_BEFORE:
            if not gap:
                return 3 if before.low in _ONLY_A_PERSON_IS else 2
            # "Applicant: Susan Lane", "The applicant, Susan Lane, asked"
            applies = (before.low in _WHO_APPLIES and (gap != "," or plain[end:end + 1] != ")")) or (
                before.low in _ONLY_A_PERSON_IS and a > 1 and toks[a - 2].low in ("a", "another", "one", "the")
            )
            if applies and (gap == ":" or (gap in (",", "(") and _ENDS_AN_ASIDE.match(plain, end))):
                return 2
        if _WHO_AFTER_A_COMMA.match(plain, end) and not (before and not gap and before.low in _BEFORE_A_PLACES_NAME):
            return 2
        if _JUNIOR.match(plain, end):
            return 2
        like_a_place = low in _SURNAMES_MOSTLY_PLACES and toks[a].low in _BETTER_KNOWN_AS_PLACES
        does = _THEN.match(plain, end)
        if does and does.group(1).lower() in _ONLY_A_PERSON:
            town = low in _ENDS_A_TOWNS_NAME and (like_a_place or toks[a].low in _STARTS_A_TOWNS_NAME)
            return 0 if town else 1
        if like_a_place:
            return 0
        if _WHO_AFTER.match(plain, end):
            return 1
        lead = plain[max(0, toks[a].start - 24):toks[a].start]
        after = toks[b + 1] if b + 1 < len(toks) and not plain[end:toks[b + 1].start].strip() else None
        if _PERSON_BEFORE.search(lead) or (_SAID_BEFORE.search(lead) and not after):
            return 1
        if low in _SURNAMES_MOSTLY_PLACES and (
            # "Calvin B. Taylor Bank": the name is whole before the last word. "2246 Susan J Street"
            (middle and b - a - 1 > len(middle) and len(toks[b - 1].low.rstrip(".")) > 1)
            or (not cue and _HOUSE_NUMBER_BEFORE.search(lead))
        ):
            return 0
        home = _TO_AN_ADDRESS.match(plain, end)
        if home.end() in toks.homes and (low not in _HARDLY_A_SURNAME or re.search(r"[,;:(–—-]|\bof\b", home.group())):
            return 1  # "Susan Lane, 12 Oak Street", and not "Taylor Street at 44 Taylor Street"
        if b - a > 1 and not middle:
            return 1  # "Susan J. Lane"
        if low in _HARDLY_A_SURNAME or (after and after.low not in STOPWORDS):
            return 0 if low in _SURNAMES_MOSTLY_PLACES else min(cue, 1)
        # "This is Susan Lane.", "Susan Ann Lane"
        named = bool(middle) and _MIDDLE_NAMES.issuperset(middle) and not is_ordinary(toks[a].low)
        return 1 if cue or (named and self._starts_alone(plain, toks, a)) else 0

    def _place_sign(self, plain: str, toks: _Toks, a: int, b: int, low: str, *, alone: bool = False) -> bool:
        """Whether the words around the name from token ``a`` to ``b`` say that it is a place's, a day's or a law's: "at Curtis
        Hall", "the Town of Hope Mills", "Lincoln Hall roof", "as India Day". ``alone``: don't look at the places beside it."""
        end = toks[b].end
        after = toks[b + 1] if b + 1 < len(toks) and not plain[end:toks[b + 1].start].strip() else None
        if after and after.low in _AFTER_A_PLACES_NAME or _GOES_ON_AS_A_PLACE.match(plain, end):
            return True
        if low == "day" and (_A_YEAR.match(plain, end) or (after and after.low in _DAYS_AND_MONTHS | {"may"})):
            return True  # "Susan Quenby Day 2026", "Herb Day May 2"
        if not a:
            return False
        if low in _SURNAMES_MOSTLY_PLACES:  # "Residents of King Arthur Park", "on Great Laurel Lane"
            for _ in range(2):
                if a > 1 and _is_cap(toks[a - 1].text) and not self._starts_alone(plain, toks, a):
                    a -= 1
        gap = plain[toks[a - 1].end:toks[a].start].strip()
        before = toks[a - 1].low.rstrip(".")
        if gap in ("", ".") and _is_cap(toks[a - 1].text) and (
            before in _BEFORE_A_PLACE or (len(before) == 1 and before != "i" and low in _SURNAMES_MOSTLY_PLACES)
        ):
            return True  # "St. John Towers", "San Joaquin Rivers", "Hunter B. Anderson Park"
        if not gap:
            if before == "the":
                return not (low in _SURNAMES_MOSTLY_PEOPLE and after and after.low in _A_PERSON_HAS)
            if before in _BEFORE_A_PLACES_NAME:
                return True
            if (low == "day" and before in _BEFORE_A_DAYS_NAME) or (low in ("law", "laws") and before in _BEFORE_A_LAWS_NAME):
                return True
            of_what = toks[a - 2].low if a > 1 else ""
            if (before == "of" and of_what in _HAS_A_PLACES_NAME) or (before == "to" and of_what in _TO_A_PLACE):
                return True
            if low in _SURNAMES_MOSTLY_PLACES and b - a == 1 and before in ("by", "for", "from", "of", "to"):
                if toks.school:  # "an award for Emily Park", and not "a playground for Kennedy Park"
                    return of_what in _AFTER_A_PLACES_NAME
                return not _PERSON_BEFORE.search(plain[max(0, toks[a].start - 24):toks[a].start])
        if alone:
            return False
        # "Perry Hall and Lincoln Hall", "Smith and Jefferson Parks", "Elm, Quenby, and Casey Parks"
        joined = a - 2 if not gap and before in ("and", "or") else a - 1 if gap in ("&", "/") else -1
        if joined < 0 or not _is_cap(toks[joined].text) or plain[toks[joined].end:toks[joined + 1].start].strip(" ,&/"):
            return False
        other = toks[joined]
        if low in _SURNAMES_MOSTLY_PLACES and re.fullmatch(STREET_SUFFIX, other.low) and (
            other.low not in _WORD_SURNAMES or "street" in (low, other.low)
        ):
            return True  # "Mount Ida Road and Marie Street", "Allen Street and Dale Lane", and not "Emily Lane and Susan Church"
        if other.low == low and joined and _is_cap(toks[joined - 1].text):
            return low in _SURNAMES_MOSTLY_PLACES or self._place_sign(plain, toks, joined - 1, joined, low, alone=True)
        if low != "parks" and not (low in _SEVERAL_PLACES and toks[a].low in _BETTER_KNOWN_AS_PLACES):
            return False
        if other.low in self.given and other.low not in _BETTER_KNOWN_AS_PLACES:
            return False  # "Ann and Susan Parks"
        return not joined or not _is_cap(toks[joined - 1].text) or bool(plain[toks[joined - 1].end:other.start].strip())

    @staticmethod
    def _starts_alone(plain: str, toks: list[_Tok], i: int) -> bool:
        """Whether a name could start at token ``i`` of a headline: nothing capitalised runs into it ("Flood Camera Policy")
        and no "the" introduces it ("the Sandy Creek Park"), as they do an entity's name (#5548)."""
        gap = plain[toks[i - 1].end:toks[i].start] if i else plain[:toks[i].start]
        if gap.strip():
            return gap.strip()[-1] in ",;:.(–—\"“‘'*•#>[-"
        if not i:
            return True
        before = toks[i - 1]
        if before.low == "the":
            return False
        return not _is_cap(before.text) or before.low in STOPWORDS | RESULT_WORDS | _BEFORE_A_NAME | _WHO_THEY_ARE

    @staticmethod
    def _result_at(plain: str, toks: list[_Tok], k: int) -> bool:
        """Whether token ``k`` of a headline says what happened ("Settlement Authorized"), and doesn't start or end the name
        of a thing ("Settlement House") (#5548)."""
        if toks[k].low not in RESULT_WORDS or not _is_cap(toks[k].text):
            return False
        if k + 1 >= len(toks) or plain[toks[k].end:toks[k + 1].start].strip():
            return True
        after = toks[k + 1]
        return not (_is_cap(after.text) and (_is_entity(after.low) or after.low == "house"))

    @classmethod
    def _matter_at(cls, plain: str, toks: list[_Tok], k: int, *, words: int) -> bool:
        """Whether what is said from token ``k`` is a matter about the person named before it, in ``words`` words:
        "Settlement Authorized", "Operator License Granted", "Contract Approved" (#5548)."""
        n = k
        while n < len(toks) and n - k < 3 and (n == k or not plain[toks[n - 1].end:toks[n].start].strip()):
            if cls._result_at(plain, toks, n):
                return True
            if toks[n].low not in _MATTER_WORDS or not _is_cap(toks[n].text):
                break
            n += 1
        # After three words, "JC IDA Intergovernmental Agreement" looks the same as a person's.
        if words > 2 or toks[k].low not in _THING_WORDS or not _is_cap(toks[k].text):
            return False
        # A longer run of capitals ("Sandy Springs Zoning Ordinance") is a title, not a person's matter.
        if k + 1 >= len(toks) or plain[toks[k].end:toks[k + 1].start].strip():
            return True
        return not _is_cap(toks[k + 1].text) or toks[k + 1].low in STOPWORDS

    def _fourth_name(
        self, plain: str, toks: _Toks, i: int, j: int, officials: frozenset[str], cue: int = 0
    ) -> bool:
        """Whether the word after a three-word name is its surname: "Maria Elena Rosa Delgado" (#5548).

        Only when the words before it are given names too, and it ends the run of capitals. A longer run is a title or an
        entity's name. An official's three words are the whole name.
        """
        after_a_number = i and plain[toks[i - 1].end:toks[i].start].rstrip()[-1:].isdigit()  # "ZBA 12-26 Maria Elena ..."
        if j + 1 >= len(toks) or not (after_a_number or self._starts_alone(plain, toks, i)):
            return False
        if toks[i].low not in self.given or not any(toks[k].low in self.given for k in (i + 1, j)):
            return False
        if f"{toks[i].low} {toks[j].low}" in officials | self.public_figures:
            return False
        if any(toks[k].low in _THING_WORDS for k in (i + 1, j, j + 1)):
            return False
        # "Jane Mary Doe PLLC" is a firm.
        if toks[j + 1].text.isupper() and not toks[i].text.isupper():
            return False
        last = toks[j + 1]
        low = last.low.rstrip(".")
        if plain[toks[j].end:last.start].strip() or not _is_cap(last.text) or not _nameish(last.low) or len(low) < 2:
            return False
        if self._word_surname(plain, toks, i, j + 1, cue):
            return True  # "My name is Susan Ann Quenby Hall" (#5574)
        if _is_entity(low) or low in STOPWORDS or low in RESULT_WORDS or low in _SUFFIXES:
            return False
        k = j + 2
        while k < len(toks) and toks[k].low in _SUFFIXES and not plain[toks[k - 1].end:toks[k].start].strip(" ,"):
            k += 1
        if k >= len(toks) or plain[toks[k - 1].end:toks[k].start].strip():
            return True
        after = toks[k]
        return not _is_cap(after.text) or after.low in STOPWORDS | RESULT_WORDS | _THING_WORDS

    def _public_person(
        self, plain: str, toks: list[_Tok], a: int, b: int, officials: frozenset[str], *, courtesy: bool = False,
        person: bool = False,
    ) -> bool:
        """Whether the name from token ``a`` to ``b`` is an official's or a widely known public figure's."""
        words = [toks[k].low for k in range(a, b + 1) if toks[k].low.rstrip(".") not in _SUFFIXES]
        if not words:
            return True  # "Dr. Sr": a title and a suffix, no name.
        words[-1] = _possessive(words[-1])[0]  # an official's motion is still the official's
        if courtesy and not person and words == ["king"] and toks[a - 1].low in ("dr", "doctor"):
            return True  # Martin Luther King, as a proclamation says it.
        full = " ".join(words)
        key = f"{words[0]} {words[-1]}" if len(words) >= 2 else None
        # Public figures on the reviewed allow-list.
        if full in self.public_figures or (key and key in self.public_figures):
            return True
        if words[-1] in self.public_figures and (len(words) == 1 or key in self.public_figures or courtesy):
            return True
        # Roster officials of this government.
        if key and (key in officials or any(f"{first} {words[-1]}" in officials for first in _SHORT_FOR.get(words[0], ()))):
            return True
        if courtesy and len(words) == 1 and any(o.split(" ")[-1] == words[0] for o in officials):
            return True
        # An office title right before the name: a public role.
        if a >= 1 and (self._title_at(plain, toks, a - 1) or (a >= 2 and _two_word_office(toks, a - 2))):
            gap = plain[toks[a - 1].end:toks[a].start]
            if gap.strip() in ("", "."):
                return True
        return False

    def _keep(
        self, plain: str, toks: list[_Tok], a: int, b: int, officials: frozenset[str], *, courtesy: bool = False,
        person: bool = False,
    ) -> bool:
        """Whether the name from token ``a`` to ``b`` is served as said. ``person``: it can only be a person's (after "my name
        is", a title or a case number, or in a school board's text), so it is never read as a town's name."""
        if self._public_person(plain, toks, a, b, officials, courtesy=courtesy, person=person):
            return True
        words = [toks[k].low for k in range(a, b + 1) if toks[k].low.rstrip(".") not in _SUFFIXES]
        words[-1] = _possessive(words[-1])[0]
        person = person or courtesy or bool(
            _SAID_TO_BE_A_PERSON.match(plain, toks[b].end)
            or (a and toks[a - 1].low in _WHO_THEY_ARE and not _SENTENCE_END.search(plain[toks[a - 1].end:toks[a].start + 1]))
        )
        # An entity's name ("John Smith Park", "Cheyenne Senior Center"), or a Title Case phrase that carries on past
        # the name ("Crawford Prevention Programs"): the next word is capitalised too.
        if b > a and _FIRM_AFTER.match(plain, toks[b].end):
            return True
        if b > a and toks[a + 1].low in _THING_WORDS and _is_cap(toks[a + 1].text):
            return True  # "Austin Lease Agreement Approved" names no one.
        # "Holly Springs", "Beverly Hills", "Holly Hill Mall"
        if not person and " ".join(words[:2]) in _NOT_A_PERSON and all(is_ordinary(w) for w in words[2:]):
            return True
        if not person and len(words) == 2 and words[-1] in _STREET_SHORT:
            return True  # "James St. paving"
        nb = b + 1
        while nb < len(toks) and toks[nb].low.rstrip(".") in _SUFFIXES:
            nb += 1
        if nb > b + 1 and nb < len(toks) and _is_cap(toks[nb].text) and _is_entity(toks[nb].low):
            if plain[toks[nb - 1].end:toks[nb].start].strip() in ("", "."):
                return True  # "James Doe Jr. Parkway"
        goes_on = nb < len(toks) and nb == b + 1 and _is_cap(toks[nb].text) and toks[nb].low not in STOPWORDS
        # "Mr. Hall Next speaker", "Next is Mr. Hall Ms. Doe is after"
        if goes_on and toks[nb].low in (_NEXT_PERSON if courtesy else ("next",)):
            goes_on = False
        if goes_on:
            gap = plain[toks[b].end:toks[nb].start]
            # "Del Valle Drive-Thru Appeal": what comes before the result is a thing, so the name isn't a person's.
            matter = words[-1] not in _THING_WORDS and self._matter_at(plain, toks, nb, words=len(words))
            if gap.strip() == "" and not (matter and self._starts_alone(plain, toks, a)):
                return b == a or not self._another_person(plain, toks, nb)
        return False

    def _shorten(
        self,
        plain: str,
        toks: list[_Tok],
        span: tuple[int, int],
        officials: frozenset[str],
        edits: list[tuple[int, int, str]],
        taken: set[int],
        *,
        school: bool = False,
        cued: bool = False,
        person: bool = False,
    ) -> bool:
        """Shorten the name in ``span``. False when it is served as said."""
        a, b = span
        taken.update(range(a, b + 1))
        if b == a:
            # A first name alone is already "First", except where it may be a student's.
            if school and cued and not self._keep(plain, toks, a, b, officials):
                edits.append((toks[a].start, toks[a].end, NAME_MASK))
                return True
            return False
        if self._keep(plain, toks, a, b, officials, person=cued or school or person):
            return False
        # The last real word (generational suffixes trimmed by _span) is the surname.
        new = NAME_MASK if school else _first_l(toks[a].text, toks[b].text)
        edits.append((toks[a].start, toks[b].end, new))
        return True


def _is_entity(low: str) -> bool:
    w = re.sub(r"'s$", "", low.rstrip("."))
    return w in ENTITY_WORDS or (w.endswith("s") and w[:-1] in ENTITY_WORDS)


def _is_cased(plain: str, toks: list[_Tok]) -> bool:
    """Whether the text uses capitals (edited captions, documents) rather than all lower-case auto captions: at least
    two capitalised words that don't start a sentence and aren't "I"."""
    n = 0
    for t in toks:
        if not _is_cap(t.text) or t.low in ("i", "i'm", "i've", "i'll", "i'd"):
            continue
        k = t.start - 1
        while k >= 0 and plain[k] in " \t":
            k -= 1
        if k >= 0 and plain[k] not in ".!?>:\"\n\r":
            n += 1
            if n >= 2:
                return True
    return False


def _nameish(low: str) -> bool:
    w = low.rstrip(".")
    return (
        bool(re.fullmatch(r"[a-z][a-z'\-]*", w))
        and w not in STOPWORDS
        and w not in ROLE_WORDS
        and w not in OFFICE_TITLES - _TITLES_THAT_ARE_SURNAMES
        and w not in COURTESY_TITLES
        and (w in _NAMES_WITH_THAT_ENDING or not (_WORD_ENDING.search(w) and is_ordinary(w)))
    )


def _two_word_office(toks: list[_Tok], i: int) -> bool:
    if i + 1 >= len(toks):
        return False
    return f"{toks[i].low} {toks[i + 1].low}" in _TWO_WORD_OFFICES


def _possessive(word: str) -> tuple[str, str]:
    m = re.match(r"^(.*?)(['’]s)$", word)
    return (m.group(1), m.group(2)) if m and len(m.group(1)) >= 2 else (word, "")


def _initial(word: str) -> str:
    base, poss = _possessive(word)
    if re.search(r"s['’]$", word):
        poss = "'s"  # "Susan Waters' office" (#5574)
    return base[:1].upper() + "." + poss


def _first_l(first: str, last: str) -> str:
    f = first if _is_cap(first) else first[:1].upper() + first[1:]
    return f"{f} {_initial(last)}"


def _overlaps(edits: list[tuple[int, int, str]], a: int, b: int) -> bool:
    return any(a < e and s < b for s, e, _ in edits)


def _lift_marks(text: str) -> tuple[str, list[bool]]:
    """The text without <mark> tags, and for each remaining character whether it was inside a mark."""
    plain: list[str] = []
    marked: list[bool] = []
    inside = False
    pos = 0
    for m in _MARK_RE.finditer(text):
        seg = text[pos:m.start()]
        plain.append(seg)
        marked.extend([inside] * len(seg))
        inside = not m.group(0).startswith("</")
        pos = m.end()
    seg = text[pos:]
    plain.append(seg)
    marked.extend([inside] * len(seg))
    return "".join(plain), marked


def _rebuild(plain: str, marked: list[bool], edits: list[tuple[int, int, str]]) -> str:
    """Apply the edits and put the marks back: a replacement is marked when any character it replaced was."""
    pieces: list[tuple[str, bool]] = []
    pos = 0
    for s, e, new in edits:
        pieces.extend((plain[k], marked[k]) for k in range(pos, s))
        hl = any(marked[s:e])
        pieces.extend((ch, hl) for ch in new)
        pos = e
    pieces.extend((plain[k], marked[k]) for k in range(pos, len(plain)))
    out: list[str] = []
    state = False
    for ch, hl in pieces:
        if hl != state:
            out.append("<mark>" if hl else "</mark>")
            state = hl
        out.append(ch)
    if state:
        out.append("</mark>")
    return "".join(out)


def shorten_full_name(name: Optional[str], *, official_names: Iterable[str] = ()) -> Optional[str]:
    """A name field (not running text) in the served form: an official's name as is, anyone else "First L."
    ("Jane Q. Doe" -> "Jane D.", "Bob E." and "Audrey" unchanged). Honorifics and suffixes are dropped first."""
    if not name or not isinstance(name, str):
        return name
    words = [w for w in name.strip().split() if w]
    while words and _norm(words[0]).rstrip(".") in COURTESY_TITLES:
        words.pop(0)
    while len(words) > 1 and _norm(words[-1]).rstrip(".,") in _SUFFIXES:
        words.pop()
    if len(words) < 2:
        return name
    key = official_name_key(" ".join(words))
    if key and key in frozenset(official_names):
        return name
    last = words[-1].rstrip(",")
    if len(last.rstrip(".")) <= 1:
        return name  # already "First L."
    return _first_l(words[0], last)


@lru_cache(maxsize=1)
def default_redactor() -> NameRedactor:
    return NameRedactor()


def redact_person_names(
    text: Optional[str], *, official_names: Iterable[str] = (), school: bool = False
) -> Optional[str]:
    """``default_redactor().redact``: shorten private names to "First L." and mask home addresses in served text."""
    return default_redactor().redact(text, official_names=official_names, school=school)


def mask_addresses(text: Optional[str], addresses: Iterable[str]) -> Optional[str]:
    """``text`` without ``addresses`` (from ``removed_addresses`` of the same record's other text), also when it says them
    shorter ("2401 Example" for "2401 Example Road"). A business's or public place's address stays (#4420)."""
    if not text:
        return text
    plain, marked = _lift_marks(text)
    edits: list[tuple[int, int, str]] = []
    for address in sorted(set(addresses), key=len, reverse=True):
        words = [re.escape(w.rstrip(".,")) for w in address.split()]
        if len(words) < 2 or not words[0][:1].isdigit():
            continue
        rest = ""
        for w in reversed(words[2:]):
            rest = rf"(?:[.,]?\s+{w}\b{rest})?"
        for m in re.finditer(rf"(?<![\w$.\-]){words[0]}\s+{words[1]}\b{rest}", plain, re.IGNORECASE):
            if not _overlaps(edits, m.start(), m.end()) and not _business_address(plain, m.start(), m.end()):
                edits.append((m.start(), m.end(), ADDRESS_MASK))
    return _rebuild(plain, marked, sorted(edits)) if edits else text


def is_school_board(*labels: Optional[str]) -> bool:
    """Whether a jurisdiction name, type or meeting title names a school board ("Tuscaloosa City Schools",
    "school_district", "Board of Education regular meeting")."""
    return any(bool(x) and bool(SCHOOL_RE.search(str(x))) for x in labels)


def official_keys(full_names: Iterable[str]) -> frozenset[str]:
    """``official_name_key`` for each name, dropping the ones that aren't first + last."""
    return frozenset(k for k in (official_name_key(n) for n in full_names) if k)


def officials_by_place(rows: Iterable[Mapping[str, object]]) -> dict[str, frozenset[str]]:
    """{"<state_code>|<jurisdiction key>": name keys} from rows with state_code, jurisdiction and full_name."""
    acc: dict[str, set[str]] = {}
    for r in rows:
        key = official_name_key(str(r.get("full_name") or ""))
        if not key:
            continue
        place = place_key(r.get("state_code"), r.get("jurisdiction"))
        if place:
            acc.setdefault(place, set()).add(key)
    return {k: frozenset(v) for k, v in acc.items()}


_GOVERNMENT_END = re.compile(r"\s+government$")
_KIND_OF = re.compile(r"^(?:city|town|village|county|borough|township)\s+of\s+")
_KIND_END = re.compile(r"\s+(?:city|town|village|county|borough|township|parish)$")
_NOT_IN_PLACE = re.compile(r"[^a-z0-9 ]")


def place_key(state_code: object, jurisdiction: object) -> Optional[str]:
    """ "AL|tuscaloosa" from ("AL", "Tuscaloosa Government") or ("AL", "City of Tuscaloosa")."""
    if not state_code or not jurisdiction:
        return None
    j = str(jurisdiction).lower().strip()
    j = _KIND_END.sub("", _KIND_OF.sub("", _GOVERNMENT_END.sub("", j)))
    j = _NOT_IN_PLACE.sub("", j).strip()
    return f"{str(state_code).upper()}|{j}" if j else None
