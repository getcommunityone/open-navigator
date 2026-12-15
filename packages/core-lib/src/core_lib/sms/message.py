"""One outgoing text (#3783): an E.164 number and a body that says how to stop.

``OutgoingText`` refuses (``TextRefused``) a number that isn't E.164 or a body without the word STOP: every text we
send says how to stop, as Twilio's messaging policy and the CTIA guidelines ask. ``segment_count`` gives the number of
SMS segments the body is billed as (GSM-7: 160, or 153 per part; anything else: 70, or 67 per part).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

E164 = re.compile(r"^\+[1-9]\d{7,14}$")
_STOP_WORD = re.compile(r"\bSTOP\b")
MAX_SEGMENTS = 3

# The GSM 03.38 basic set; the extension characters count as two septets.
_GSM_BASIC = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
_GSM_EXTENDED = set("^{}\\[~]|€\f")


class TextRefused(ValueError):
    """A text we won't send as written. The message names the problem, never the number or the body."""


def is_e164(phone: str) -> bool:
    return bool(E164.match(phone or ""))


def segment_count(body: str) -> int:
    """How many SMS segments ``body`` takes."""
    if all(ch in _GSM_BASIC or ch in _GSM_EXTENDED for ch in body):
        septets = sum(2 if ch in _GSM_EXTENDED else 1 for ch in body)
        return 1 if septets <= 160 else -(-septets // 153)
    # UCS-2: count UTF-16 code units, so an emoji takes two.
    units = len(body.encode("utf-16-le")) // 2
    return 1 if units <= 70 else -(-units // 67)


@dataclass(frozen=True)
class OutgoingText:
    to: str
    body: str

    def __post_init__(self) -> None:
        if not is_e164(self.to):
            raise TextRefused(
                "the number must be in E.164 form, for example +12055550100"
            )
        if not self.body.strip():
            raise TextRefused("the body is empty")
        if not _STOP_WORD.search(self.body):
            raise TextRefused("the body must say how to stop (the word STOP)")
        if segment_count(self.body) > MAX_SEGMENTS:
            raise TextRefused(f"the body is longer than {MAX_SEGMENTS} segments")

    @property
    def segments(self) -> int:
        return segment_count(self.body)
