"""Stage 1: every naming clue in a meeting, for each speaker number."""

import re

_UP, _LOW = "A-ZÀ-ÖØ-Þ", "a-zß-öø-ÿĀ-ſ"  # names keep their accents: Ranström, Muñoz, Đỗ
_B = f"(?<![{_UP}{_LOW}])"
W = (
    f"(?:{_B}[{_UP}Đ][{_LOW}]+(?:['’\\-][{_UP}]?[{_LOW}]+)*|Mc[A-Z][{_LOW}]+|Mac[A-Z][{_LOW}]+|O['’][A-Z][{_LOW}]+|"
    f"De[A-Z][{_LOW}]+|La[A-Z][{_LOW}]+|D['’][A-Z][{_LOW}]+)"
)
RANKS = frozenset(("Major", "General", "Colonel", "Brigadier", "Corporal", "Admiral", "Commander", "Sergeant", "Lieutenant", "Captain"))
_RK = "(?:(?:" + "|".join(sorted(RANKS)) + ")\\s+){0,2}"
FULL = f"{W}(?:\\s+[A-Z]\\.?)?(?:\\s+(?:van|von|de|del|la|der|den|st\\.|St\\.))*(?:\\s+{W}){{1,2}}"
MEM = "(?:vice[\\s-]+mayor|mayor\\s+pro[\\s-]+t[ei]m(?:ple)?|deputy\\s+mayor|mayor|vice[\\s-]+chair(?:man|woman|person)?|chair(?:man|woman|person)?|council\\s?(?:member|man|woman|person|or|lor)|councill?or|counsell?or|alder(?:man|woman|person|member)?|commissioner|supervisor|trustee|select(?:man|woman|person)|board\\s?member|legislator|freeholder|council\\s+president|president|member)"
STF = "(?:city\\s+attorney|county\\s+attorney|town\\s+attorney|attorney|city\\s+manager|county\\s+manager|town\\s+manager|town\\s+administrator|city\\s+administrator|administrator|manager|clerk|director|chief|sheriff|superintendent|engineer|planner|treasurer|judge|captain|lieutenant|sergeant|officer)"
HON = "(?:mr|mrs|ms|miss|mister|dr|doctor|reverend|pastor)"
TT = f"(?P<t>(?i:{MEM}|{STF}|{HON}))"
BAD = {
    "Wait",
    "Some",
    "Something",
    "Every",
    "Each",
    "Both",
    "Another",
    "More",
    "Other",
    "Those",
    "These",
    "Counselor",
    "Councilor",
    "Councilors",
    "Commissioners",
    "Pros",
    "Administrative",
    "User",
    "Metro",
    "Honor",
    "Dad",
    "Mom",
    "Absolutely",
    "Gracias",
    "Correct",
    "Exactly",
    "Awesome",
    "Wonderful",
    "Discharge",
    "City",
    "County",
    "Town",
    "Village",
    "Township",
    "Council",
    "President",
    "Pro",
    "Tem",
    "Chair",
    "Vice",
    "Madam",
    "Mayor",
    "The",
    "And",
    "Board",
    "Planning",
    "Public",
    "Item",
    "Commissioner",
    "Commission",
    "Manager",
    "Attorney",
    "Clerk",
    "Please",
    "Second",
    "Thank",
    "Thanks",
    "Yes",
    "No",
    "Nay",
    "Aye",
    "Here",
    "Present",
    "Motion",
    "Street",
    "Road",
    "Avenue",
    "Okay",
    "For",
    "Number",
    "School",
    "New",
    "North",
    "South",
    "West",
    "East",
    "Good",
    "Morning",
    "Evening",
    "Afternoon",
    "Night",
    "Director",
    "Chief",
    "Sheriff",
    "Member",
    "Members",
    "Councilman",
    "Councilwoman",
    "Councilmember",
    "Alderman",
    "Supervisor",
    "Trustee",
    "Next",
    "Any",
    "So",
    "But",
    "Well",
    "It",
    "I'm",
    "Is",
    "Are",
    "Do",
    "You",
    "We",
    "He",
    "She",
    "They",
    "This",
    "That",
    "There",
    "What",
    "When",
    "Who",
    "How",
    "Anyone",
    "Anybody",
    "All",
    "Right",
    "Let",
    "Department",
    "Office",
    "District",
    "Ward",
    "State",
    "Vote",
    "Roll",
    "Call",
    "Absent",
    "Excused",
    "Mr",
    "Mrs",
    "Ms",
    "Dr",
    "Miss",
    "On",
    "In",
    "At",
    "Of",
    "To",
    "From",
    "With",
    "By",
    "As",
    "If",
    "Or",
    "My",
    "Our",
    "Your",
    "His",
    "Her",
    "Their",
    "Not",
    "Now",
    "Just",
    "Also",
    "Again",
    "Sir",
    "Ma'am",
    "Resolution",
    "Ordinance",
    "Amen",
    "God",
    "Lord",
    "Jesus",
    "Christmas",
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
    "English",
    "Spanish",
    "American",
    "Republican",
    "Democrat",
    "Zoom",
    "Teams",
    "YouTube",
    "Google",
    "Page",
    "Exhibit",
    "Section",
    "Article",
    "Chapter",
    "Phase",
    "Park",
    "Center",
    "Church",
    "University",
    "College",
    "High",
    "Elementary",
    "Middle",
    "Hall",
    "Building",
    "Fire",
    "Police",
    "Water",
    "Sewer",
    "Works",
    "Finance",
    "Budget",
    "Community",
    "Development",
    "Economic",
    "Committee",
    "Authority",
    "Agency",
    "Association",
    "Company",
    "Inc",
    "Corporation",
    "LLC",
    "Lane",
    "Drive",
    "Court",
    "Boulevard",
    "Highway",
    "Route",
    "Circle",
    "Place",
    "Hey",
    "Hi",
    "Hello",
    "Oh",
    "Uh",
    "Um",
    "Yeah",
    "Yep",
    "Sure",
    "Great",
    "Perfect",
    "Excellent",
    "Sorry",
    "Can",
    "Could",
    "Would",
    "Will",
    "Shall",
    "Should",
    "Have",
    "Has",
    "Had",
    "Did",
    "Does",
    "Be",
    "Been",
    "Was",
    "Were",
    "Go",
    "Going",
    "Come",
    "Coming",
    "Welcome",
    "Everybody",
    "Everyone",
    "Folks",
    "Excuse",
    "Pledge",
    "Allegiance",
    "United",
    "States",
    "America",
    "Happy",
    "Merry",
    "Proud",
    "Born",
    "Glad",
    "Chairman",
    "Chairwoman",
    "Chairperson",
    "Moved",
    "Seconded",
    "Move",
    "Like",
    "Want",
    "Need",
    "Speaking",
    "Staff",
    "Applicant",
    "Resident",
    "Yay",
    "Yea",
    "Abstain",
    "Pass",
    "Passes",
    "Carries",
    "Approved",
    "Favor",
    "Opposed",
    "Very",
    "Much",
    "Really",
    "Then",
    "First",
    "Last",
    "Third",
    "Fourth",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
}


def names(s):
    p = [x for x in re.split("\\s+", s.replace("’", "'").strip()) if x]
    p = [re.sub("'s$", "", x.strip(".,?!")) for x in p]
    while p and p[0] in RANKS:  # "Major General" is a rank, not a name
        p.pop(0)
    return p


def ok(p):
    return bool(p) and (not any(x in BAD for x in p)) and all(len(x) > 1 or x.isupper() for x in p) and (len(p[-1]) > 2)


I_NAME = re.compile(
    f"\\b(?i:my name is|my name's|(?<!her )(?<!his )(?<!their )(?<!whose )(?<!your )(?<!company )(?<!street )name is|my name,)\\s+(?:uh,?\\s+|um,?\\s+)?(?:(?i:{HON}|{MEM}|{STF})\\.?\\s+)?{_RK}(?P<n>{FULL}|{W})(?P<r>[^.?!]{{0,110}})"
)
I_AM = re.compile(
    f"\\b(?i:i'm|i am|this is|it's)\\s+(?:uh,?\\s+|um,?\\s+)?(?:(?P<t>(?i:{HON}|{MEM}|{STF}))\\.?\\s+)?{_RK}(?P<n>{FULL}|{W})(?P<r>[^.?!]{{0,110}})"
)
I_GREET = re.compile(
    f"^\\W*(?:(?i:hi|hello|good (?:morning|evening|afternoon)|thank you|yes|yeah|okay|sure)[^.?!]{{0,40}}[.,!]\\s*)?(?P<n>{FULL}),?\\s+(?P<r>(?i:here|with|from|representing|for the record|on behalf|city|county|town|director|chief|attorney|planning|public works|\\d{{2,5}})\\b[^.?!]{{0,90}})"
)
CALL = re.compile(f"\\b{TT}\\.?\\s+(?P<n>{W}(?:\\s+{W})?)[\\s,.?!]*$")
CALLF = re.compile(
    f"\\b(?i:next (?:speaker |up |one |person )?(?:is|we have|will be)|we have|followed by|first (?:speaker |up )?(?:is|we have)|call (?:on|up)|recognize|turn it over to|hand it (?:over )?to|go ahead|i have)[\\s,]+(?:{TT}\\.?\\s+)?(?P<n>{FULL})[\\s,.?!]*$"
)
BARE = re.compile(f"^\\W*(?:{TT}\\.?\\s+)?(?P<n>{W}(?:\\s+{W})?)\\W*$")
FOLLOW = re.compile(
    f"(?P<n>{FULL})[\\s,.]*(?i:(?:and )?(?:uh |um )?(?:to be |will be |and then )?followed by|(?:and )?then (?:next )?(?:up )?(?:is|we have)|after that)\\b[^.?!]{{0,60}}[\\s,.?!]*$"
)
THANK = re.compile(
    f"^\\W*(?i:(?:all right|okay|great|alright|yes|yeah)[,.]?\\s+)?(?i:thank you|thanks|appreciate it)(?i:,? (?:very much|so much|again))?[,\\s]+(?:{TT}\\.?\\s+)(?P<n>{W}(?:\\s+{W})?)"
)
THANKF = re.compile(
    f"^\\W*(?i:(?:all right|okay|great|alright)[,.]?\\s+)?(?i:thank you|thanks)(?i:,? (?:very much|so much))?[,\\s]+(?P<n>{W}(?:\\s+{W})?)\\s*[.,!]"
)
TITLED = re.compile(f"\\b{TT}\\.?\\s+(?P<n>{W}(?:\\s+{W})?)")
ROLE = re.compile(
    "(?i)\\b((?:(?:assistant|deputy|interim|senior|associate|chief|executive|city|county|town|village|district|planning|public works|finance|police|fire|parks|human resources|community development|economic development|utilities?|building|zoning|project|operations|program|general|communications|it|library|health|water|engineering|transportation)\\s+){0,4}(?:director|manager|attorney|clerk|engineer|planner|administrator|chief|superintendent|treasurer|sheriff|captain|lieutenant|coordinator|officer|inspector|controller|comptroller|counsel|principal|architect|consultant|president|pastor|owner))\\b(?:\\s+(?:of|for)\\s+((?:the\\s+)?[A-Za-z&' ]{3,40}))?"
)
RES = re.compile(
    "(?i)\\b(i live|i reside|resident|live (?:at|on|in)|my address|address is|\\d{1,5} [a-z]+(?: [a-z]+)? (?:street|st|road|rd|avenue|ave|drive|dr|lane|ln|court|ct|boulevard|way|place|circle|trail|parkway)\\b)"
)
_SCHOOL = "(?:high|middle|elementary|junior high|primary|charter|prep(?:aratory)?)"
KID = re.compile(
    "(?i)\\b(?:i am|i'm) (?:uh |um )?(?:a )?(?:\\d|1\\d|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen)(?: years? old)?\\b(?! (?:year|month)s? (?:resident|member|veteran))|"
    "\\b(?:\\w+[- ])?grader\\b|\\b(?:(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth)|\\d{1,2}th) grade\\b(?! teach)|"
    "\\b(?:i am|i'm|as|currently|is) (?:also )?(?:uh |um )?(?:currently )?(?:a |an )?(?:uh |um )?(?:\\w+[- ]){0,2}(?:student|junior|sophomore|freshman)\\b(?! (?:support|services|affairs|housing|loan|success|teach|advis|coordinat|liaison|at law|engineer|planner|analyst|partner|associate|varsity))|"
    "\\bsenior (?:at|in|from) (?!living|center|citizen)|\\bstudent (?:at|from|council|body|government|representative|trustee|board member|commissioner)\\b|"
    f"\\b(?:i (?:attend|go to)|attending|class of|graduat\\w+ from) (?:\\w+ ){{0,4}}{_SCHOOL} school\\b(?! (?:in|back in) (?:19|20))"
)
_YOUTH = "(?:youth|teen|student|junior|young (?:people|adult)s?)"
_PANEL = "(?:council|commission|commissioner|advisory|board|cabinet|congress|court|leadership|leaders?|ambassadors?|corps|government|parliament|trustee|rep(?:resentative)?|liaison|member|delegate|delegation)"
YOUNG = re.compile(  # on a youth commission, a senior this year, working on a Scout award: said about oneself
    "(?i)\\b(?:i am|i'm|i serve|i've (?:been|served)|have been|serving|i joined|since i(?:'ve)? joined|part of|member of|members? on|president of|"
    "chair(?:person)? of|commissioner (?:on|for)|here with|representing|interested in being|on behalf of|experience (?:for|with)) "
    f"(?:\\S+ ){{0,7}}{_YOUTH} (?:\\w+ )?{_PANEL}\\b|"
    f"\\b(?:the|our|your|mayor's|governor's|{_YOUTH}) {_YOUTH} {_PANEL}(?: experience)?,? (?:for me|and (?:i|my fellow))\\b|\\byouth commissioner\\b|"
    "\\b(?:i am|i'm) (?:also )?(?:uh |um )?(?:currently )?(?:a|one of the) senior(?: captains?)?(?= this year|[.,]? and i joined| in (?:high )?school)|"
    "\\b(?:college|university|graduate|high school|middle school) student\\b(?<!for )|\\b(?:resident|citizen) and (?:a )?student\\b|\\bmajoring in\\b|"
    "\\b(?:my|our) (?:girl scout|eagle scout|gold award|silver award|bronze award|classmates)\\b|"
    "\\b(?:i'm|i am) (?:\\w+ ){0,3}(?:eagle scout candidate|(?:boy|girl|cub) scout)\\b"
)
YOUTH_MEETING = re.compile(
    f"(?i)\\b{_YOUTH}(?:'?s)? (?:\\w+ )?(?:council|commission|advisory|board|cabinet|congress|court|leadership|government|summit|forum|committee)\\b"
)
_STUDENT_NEXT = re.compile(f"(?i)\\b{_YOUTH} (?:board )?(?:member|trustee|rep(?:resentative)?|commissioner|liaison|delegate|ambassador)\\b[^?]{{0,60}}$")


MAYBE_YOUNG = re.compile(  # wider than KID on purpose: a parent or teacher left unnamed costs little, a named child costs a lot
    "(?i)\\bstudents?\\b|\\b(?:high|middle|elementary|junior high|grade) school|\\b(?:my|our) (?:school|teacher|class|classmates|campus|troop|team|coach|mom|dad|mother|father|parents)\\b|"
    f"\\b{_YOUTH}s? (?:\\w+ )?(?:{_PANEL}|group|program|club)\\b|\\b(?:junior|senior|sophomore|freshman|first|second|third|final) year\\b|"
    "\\b(?:sophomore|freshman|homework|scouts?|key club|grader|\\d{1,2}th grade|when i grow up|when i'm older|asb|fbla|deca|rotc|4-?h)\\b|"
    "\\b(?:[5-9]|1[0-7]|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen)[- ]years?[- ]old\\b|"
    "\\bsenior (?:this|last|next|here at) |\\b(?:state|university|college|uc \\w+) senior\\b(?! (?:center|living|planner))|\\b(?:\\w+ )?major(?: at|ing)\\b|"
    "\\b(?:history|biology|english|business|psychology|engineering|political science|\\w+ studies|philosophy|economics) major\\b"
)


def maybe_young(turns, speaker):
    """Does this voice introduce itself in the same breath as school, scouts or a youth group?"""
    for t in turns:
        if t[1] == speaker:
            x = " ".join(t[3:])[:600]
            if re.search(r"(?i)\b(?:my name|name is|name's|i'm|i am)\b", x) and MAYBE_YOUNG.search(x):
                return True
    return False


def youth_meeting(title, body=""):
    """A youth commission or student council: most voices are minors, so nobody in it is named."""
    return bool(YOUTH_MEETING.search(f"{title or ''} {body or ''}"))

CHILD = re.compile(  # "this is my daughter Sarah", then a new voice: a child, so never named
    "(?i)\\b(?:my|our|her|his|their) (?:\\w+ ){0,2}(?:son|daughter|child|children|kids?|grandson|granddaughter|grandchild|niece|nephew)\\b"
)
ANS = re.compile("^\\W*(?i:here|present|aye|yes|yea|yay|no|nay|i vote (?:yes|no)|abstain)\\b")


def tk(m):
    t = m.groupdict().get("t")
    return re.sub("\\s+", " ", t.lower()) if t else None


def clues(tr):
    """tr: [[start, spk, nwords, head, (tail)]] -> [(spk, name tokens, title, kind, weight, start, snippet, role text)]"""
    out = []
    n = len(tr)
    seen_first = set()
    for i, t in enumerate(tr):
        st, sp, nw, head, tail = (t[0], t[1], t[2], t[3], t[-1])
        early = sp not in seen_first
        seen_first.add(sp)
        got = False
        for m in I_NAME.finditer(head):
            p = names(m["n"])
            while p and p[-1] in BAD:
                p.pop()
            if ok(p):
                out.append(
                    (
                        sp,
                        p,
                        None,
                        "my_name",
                        3.0 if m.start() < 250 else 1.5,
                        st,
                        m.group(0)[:120],
                        m["r"],
                    )
                )
                got = True
                break
        if not got:
            for m in I_AM.finditer(head[:300]):
                p = names(m["n"])
                while p and p[-1] in BAD:
                    p.pop()
                if not ok(p):
                    continue
                this = m.group(0).lower().startswith(("this is", "it's"))
                if len(p) < 2 and (not tk(m)):
                    continue
                out.append(
                    (
                        sp,
                        p,
                        tk(m),
                        "i_am" if not this else "this_is",
                        (2.0 if not this else 1.2) if m.start() < 120 else 0.7,
                        st,
                        m.group(0)[:120],
                        m["r"],
                    )
                )
                got = True
                break
        if not got and (early or nw > 25):
            m = I_GREET.search(head[:200])
            if m:
                p = names(m["n"])
                if ok(p):
                    out.append((sp, p, None, "greet", 1.8, st, m.group(0)[:120], m["r"]))
        if i + 1 < n:
            b = tr[i + 1]
            if b[1] != sp:
                m = (
                    FOLLOW.search(tail[-130:])
                    or CALL.search(tail[-90:])
                    or (None if "followed by" in tail[-70:] else CALLF.search(tail[-110:]))
                    or (BARE.search(tail) if nw <= 4 else None)
                )
                if m:
                    p = names(m["n"])
                    p = [x for x in p if x not in BAD]
                    if ok(p):
                        a = bool(ANS.match(b[3])) and b[2] <= 8
                        short = b[2] < 8
                        kind = "roll" if a else "called"
                        ty = bool(
                            re.search(
                                "(?i)\\b(?:thank you|thanks)(?:,? (?:very much|so much))?[,\\s]+[^,.?!]{0,40}[\\s,.?!]*$",
                                tail[-90:],
                            )
                        )
                        wt = 0.5 if a else 0.5 if short else 1.5 if tk(m) else 1.0
                        if ty:
                            kind = "thanks_to"
                            wt = 0.5
                        out.append(
                            (
                                b[1],
                                p,
                                tk(m),
                                kind,
                                wt,
                                st,
                                tail[-70:] + " >> " + b[3][:60],
                                "",
                            )
                        )
                h = b[3][:110]
                m = THANK.search(h) or THANKF.search(h)
                if m and nw >= 8:
                    p = names(m["n"])
                    p = [x for x in p if x not in BAD]
                    if ok(p):
                        out.append(
                            (
                                sp,
                                p,
                                tk(m),
                                "thanked",
                                1.2 if tk(m) else 0.9,
                                st,
                                tail[-40:] + " >> " + h[:70],
                                "",
                            )
                        )
    return out


def titled(tr):
    """titled names anywhere (for the town's member list) -> [(speaker who says it, title, tokens)]"""
    o = []
    for t in tr:
        for x in t[3:]:
            for m in TITLED.finditer(x):
                p = [q for q in names(m["n"])]
                while p and p[-1] in BAD:
                    p.pop()
                if ok(p):
                    o.append((t[1], tk(m), p))
    return o


CHAIRP = re.compile(
    "(?i)\\b(?:call (?:this|the) (?:\\w+ ){0,4}meeting to order|all (?:those )?in favou?r|any opposed|motion (?:carries|passes|is carried)|(?:is there|do i have|i'?ll entertain|can i (?:get|have)) a (?:motion|second)|(?:open|close) the public hearing|next (?:item|on (?:the|our) agenda)|(?:we are|we're|meeting is) adjourned|please call the roll|roll call,? please|any(?:one| other)? (?:else|comments?|questions?|discussion)|pledge of allegiance|approval of the (?:minutes|agenda)|go ahead|you have the floor|three minutes)\\b"
)
CLERKP = re.compile(f"^\\W*{TT}\\.?\\s+{W}\\W*$")
MEMP = re.compile(
    "(?i)^\\W*(?:so moved|second|i'?ll second|i second|seconded|i'?ll move|i move|i make a motion|i'?ll make (?:a|the) motion|move to|motion to|aye|here|present)\\b"
)
PRESP = re.compile(
    "(?i)\\b(?:next slide|this slide|staff recommends?|staff is recommending|the applicant is|before you (?:tonight|today|this evening)|happy to answer (?:any )?questions|available for (?:any )?questions)\\b"
)


def func(tr):
    """what each voice does in the meeting: counts of chair, clerk, member and presenter phrases, residence and minor flags"""
    f = {}
    for k, t in enumerate(tr):
        new = t[1] not in f
        d = f.setdefault(
            t[1],
            {
                "chair": 0,
                "clerk": 0,
                "mem": 0,
                "pres": 0,
                "res": 0,
                "kid": 0,
                "turns": 0,
                "first": t[0],
            },
        )
        d["turns"] += 1
        x = " ".join(t[3:])
        d["chair"] += len(CHAIRP.findall(x))
        d["pres"] += len(PRESP.findall(x))
        if t[2] <= 5 and CLERKP.match(x):
            d["clerk"] += 1
        if t[2] <= 40 and MEMP.search(x):
            d["mem"] += 1
        if re.search("(?i)\\b(my name|name is|i'm|i am)\\b", x[:420]):
            if RES.search(x[:420]):
                d["res"] += 1
            if KID.search(x[:420]) or YOUNG.search(x[:420]):
                d["kid"] += 1
        if k and tr[k - 1][1] != t[1] and _STUDENT_NEXT.search(tr[k - 1][-1][-120:]):
            d["kid"] += 1
        if new and k and tr[k - 1][1] != t[1] and CHILD.search(tr[k - 1][-1][-160:]):
            d["kid"] += 1
    intro = {}  # young people often speak one after another for the same club, and only one gives an age
    for k, t in enumerate(tr):
        x = " ".join(t[3:])[:420]
        if t[1] not in intro:
            grown = RES.search(x) or ROLE.search(x) or re.search(r"(?i)\byears\b(?! old)", x)
            intro[t[1]] = (k, bool(I_NAME.search(x)) and not grown)
    young = {s for s, d in f.items() if d["kid"]}
    for s, (k, plain) in intro.items():
        near = (tr[j][1] for j in (k - 1, k + 1) if 0 <= j < len(tr) and intro[tr[j][1]][0] == j)
        if plain and any(n in young and n != s for n in near):
            f[s]["kid"] += 1
    return f
