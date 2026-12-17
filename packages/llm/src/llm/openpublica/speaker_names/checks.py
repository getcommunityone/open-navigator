"""Code check on a model's name (#2968): keep it only if the transcript's own words point to this voice.
ok when the voice introduces itself, or a DIFFERENT voice says the name right before or right after it speaks.
A name the voice says to or about someone else ("Counselor De Walker, those are ...", a clerk's roll) is refused."""

import re

MEMB = "(?:vice |deputy )?(?:mayor|chair\\w*|council\\s?\\w*|councill?or|counsell?or|alder\\w*|commissioner|supervisor|trustee|select\\w+|president|member|mr|mrs|ms|miss|madam|sir|judge|pro tem(?: at)?|doctor|dr)\\.?"


_VOTES = re.compile(r"^\W*(?:(?:yes|aye|yea|yeah|no|nay|here|present)\b\W*){2,}$", re.IGNORECASE)
"""Several members' votes heard as one voice ("Yes. Yes. Yes."): the name called just before is not this voice."""


def name_words(n):
    return [
        x
        for x in re.findall(r"(?:[^\W\d_]|['\-])+", (n or "").lower())
        if x
        not in {
            "mr",
            "mrs",
            "ms",
            "dr",
            "jr",
            "sr",
            "chief",
            "deputy",
            "mayor",
            "chair",
        }
    ]


def evidence(tr, s, name):
    """Why the words tie ``name`` to voice ``s``, or None when nothing does."""
    t = name_words(name)
    if not t:
        return None
    keys = [t[-1]] + ([t[0]] if len(t) > 1 else [])
    for k, x in enumerate(tr):
        own = x[1] == s
        txt = " ".join(x[3:])
        low = txt.lower()
        if own:
            for q in keys:
                for m in re.finditer(f"\\b{re.escape(q)}\\b", low[:420]):
                    before = low[max(0, m.start() - 70) : m.start()]
                    if re.search(
                        "\\b(my name is|(?<!her )(?<!his )(?<!their )(?<!whose )name is|(?<!her )(?<!his )(?<!their )name's|^name|i'm|i am|this is|that's|it's)\\b[^.?!]{0,45}$",
                        before,
                    ):
                        return "says own name"
                    if (
                        m.start() < 60
                        and (not re.search(MEMB + "\\s*(?:\\w+\\s+)?$", before))
                        and (
                            not re.search(
                                "\\b(thank you|thanks|to|with|for|and|hello|hi|hey)[,\\s]+(?:\\w+\\s+)?$",
                                before,
                            )
                        )
                        and re.match(
                            "[a-z' \\-]{0,25}[,.]\\s*(?:uh |um |and )*(?:i\\b|here|with|from|[a-z ]{0,30}(?:director|planner|manager|chief|officer|analyst|engineer|attorney|station|department|ward|resident|street|avenue|lane|road|months?|years?)|\\d)",
                            low[m.end() : m.end() + 70],
                        )
                    ):
                        return "says own name"
            continue
        nxt = k + 1 < len(tr) and tr[k + 1][1] == s and not _VOTES.match(tr[k + 1][3])
        prv = k > 0 and tr[k - 1][1] == s
        for q in keys:
            if nxt and re.search(f"\\b{re.escape(q)}\\b", low[-170:]):
                return "called on"
            if prv and re.search(f"\\b{re.escape(q)}\\b", low[:110]):
                return "answered by name"
    return None


_ANSWER = re.compile(
    r"^\W*(?:here|present|aye|yes|yea|yay|yeah|no|nay|i vote (?:yes|no)|abstain)\b",
    re.IGNORECASE,
)
_ROLL_WORD = re.compile(r"\b(?:yes|here|aye|present)\b", re.IGNORECASE)
_ROLL_NAME = re.compile(
    r"(?:(?:Mayor|Council\w*|Commissioner|Supervisor|Mr|Ms|Mrs)\.?\s+(?:member\s+)?([A-Z][a-z]+))"
    r"|(?:^|[.?] )([A-Z][a-z]+ [A-Z][a-z]+)[.?,]"
)
_LAST_NAME = re.compile(r"([A-Z][A-Za-z'’\-]{2,})[\s,.?!]*$")
ROLL_READER_NAMES = 3


def roll_names_read(tr, s):
    """How many different names voice ``s`` reads out the way a clerk calls the roll."""
    seen = set()
    for turn in tr:
        if turn[1] != s:
            continue
        for text in turn[3:]:
            if _ROLL_WORD.search(text) or len(text.split()) <= 5:
                seen |= {m[1] or m[2] for m in _ROLL_NAME.finditer(text)}
    return len(seen)


def reads_the_roll(tr, s, name):
    """True when voice ``s`` is the one calling names and says this one itself: it names someone else."""
    last = name.split()[-1].lower()
    return roll_names_read(tr, s) >= ROLL_READER_NAMES and any(
        turn[1] == s and last in " ".join(turn[3:]).lower() for turn in tr
    )


def only_shared_roll_answers(tr, s, name, same):
    """True when voice ``s`` answers the roll for two or more people and nothing else ties it to ``name``.

    Short answers often land on the wrong voice, so "Davis. Present. Pearl. Present." by one voice names nobody.
    ``same(a, b)`` says whether two surnames are the same one spelled differently."""
    answered = []
    last = name.split()[-1]
    for k, turn in enumerate(tr):
        if turn[1] != s:
            if k and tr[k - 1][1] == s and tr[k - 1][2] > 8 and _has(last, turn[3][:110]):
                return False  # thanked or answered by name after really speaking
            continue
        if _has(last, turn[3][:420]) and re.search(r"\b(?:my name|i'm|i am)\b", turn[3][:420], re.IGNORECASE):
            return False
        if not k or tr[k - 1][1] == s:
            continue
        before = tr[k - 1][-1]
        if turn[2] > 8 and not _ANSWER.match(turn[3]):
            if _has(last, before[-170:]):
                return False  # called on, then spoke
            continue
        m = _LAST_NAME.search(before[-60:])
        if m and not any(same(m[1], a) for a in answered):
            answered.append(m[1])
    return len(answered) >= 2


def _has(word, text):
    return re.search(rf"\b{re.escape(word.lower())}\b", text.lower()) is not None


def first_name_confirmed(tr, first, last, listed, common_firsts, same, same_first):
    """A first name is shown only when this meeting or a list for the place ties it to this surname.

    ``listed`` holds (first, last) pairs from the place's roster, the meeting's summary and Open Publica's own names.
    A spoken pair counts when the speaker introduces themselves with it, or the first name is a common one:
    "Pratin Pierce" is a misheard "Pro Tem Pierce"."""
    if any(same(b, last) and same_first(a, first) for a, b in listed):
        return True
    pair = re.compile(rf"\b{re.escape(first)}\s+(?:[A-Z]\.?\s+)?{re.escape(last)}\b", re.IGNORECASE)
    for turn in tr:
        for text in turn[3:]:
            for m in pair.finditer(text):
                intro = re.search(
                    r"\b(?:my name is|my name's|i'm|i am|this is)\b[^.?!]{0,20}$",
                    text[: m.start()],
                    re.IGNORECASE,
                )
                if intro or m.start() < 25 or first.lower() in common_firsts:
                    return True
    return False


_OWN_INTRO = re.compile(
    r"\b(?:my name is|my name's|i am|i'm)\s+(?:(?:dr|mr|mrs|ms|reverend|council\s?member)\.?\s+)?"
    r"([A-Z][\w'’\-]+)\s+(?:[A-Z]\.?\s+)?([A-Z][\w'’\-]+)",
    re.IGNORECASE,
)


def another_voice_says_it(tr, s, first, last, same, same_first):
    """True when a different voice introduces itself with this full name and ``s`` never does: the caller's next
    speaker was someone else."""
    others = False
    for turn in tr:
        for text in turn[3:]:
            for m in _OWN_INTRO.finditer(text):
                if same(m[2], last) and same_first(m[1], first):
                    if turn[1] == s:
                        return False
                    others = True
    return others


def surname_heard(tr, s, last, same):
    """True when voice ``s``, or a voice just before or after it, says a word that sounds like ``last``.

    "My name is Hilda, with Dignity and Power Now" is not Supervisor Hilda Solis: a first name alone never picks up a
    surname from the town's list."""
    for k, turn in enumerate(tr):
        near = turn[1] == s or any(0 <= j < len(tr) and tr[j][1] == s for j in (k - 1, k + 1))
        if near and any(same(w, last) for w in re.findall(r"[A-Z][\w'’\-]+", " ".join(turn[3:]))):
            return True
    return False


def with_saint(tr, last):
    """``Fleur`` -> ``St. Fleur`` when that is how the meeting says it."""
    says = re.compile(rf"\b(St\.?|Saint|San|Santa) {re.escape(last)}\b", re.IGNORECASE)
    for turn in tr:
        for text in turn[3:]:
            if m := says.search(text):
                return f"{m[1]} {last}"
    return last


_STREET = frozenset(
    [
        "street",
        "avenue",
        "road",
        "drive",
        "lane",
        "court",
        "circle",
        "boulevard",
        "path",
        "way",
        "place",
        "terrace",
        "trail",
        "parkway",
        "highway",
        "square",
    ]
)


def is_street(tr, last):
    """True when ``last`` is the end of an address: "Anna Kelly Path 84060" lives on Kelly Path."""
    if last.lower() not in _STREET:
        return False
    address = re.compile(rf"\b{re.escape(last)}\W+(?:(?:in|apartment|unit|north|south|east|west)\W+)?\d", re.IGNORECASE)
    return any(address.search(text) for turn in tr for text in turn[3:])
