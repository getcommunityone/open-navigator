"""Free last step (#4321): find organizations the model named in other meetings but left out, or was unsure of, here.

"Home Depot" accepted in three meetings is Home Depot in the next one too. Only names that mean one thing are used:
letters such as "CTA" count only in a state where they were spelled out the same way each time. The model itself says which
phrases are worth it: shown "City Hall" it listed an organization 1 time in 100, shown "Salvation Army" 78 (2026-12-17)."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable

from llm.mentions.patterns import BRAND_RE
from llm.mentions.referenced.check import ORG_TYPES, Reference, is_own
from llm.mentions.referenced.lines import Line, generic, key

MIN_MEETINGS = 3
ONE_MEANING = 0.8  # this share of its meetings must give a phrase the same name
MAX_WORDS = 8
MIN_LISTED = 0.4  # of the meetings where the model was shown the phrase, the share where it listed the name
_WORD = re.compile(r"[A-Za-z0-9&'’.\-]+")
_VAGUE = re.compile(  # each place has its own, so the phrase alone names none of them
    r"(?i)^(?:the )?(?:(?:state|county|city|public|local|high|middle|elementary|community|senior|health|police|fire|chamber|rotary|lions|boys|"
    r"girls|and|of|for|commerce|department|school|schools|district|center|library|college|university|club|hospital|church|association|office|"
    r"board|housing|authority|water|transportation|environmental|quality|education|services|human|family|parks|recreation|planning|"
    r"economic|development|downtown|historical|society|foundation|council|commission|management|emergency|natural|resources)\W*)+$"
)

_PLACE = re.compile(  # said about a place far more often than about its government
    r"(?i)^(?:(?:the )?(?:city|town|state|county|village|commonwealth|borough|township) of .*|(?:.* )?county|.* state|(?:north|south|west|new) \w+)$"
)


def _words(text: str) -> tuple[str, ...]:
    return tuple(w.strip(".'’-").lower() for w in _WORD.findall(text) if w.strip(".'’-"))


class Known:
    """Phrases that name one organization, from ``(heard, name, type, state, meeting)`` of every accepted reference."""

    def __init__(self, accepted: Iterable[tuple[str, str, str, str, str]]):
        meetings: dict[tuple, dict[str, set]] = defaultdict(lambda: defaultdict(set))
        spelled: dict[str, Counter] = defaultdict(Counter)
        kinds: dict[str, Counter] = defaultdict(Counter)
        for heard, name, kind, state, meeting in accepted:
            words = _words(heard)
            if not words or len(words) > MAX_WORDS or kind not in ORG_TYPES:
                continue
            spelled[key(name)][name] += 1
            kinds[key(name)][kind] += 1
            if kind == "worship" or (kind == "government" and _PLACE.match(heard)):
                continue  # "Heavenly Father" is a prayer; a faith is never read into passing words
            for where in ("", state):
                meetings[(where, words, heard.isupper())][key(name)].add(meeting)
        self.phrases: dict[tuple, tuple[str, str]] = {}
        for (where, words, letters), names in meetings.items():
            total = len(set().union(*names.values()))
            best = max(names, key=lambda n: len(names[n]))
            if total < MIN_MEETINGS or len(names[best]) < ONE_MEANING * total:
                continue
            phrase = " ".join(words)
            if generic(phrase) or _VAGUE.match(phrase):
                continue
            if len(words) == 1 and not BRAND_RE.search(spelled[best].most_common(1)[0][0]) and (not letters or not where):
                continue  # one everyday word is a name only for a listed brand, or as letters within one state
            self.phrases[(where, words)] = (spelled[best].most_common(1)[0][0], kinds[best].most_common(1)[0][0])
        self._shown: dict[tuple, set] = defaultdict(set)
        self._listed: dict[tuple, set] = defaultdict(set)
        self._index()

    def _index(self) -> None:
        self.longest: dict[str, int] = {}  # first word -> the longest phrase it starts; most words start none
        for _, words in self.phrases:
            self.longest[words[0]] = max(len(words), self.longest.get(words[0], 0))

    def shown(self, lines: Iterable[Line], state: str, own_place: str, listed: Iterable[str], meeting: str) -> None:
        """Count what the model did with each phrase in the lines it was sent. ``listed``: the names kept, as keys."""
        listed, place = set(listed), key(own_place)
        for line in lines:
            for heard, name, _ in self.find(line.text, state):
                if not is_own(name, place):
                    self._shown[(_words(heard), name)].add(meeting)
                    if key(name) in listed:
                        self._listed[(_words(heard), name)].add(meeting)

    def keep_listed(self) -> None:
        """Drop the phrases the model mostly passed over, and those it was hardly shown."""

        def good(words: tuple[str, ...], name: str) -> bool:
            n = len(self._shown[(words, name)])
            return n >= MIN_MEETINGS and len(self._listed[(words, name)]) >= MIN_LISTED * n

        self.phrases = {(where, words): v for (where, words), v in self.phrases.items() if good(words, v[0])}
        self._index()

    def find(self, text: str, state: str) -> list[tuple[str, str, str]]:
        """``(heard, name, type)`` for each phrase in ``text``, the longest first at each word."""
        spots = [m for m in _WORD.finditer(text) if m[0].strip(".'’-")]
        words = [m[0].strip(".'’-").lower() for m in spots]
        out, after = [], 0
        for i, word in enumerate(words):
            if i < after or word not in self.longest or not text[spots[i].start()].isupper():
                continue
            for n in range(min(self.longest[word], len(words) - i), 0, -1):
                part = tuple(words[i : i + n])
                hit = self.phrases.get((state, part)) or self.phrases.get(("", part))
                heard = text[spots[i].start() : spots[i + n - 1].end()].strip(".'’-")
                if hit and heard.split()[-1][0].isupper() and (n > 1 or self._one_word(heard, hit[0], text)):
                    out.append((heard, *hit))
                    after = i + n
                    break
        return out

    @staticmethod
    def _one_word(heard: str, name: str, text: str) -> bool:
        """Letters stay capitals; a brand must not merely start a sentence ("Target the worst streets first")."""
        return heard.isupper() or not re.search(rf"(?:^|[.?!]\s+){re.escape(heard)}\b", text)


def sweep(
    lines: Iterable[Line], known: Known, state: str, own_place: str, already: Iterable[str] = ()
) -> list[Reference]:
    """One reference for each known organization not in ``already`` (keys), at the first line that names it."""
    done, place, out = set(already), key(own_place), []
    base = re.sub(r"^(?:city|town|village|county|township|borough) of | (?:city|town|village|county|township|borough)$", "", place)
    for line in lines:
        for heard, name, kind in known.find(line.text, state):
            if key(name) in done or is_own(name, place) or is_own(heard, place):
                continue
            if kind == "government" and base and key(name).startswith(base + " "):
                continue  # "Pasadena Water and Power", said in Pasadena
            done.add(key(name))
            out.append(Reference("organization", key(name), heard, name, kind, None, None, "mention", line.text, line.start, "known"))
    return out
