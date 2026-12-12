"""Venue-name rules for discovery from our own meetings (#3380, layer 3).

Pure functions, no I/O: which place names look like a public venue, how strongly, and how spelling variants of one
name merge. The merge is conservative: it never joins two names that could be two places.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass

# (pattern, kind). The first match wins, strongest first. "park" is the lower-confidence kind.
_VENUE_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"amphi\s?theat(?:er|re)s?", "amphitheater"),
    (r"band\s?shell", "bandshell"),
    (r"performing\s+arts?(?:\s+cent(?:er|re))?", "performing_arts"),
    (r"civic\s+cent(?:er|re)", "civic_center"),
    (r"coliseum", "coliseum"),
    (r"arena", "arena"),
    (r"auditorium", "auditorium"),
    (
        r"(?:community|rec(?:reation)?|senior|youth|cultural|event|convention|conference)\s+cent(?:er|re)",
        "community_center",
    ),
    (r"fair\s?grounds?", "fairgrounds"),
    (r"plaza", "plaza"),
    (r"stage", "stage"),
    (r"park", "park"),
)
STRONG_KINDS = frozenset(k for _, k in _VENUE_PATTERNS if k != "park")
_VENUE_RE = [(re.compile(rf"\b{p}\b", re.IGNORECASE), k) for p, k in _VENUE_PATTERNS]

# A road, a department or a generic type of place is not a venue.
_NOT_A_VENUE = re.compile(
    r"\b(?:road|rd|street|st|avenue|ave|boulevard|blvd|drive|dr|lane|ln|highway|hwy|parkway|pkwy|way|"
    r"circle|court|trail|bridge)\b\.?$|"
    r"\b(?:board|commission|committee|department|dept|authority|district|foundation|association|"
    r"maintenance|operations|and\s+rec(?:reation)?|&\s+rec(?:reation)?|ordinance|fund|budget|"
    r"mobile\s+home|trailer|rv|industrial|business|office|research|technology)\s+(?:park|plaza|center)s?\b|"
    r"\b(?:industrial|rv|mobile\s+home|trailer|office|business|research|technology|national|state)\s+park\b|"
    r"\b(?:park|plaza|center|arena|auditorium|stage)\s+(?:church|association|apartments?|hoa|neighborhood|"
    r"elementary|middle|school|hospital|estates|subdivision|inc|llc|foundation|conservancy|golf|ordinance|"
    r"homeowners)\b|"
    r"\bpark\s+(?:board|and\s+rec\w*|&\s+rec\w*|department|commission|authority|improvement|rules|maintenance)\b",
    re.IGNORECASE,
)
# A name that starts mid-sentence ("Is Rosa Park") is a transcript fragment, not a place.
_FUNCTION_WORDS = frozenset(
    {
        "is",
        "it",
        "to",
        "in",
        "on",
        "at",
        "of",
        "and",
        "or",
        "for",
        "from",
        "by",
        "as",
        "was",
        "are",
    }
)
# An organization anywhere in the name ("Forest Park South Avondale Neighborhood Association").
_ORG_WORD = re.compile(
    r"\b(?:association|church|hoa|homeowners|neighborhood\s+association|foundation|conservancy|"
    r"committee|commission|department)\b",
    re.IGNORECASE,
)
# Words that make a name a person or an office, not a place.
_PERSON_TITLE = re.compile(
    r"^(?:mr|mrs|ms|miss|dr|mayor|councilman|councilwoman|councilor|councillor|commissioner|chief|sheriff|"
    r"judge|reverend|rev|pastor|coach|senator|representative|rep|superintendent|president)\b\.?\s",
    re.IGNORECASE,
)
_GENERIC_HEADS = frozenset(
    {
        "the",
        "a",
        "an",
        "our",
        "this",
        "that",
        "city",
        "town",
        "county",
        "local",
        "public",
    }
)


def _ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def venue_kind(name: str) -> str | None:
    """The venue kind a name carries (``amphitheater``, ``park`` ...), or None when it is not a venue name."""
    name = (name or "").strip()
    if (
        not 4 <= len(name) <= 80
        or name.split(" ", 1)[0].lower() in _FUNCTION_WORDS
        or _ORG_WORD.search(name)
        or _NOT_A_VENUE.search(name)
        or _PERSON_TITLE.match(name)
    ):
        return None
    for rx, kind in _VENUE_RE:
        if rx.search(name):
            # A bare "Park" or "Civic Center" names a type of place, not one place.
            if not distinguishing_tokens(name):
                return None
            return kind
    return None


def is_strong(kind: str | None) -> bool:
    return kind in STRONG_KINDS


_SPELLING = (
    (re.compile(r"amphi\s?theat(?:er|re)s?"), "amphitheater"),
    (re.compile(r"\bcent(?:er|re)s?\b"), "center"),
    (re.compile(r"\brec\b"), "recreation"),
    (re.compile(r"\bband\s+shell\b"), "bandshell"),
    (re.compile(r"\bfair\s+grounds?\b"), "fairgrounds"),
    (re.compile(r"\bsaint\b"), "st"),
    (re.compile(r"\bmt\b"), "mount"),
)
_STOP = frozenset({"the", "of", "at", "and", "city", "a"})


def normalize(name: str) -> str:
    """Case, accents, punctuation, possessives, hyphens and the common spellings folded: the exact-match key."""
    s = _ascii(name).lower().replace("&", " and ")
    s = re.sub(r"['’]s\b", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    for rx, rep in _SPELLING:
        s = rx.sub(rep, s)
    return " ".join(t for t in s.split() if t not in _STOP)


def tokens(name: str) -> tuple[str, ...]:
    return tuple(normalize(name).split())


_KIND_WORDS = frozenset(
    {
        "amphitheater", "bandshell", "performing", "arts", "art", "civic", "center", "coliseum", "arena",
        "auditorium", "community", "recreation", "senior", "youth", "cultural", "event", "convention",
        "conference", "fairgrounds", "plaza", "stage", "park", "parks",
    }
)  # fmt: skip


def distinguishing_tokens(name: str) -> tuple[str, ...]:
    """The tokens that say which place it is (not the venue noun, not 'the'/'city')."""
    return tuple(
        t for t in tokens(name) if t not in _KIND_WORDS and t not in _GENERIC_HEADS
    )


def looks_like_person(name: str) -> bool:
    """A title-led name, or a bare 'First Last' with no venue noun, is a person: dropped, never a venue."""
    if _PERSON_TITLE.match(name or ""):
        return True
    return venue_kind(name) is None and bool(
        re.fullmatch(r"[A-Z][a-z]+ (?:[A-Z]\.? )?[A-Z][a-z]+", (name or "").strip())
    )


# Words that make a longer name a different place ("North Birmingham Park" is not "Birmingham Park").
_MODIFIERS = frozenset(
    {"north", "south", "east", "west", "northeast", "northwest", "southeast", "southwest", "upper", "lower",
     "old", "new", "little", "big", "mount", "mini", "central", "downtown", "midtown", "uptown"}
)  # fmt: skip


def _contiguous_subseq(short: tuple[str, ...], long: tuple[str, ...]) -> bool:
    n = len(short)
    return n > 0 and any(long[i : i + n] == short for i in range(len(long) - n + 1))


@dataclass(frozen=True)
class Mention:
    """One place name seen in one meeting."""

    name: str
    jurisdiction_id: str
    video_id: str


@dataclass
class Cluster:
    """Spelling variants of one venue in one jurisdiction."""

    jurisdiction_id: str
    key: str
    kind: str
    variants: dict[str, set[str]]  # raw spelling -> video_ids

    @property
    def video_ids(self) -> set[str]:
        return set().union(*self.variants.values()) if self.variants else set()

    @property
    def canonical_name(self) -> str:
        """The spelling used in the most meetings (ties: the longer, then alphabetical)."""
        return min(self.variants, key=lambda n: (-len(self.variants[n]), -len(n), n))


def merge_variants(mentions: list[Mention]) -> list[Cluster]:
    """Group mentions into one cluster per venue per jurisdiction.

    Step 1 joins names equal after ``normalize``. Step 2 joins a shorter name into a longer one of the same venue kind
    in the same jurisdiction ("Benz Amphitheater" into "Mercedes Benz Amphitheater") when the shorter's
    distinguishing words are a contiguous run of the longer's, it has at least one, and exactly one longer name
    matches (two candidates means we can't tell, so nothing merges).
    """
    by_key: dict[tuple[str, str], Cluster] = {}
    for m in mentions:
        kind = venue_kind(m.name)
        if kind is None or looks_like_person(m.name):
            continue
        key = normalize(m.name)
        cl = by_key.setdefault(
            (m.jurisdiction_id, key),
            Cluster(m.jurisdiction_id, key, kind, defaultdict(set)),
        )
        cl.variants[m.name.strip()].add(m.video_id)

    clusters = list(by_key.values())
    by_juris: dict[str, list[Cluster]] = defaultdict(list)
    for c in clusters:
        by_juris[c.jurisdiction_id].append(c)

    absorbed: dict[int, Cluster] = {}
    for group in by_juris.values():
        for short in group:
            s_tok = distinguishing_tokens(short.canonical_name)
            if not s_tok:
                continue
            longer = [
                c
                for c in group
                if c is not short
                and c.kind == short.kind
                and len(distinguishing_tokens(c.canonical_name)) > len(s_tok)
                and _contiguous_subseq(s_tok, distinguishing_tokens(c.canonical_name))
            ]
            # One longer name, or a chain where every longer name sits inside the longest: join the longest.
            top = max(
                longer,
                key=lambda c: len(distinguishing_tokens(c.canonical_name)),
                default=None,
            )
            if (
                top is not None
                and not any(
                    (set(distinguishing_tokens(c.canonical_name)) - set(s_tok))
                    & _MODIFIERS
                    for c in longer
                )
                and all(
                    _contiguous_subseq(
                        distinguishing_tokens(c.canonical_name),
                        distinguishing_tokens(top.canonical_name),
                    )
                    for c in longer
                )
            ):
                absorbed[id(short)] = top

    def root(c: Cluster) -> Cluster:
        seen = 0
        while id(c) in absorbed and seen < 10:
            c, seen = absorbed[id(c)], seen + 1
        return c

    merged: dict[int, Cluster] = {}
    for c in clusters:
        r = root(c)
        tgt = merged.setdefault(
            id(r), Cluster(r.jurisdiction_id, r.key, r.kind, defaultdict(set))
        )
        for name, vids in c.variants.items():
            tgt.variants[name] |= vids
    return sorted(
        merged.values(), key=lambda c: (-len(c.video_ids), c.jurisdiction_id, c.key)
    )


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", _ascii(text).lower()).strip("_")


def _kind_words(name: str) -> frozenset[str]:
    return frozenset(t for t in tokens(name) if t in _KIND_WORDS)


def matches_seed(cluster_names: list[str], seed_names: list[str]) -> bool:
    """True when a discovered name is a spelling of a seeded venue.

    Equal after ``normalize``; or its distinguishing words are a contiguous run of a seed name's; or a seed name with
    two or more distinguishing words ("Mercedes-Benz Amphitheater") sits inside it ("Tuscaloosa Mercedes-Benz
    Amphitheater"). The same venue noun is required both ways.
    """
    seed_norm = {normalize(s) for s in seed_names}
    for n in cluster_names:
        if normalize(n) in seed_norm:
            return True
        d, kw = distinguishing_tokens(n), _kind_words(n)
        for s in seed_names:
            sd = distinguishing_tokens(s)
            if not d or not sd or not (kw & _kind_words(s)):
                continue
            if (len(sd) > len(d) and _contiguous_subseq(d, sd)) or (
                len(sd) >= 2 and len(d) > len(sd) and _contiguous_subseq(sd, d)
            ):
                return True
    return False
