"""The one question Claude Haiku answers per meeting: who are the voices the free rules left unnamed? (#2968)

Only the lines around each unnamed voice and the lines with a name in them are sent, about 17,000 characters. Change
``PROMPT_VERSION`` with any change to ``SYSTEM`` or ``build_prompt``: saved answers are keyed by it."""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

from llm.openpublica.speaker_names import clues

MODEL = "claude-haiku-5-5"
PROMPT_VERSION = "speaker_names_v1"
MAX_PROMPT_CHARS = 17_000
MAX_LINE_CHARS = 300
MAX_OUTPUT_TOKENS = 16_000  # thinking is billed inside it; 8,000 cut off 4 of 14,385 answers

SYSTEM = """You work out who each voice is in a US local government meeting. Software made the transcript: each line starts with a voice number such as V3, and one number is the same voice all through the meeting. Names are often misheard. Only some lines are shown.

Name a voice only from words shown here:
- they say their own name;
- someone calls on them by name and they speak next;
- someone thanks them or answers them by name right after they speak;
- they answer a roll call;
- they run the meeting and others call them Mayor or Chair plus a name.
"Thank you, Mayor Wolf" names the person spoken to, never the voice that says it. Short answers ("aye", "here") are often given to the wrong voice, so one alone is not enough.
Use the spelling in the known names when it is clearly the same person misheard. Never take a name from that list without words here that point to this voice. If the words don't show who a voice is, use "". A wrong name is much worse than an empty one.
role: official (member of the body), staff (works for the government), applicant (asking for something, or their lawyer or consultant), public, or unknown.
minor: true if they say they are under 18 or a school student; then name is "".
Never infer health, religion, race, immigration status or any other personal trait.

Answer with one JSON array only, one object for each voice you can name or whose role you can tell. Leave out every other voice:
[{"v":3,"name":"First Last","role":"official","sure":"high|medium|low","minor":false,"proof":"up to 12 words copied from a line"}]"""

_TITLE = clues.TT.replace("(?P<t>", "(?:")
_NAMED = re.compile(r"(?i)\bmy name|name is|" + _TITLE + r"\.?\s+(?-i:[A-Z][a-z]{2,})")
#: What a voice's 1st, 2nd, ... longer turn is worth: people are named when they start to speak.
_TURN_WORTH = (5, 4, 2, 1, 1, 1)


def _cut(text: str) -> str:
    return text if len(text) <= MAX_LINE_CHARS else text[:170] + " [...] " + text[-120:]


def pick_lines(turns: list[list[Any]], ask: list[int], max_chars: int = MAX_PROMPT_CHARS) -> list[int]:
    """Indexes of the turns worth sending: each asked voice's first turns with their neighbours, and lines with names."""
    lines = [t[3] if len(t) == 4 else t[3] + " [...] " + t[4] for t in turns]
    seen: Counter[int] = Counter()
    worth: dict[int, float] = {}
    for k, t in enumerate(turns):
        if t[1] in ask and t[2] >= 4 and seen[t[1]] < len(_TURN_WORTH):
            p = _TURN_WORTH[seen[t[1]]]
            seen[t[1]] += 1
            for j, w in ((k - 1, p + 0.5), (k, p), (k + 1, p - 0.2)):
                if 0 <= j < len(turns):
                    worth[j] = max(worth.get(j, 0), w)
        if _NAMED.search(lines[k][-120:]) or _NAMED.search(lines[k][:120]):
            worth[k] = worth.get(k, 0) + 1.5
            worth[k + 1] = max(worth.get(k + 1, 0), 1.4)
            worth[k - 1] = max(worth.get(k - 1, 0), 1.0)
    keep: set[int] = set()
    size = 0
    for k in sorted(worth, key=lambda k: -worth[k]):
        if not 0 <= k < len(turns):
            continue
        cost = len(_cut(lines[k])) + 6
        if size + cost > max_chars:
            break
        keep.add(k)
        size += cost
    return sorted(keep)


def build_prompt(
    turns: list[list[Any]],
    ask: list[int],
    *,
    place: str,
    state_code: str,
    body: str,
    known: list[str],
    summary_names: list[str],
) -> str:
    """``turns``: ``[start, voice, words, text]`` or ``[start, voice, words, head, tail]`` for a long one."""
    out: list[str] = []
    last = None
    for k in pick_lines(turns, ask):
        if last is not None and k != last + 1:
            out.append("--")
        t = turns[k]
        out.append(f"V{t[1]}: {_cut(t[3] if len(t) == 4 else t[3] + ' [...] ' + t[4])}")
        last = k
    return (
        f"Place: {place}, {state_code}. Meeting: {body}\n"
        f"Known names (officials and staff heard in this place's meetings): {'; '.join(known) or 'none'}\n"
        f"People named in this meeting's summary: {'; '.join(summary_names) or 'none'}\n\n"
        "Lines:\n" + "\n".join(out) + "\n\nName these voices: " + ", ".join(f"V{s}" for s in ask)
    )


def parse_answer(text: str) -> list[dict[str, Any]] | None:
    """The model's array with ``v`` as a number, or None when the answer is cut off or isn't JSON."""
    found = re.search(r"\[\s*(?:\{.*\})?\s*\]", text, re.DOTALL)
    if not found:
        return None
    try:
        rows = json.loads(found.group())
    except json.JSONDecodeError:
        return None
    out = []
    for row in rows:
        digits = re.sub(r"\D", "", str(row.get("v"))) if isinstance(row, dict) else ""
        if digits:
            out.append({**row, "v": int(digits)})
    return out
