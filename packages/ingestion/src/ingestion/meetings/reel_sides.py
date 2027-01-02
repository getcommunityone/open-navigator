"""The two-sided Reel: people and organizations for and against, one town's slide, the country's slide (#6044).

A question over the first clip, one or more labelled clips with the real meeting sound, a For/Against slide for the place, a
For/Against slide for the country, then a closing slide. ``reel_export`` runs it for any plan that says ``style: sides``:

    python -m ingestion.meetings.reel_export check  tuscaloosa-short-term-rentals
    python -m ingestion.meetings.reel_export render tuscaloosa-short-term-rentals --music guitar.mp3

A plan with a ``full`` section also makes one Reel for each side: that person's whole statement, ending on the other side's card,
so the two and the summary can be watched one after another:

    python -m ingestion.meetings.reel_export render windsor-plate-cameras --side against --music guitar.mp3

Plans are in ``reel_plans/sides/``. A person writes each one and watches the whole clip. Nothing here writes copy. Every quote
on a slide carries the recording and the second it was said, and ``check`` looks it up in our saved transcript when we have it.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from PIL import Image, ImageDraw, ImageFont
from scrapers.youtube.continuous import youtube_lock
from scrapers.youtube.download_meeting_audio import is_block_error
from scrapers.youtube.vpn_guard import note_youtube_refusal, require_vpn

from ingestion.meetings import reel_export as base
from ingestion.meetings.reel_export import (
    FPS,
    HEIGHT,
    LEFT,
    LOADED,
    NEUTRAL_LINE,
    REPO,
    SAFE_BOTTOM,
    SAFE_RIGHT,
    WIDTH,
    Caption,
    PlanError,
)

PLANS = base.PLANS / "sides"
FONT_FILES = Path(__file__).resolve().parent / "reel_fonts"
TRANSCRIPTS = REPO / "data" / "cache" / "gemini_audio"
USER_AGENT = "open-navigator"
MAX_SECONDS, HOOK_SECONDS = 60.0, 3.4
SLIDE_SECONDS, CLOSING_SECONDS = 6.5, 4.0
# One side's whole statement, then the other side's card
FULL_SECONDS, NEXT_SECONDS = 120.0, 7.0
VIDEO_TOP, VIDEO_HEIGHT, CAPTION_MIDDLE = 330, 1350, 1352
# The words being said, as the site's Reels show them (ClipCaptions.tsx): a few at a time, the one being said in yellow
PHRASE_WORDS, PHRASE_LETTERS, LIT = 4, 18, "#fde047"
WORDS_STRIP = (0, CAPTION_MIDDLE - 84, WIDTH, CAPTION_MIDDLE + 84)
WORDS_STAY = 0.8  # seconds the last words stay up when nobody is speaking
# The guitar comes in under the last words, plays through the slides and fades out with the last one
MUSIC_LEAD, MUSIC_LUFS = 1.4, -19
TEAL, DARK, MINT, PALE = "#0f766e", "#04181a", "#5eead4", "#d6f5f0"
SIDES = {"for": ("#166534", "#dcfce7"), "against": ("#991b1b", "#fee2e2"), "vote": ("#115e59", "#ccfbf1")}  # fmt: skip
# Someone at a meeting who isn't an official is shown by a role, never by name
_FILE = re.compile(r"^https://[^?#\s]+\.(mp4|m4v|mov|webm)$", re.IGNORECASE)
_ARCHIVE = re.compile(r"^https://archive\.org/download/[^?]+\.mp4$")
_FILLER = re.compile(r"\b(um+|uh+)\b,?")


@dataclass(frozen=True)
class Line(Caption):
    """``at`` is the second each word is said, one for every word. ``reel_words`` writes it from the recording."""

    at: tuple[float, ...] = ()


@dataclass(frozen=True)
class Phrase:
    """A few words on one line. ``at`` and ``end`` are seconds into the clip."""

    words: tuple[str, ...]
    at: tuple[float, ...]
    end: float


@dataclass(frozen=True)
class Clip:
    source: str
    start: float
    end: float
    side: str
    label: str
    who: str
    captions: tuple[Line, ...]
    left: float = 0.5
    top: float = 0.0
    zoom: float = 1.0
    day: date | None = None  # only for a clip from another meeting

    @property
    def seconds(self) -> float:
        return round(self.end - self.start, 3)


@dataclass(frozen=True)
class Said:
    """One side of a slide: why, in a few of our words, then what someone said and where."""

    label: str
    reason: str
    quote: str
    who: str
    source: str
    second: float
    count: str = ""


@dataclass(frozen=True)
class Slide:
    title: str
    note: str
    for_: Said
    against: Said
    foot: str


@dataclass(frozen=True)
class Decision:
    """How it ended, not how an early vote went. ``date`` is None when we looked and found no decision (#6051).

    ``outcome`` is the few words on every clip, such as "Rental approved"; ``result`` is the sentence on the place's slide.
    """

    date: date | None
    outcome: str
    result: str
    source: str

    @property
    def stamp(self) -> str:
        return f"{self.outcome}  \u00b7  {_day(self.date)}" if self.date else self.outcome


@dataclass(frozen=True)
class Full:
    """One side's whole statement, for a Reel of its own."""

    hook: tuple[str, ...]
    clip: Clip


@dataclass(frozen=True)
class SidesPlan:
    slug: str
    topic: str
    place: str
    date: date
    decision: Decision
    hook: tuple[str, ...]
    clips: tuple[Clip, ...]
    local: Slide
    national: Slide
    question: str
    sources: tuple[str, ...]
    full: dict[str, Full] = field(default_factory=dict)

    @property
    def every_clip(self) -> tuple[Clip, ...]:
        """In the order they are in the file."""
        return (*self.clips, *(f.clip for f in self.full.values()))

    @property
    def clip_seconds(self) -> float:
        return round(sum(c.seconds for c in self.clips), 3)

    @property
    def seconds(self) -> float:
        return round(self.clip_seconds + 2 * SLIDE_SECONDS + CLOSING_SECONDS, 3)

    @property
    def quotes(self) -> tuple[Said, ...]:
        return tuple(
            s for p in (self.local, self.national) for s in (p.for_, p.against)
        )


def find_plan(name: str) -> Path | None:
    path = PLANS / f"{name}.yaml"
    return path if path.is_file() else None


def parse_plan(raw: dict[str, Any], slug: str) -> SidesPlan:
    def slide(part: dict[str, Any], foot: str) -> Slide:
        for side in ("for", "against"):
            if not part.get(side):
                raise PlanError(
                    f"The slide {part.get('title')!r} shows only one side; it needs {side!r} too"
                )
        return Slide(
            part["title"],
            part["note"],
            Said(**part["for"]),
            Said(**part["against"]),
            foot,
        )

    def clip(part: dict[str, Any]) -> Clip:
        said = tuple(
            Line(speaker=part["who"], **{**w, "at": tuple(w.get("at", ()))})
            for w in part["captions"]
        )
        return Clip(**{**part, "captions": said})

    def full(side: str, part: dict[str, Any]) -> Full:
        rest = {k: v for k, v in part.items() if k != "hook"}
        return Full(tuple(part["hook"]), clip({**rest, "side": side}))

    try:
        plan = SidesPlan(
            slug=slug,
            topic=raw["topic"],
            place=raw["place"],
            date=raw["date"],
            decision=Decision(**raw["decision"]),
            hook=tuple(raw["hook"]),
            clips=tuple(map(clip, raw["clips"])),
            local=slide(raw["local"], raw["decision"]["result"]),
            national=slide(raw["national"], raw["national"]["foot"]),
            question=raw["closing"]["question"],
            sources=tuple(raw["sources"]),
            full={side: full(side, part) for side, part in raw.get("full", {}).items()},
        )
    except (KeyError, TypeError) as error:
        raise PlanError(f"The plan is missing or misspells a field: {error}") from error
    check_plan(plan)
    return plan


def check_plan(plan: SidesPlan) -> None:
    if not isinstance(plan.date, date):
        raise PlanError("date must be the meeting's date, such as 2026-09-28")
    decided = plan.decision
    if decided.date is not None and not isinstance(decided.date, date):
        raise PlanError(
            "decision.date is the day it was decided, such as 2026-05-12, or null when we found no vote"
        )
    if not decided.outcome or not decided.result or not str(decided.source).startswith("https://"):  # fmt: skip
        raise PlanError(
            "The decision needs its outcome, its result and the public record it comes from"
        )
    if {c.side for c in plan.clips[:2]} != {"for", "against"}:
        raise PlanError(
            "The first two clips come from opposite sides: put the other side second"
        )
    if plan.seconds > MAX_SECONDS:
        raise PlanError(f"The Reel is {plan.seconds:g}s; the most is {MAX_SECONDS:g}s")
    if plan.full and set(plan.full) != {"for", "against"}:
        raise PlanError("Full statements come in pairs: one for and one against")
    for part in plan.full.values():
        if part.clip.seconds > FULL_SECONDS:
            raise PlanError(f"The full statement is {part.clip.seconds:g}s; the most is {FULL_SECONDS:g}s")  # fmt: skip
    if not plan.sources:
        raise PlanError("List the public records the copy was checked against")
    for clip in plan.every_clip:
        if clip.side not in SIDES:
            raise PlanError(
                f"A clip's side is one of {', '.join(SIDES)}, not {clip.side!r}"
            )
        if not 0 <= clip.start < clip.end:
            raise PlanError(
                f"A clip ends before it starts: {clip.start:g} to {clip.end:g}"
            )
        _check_source(clip.source)
        previous = clip.start
        for caption in clip.captions:
            if caption.start < previous or not caption.start < caption.end <= clip.end:
                raise PlanError(
                    f"Caption out of order or outside its clip: {caption.words!r}"
                )
            previous = caption.end
    for said in plan.quotes:
        if not said.quote or not said.who or not said.source or said.second is None:
            raise PlanError(
                f"A quote needs its words, who said it, the recording and the second: {said.reason!r}"
            )
        _check_source(said.source)
    plain = base._plain
    parts = [plan.local, plan.national]
    ours = [
        *plan.hook,
        *(line for f in plan.full.values() for line in f.hook),
        plan.question,
        plan.topic,
        *(t for p in parts for t in (p.title, p.note, p.foot)),
    ]
    ours += [t for s in plan.quotes for t in (s.label, s.reason, s.count)] + [
        c.label for c in plan.every_clip
    ]
    # an organization's name is a name, not our wording, so it is held to the privacy rules only
    names = [plan.place, *(c.who for c in plan.every_clip), *(s.who for s in plan.quotes)]
    for text in map(plain, ours):
        # a line of the hook that quotes the speaker is shown as a quote
        found = (
            None
            if re.fullmatch(r"[\u201c\"].*[\u201d\"]", text)
            else LOADED.search(text)
        )
        if found:
            raise PlanError(f"Loaded or assumed wording {found[0]!r} in {text!r}")
    if base._reels_rule("decision_clip_school_name_pattern").search(
        plain(f"{plan.place} {' '.join(names)}")
    ):
        raise PlanError("School meetings are left out: a student may be on video")
    # an address can run over two captions, so each clip's words are read together as well
    said_aloud = [" ".join(w.words for w in c.captions) for c in plan.every_clip]
    for text in map(
        plain, [*ours, *names, *said_aloud, *(s.quote for s in plan.quotes)]
    ):
        for rule, what in base.SPOKEN_RULES.items():
            if base._reels_rule(rule).search(text):
                raise PlanError(
                    f"The plan has {what}. The recording can't be redacted, so leave this out"
                )
    for line in (line for clip in plan.every_clip for line in clip.captions):
        if line.at and (
            len(line.at) != len(line.words.split())
            or list(line.at) != sorted(line.at)
            or not line.start <= line.at[0] <= line.at[-1] < line.end
        ):
            # last, and without the words: they could be an address
            raise PlanError(
                f"Every word needs its own second, in order and inside its caption (reel_words writes them): the one at {line.start:g}s"
            )


def _check_source(source: str) -> None:
    if not (base._VIDEO_ID.match(source) or _FILE.match(source)):
        raise PlanError(
            f"A source is a YouTube video id or a public https video file, not {source!r}"
        )


# --- quotes ----------------------------------------------------------------------------------------------------------


def _words(text: str) -> str:
    text = _FILLER.sub(" ", text.replace("\u2019", "'").lower())
    return " ".join(re.findall(r"[a-z0-9']+", text))


def quote_found(said: Said, transcripts: Path = TRANSCRIPTS) -> bool | None:
    """Whether the quote is in our transcript within a minute of its second. None when we hold no transcript of it."""
    files = sorted(
        p for p in (transcripts / said.source).glob("transcribe-*.txt") if "snapped" not in p.name
    ) if base._VIDEO_ID.match(said.source) else []  # fmt: skip
    if not files:
        return None
    near = []
    for line in files[-1].read_text(encoding="utf-8").splitlines():
        cells = line.split(" | ", 4)
        if (
            len(cells) == 5
            and cells[0].isdigit()
            and abs(int(cells[0]) - said.second) <= 60
        ):
            near.append(cells[4])
    return _words(said.quote.strip("\u2026. ")) in _words(" ".join(near))


def describe(plan: SidesPlan, transcripts: Path = TRANSCRIPTS) -> str:
    rows = [
        f"{plan.place}, {plan.topic}, {plan.date}: {plan.seconds:.1f}s",
        f"Hook: {' / '.join(plan.hook)}",
    ]
    for clip in plan.every_clip:
        rows.append(
            f"Clip ({clip.seconds:g}s) {clip.label}, {clip.who}: {clip.source} {clip.start:g} to {clip.end:g}"
        )
        rows += [f"    {c.start:.1f}-{c.end:.1f} {c.words}" for c in clip.captions]
    answer = {
        True: "in our transcript",
        False: "NOT in our transcript",
        None: "no transcript here: check by hand",
    }
    for part in (plan.local, plan.national):
        rows.append(f"Slide: {part.title} ({part.note})")
        rows += [
            f"    {s.label} {s.count}: {s.quote!r}, {s.who} [{s.source} at {s.second:g}, {answer[quote_found(s, transcripts)]}]"
            for s in (part.for_, part.against)
        ]
        rows.append(f"    {part.foot}")
    rows.append(f"Closing: {plan.question}")
    return "\n".join([*rows, *(f"Source: {s}" for s in plan.sources)])


def refuse_missing_quotes(plan: SidesPlan, transcripts: Path = TRANSCRIPTS) -> None:
    for said in plan.quotes:
        if quote_found(said, transcripts) is False:
            raise PlanError(
                f"These words aren't in our transcript of {said.source} near {said.second:g}s: {said.quote!r}"
            )


# --- drawing ---------------------------------------------------------------------------------------------------------


@cache
def _font(size: int, weight: int, serif: bool = False) -> ImageFont.FreeTypeFont:
    name = "PlayfairDisplay.ttf" if serif else "SourceSans3.ttf"
    font = ImageFont.truetype(str(FONT_FILES / name), size)
    font.set_variation_by_axes([weight])
    return font


@cache
def _background() -> Image.Image:
    top, bottom = (17, 94, 89), (4, 24, 26)
    strip = Image.new("RGBA", (1, HEIGHT))
    for y in range(HEIGHT):
        strip.putpixel(
            (0, y),
            (
                *(
                    int(a + (b - a) * y / HEIGHT)
                    for a, b in zip(top, bottom, strict=True)
                ),
                255,
            ),
        )
    return strip.resize((WIDTH, HEIGHT))


class Sheet:
    """A frame that refuses text under the app's own buttons: nothing in the bottom fifth or the right 15%."""

    def __init__(self, solid: bool = False) -> None:
        self.image = (
            _background().copy()
            if solid
            else Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        )
        self.draw = ImageDraw.Draw(self.image)

    def line(
        self,
        x: float,
        y: float,
        text: str,
        font: ImageFont.FreeTypeFont,
        fill: str,
        anchor: str = "la",
        **more: Any,
    ) -> None:
        box = self.draw.textbbox(
            (x, y),
            text,
            font=font,
            anchor=anchor,
            stroke_width=more.get("stroke_width", 0),
        )
        if box[2] > SAFE_RIGHT + 1 or box[3] > SAFE_BOTTOM:
            raise PlanError(f"{text!r} runs under the app's buttons; shorten the copy")
        self.draw.text((x, y), text, font=font, fill=fill, anchor=anchor, **more)

    def text(
        self, y: int, text: str, font: ImageFont.FreeTypeFont, fill: str, step: int,
        left: int = LEFT, right: int = SAFE_RIGHT, centred: bool = False, most: int = 9, **more: Any,
    ) -> int:  # fmt: skip
        rows = base.wrap(text, font, right - left)
        if len(rows) > most:
            raise PlanError(f"Too long for its place, shorten it: {text!r}")
        for row in rows:
            x = (left + right) / 2 if centred else left
            self.line(x, y, row, font, fill, "ma" if centred else "la", **more)
            y += step
        return y

    def pill(self, x: int, y: int, text: str, size: int, ink: str, tint: str) -> int:
        font = _font(size, 800)
        height, pad = round(size * 1.55), round(size * 0.6)
        end = x + font.getlength(text) + 2 * pad
        self.draw.rounded_rectangle((x, y, end, y + height), height // 2, fill=tint)
        self.line(x + pad, y + height / 2, text, font, ink, "lm")
        return round(end)

    def ring(self, x: float, y: float, r: int) -> None:
        self.draw.ellipse(
            (x - r, y - r, x + r, y + r),
            fill="white",
            outline="#0d9488",
            width=max(3, r // 8),
        )
        self.draw.text(
            (x, y), "C1", font=_font(round(r * 0.95), 800), fill=TEAL, anchor="mm"
        )

    def brand(self, y: int) -> None:
        self.ring(LEFT + 34, y, 34)
        self.line(
            LEFT + 88, y, "CommunityOne Navigator", _font(46, 700, True), "white", "lm"
        )


def _day(day: date) -> str:
    return f"{day:%b} {day.day}, {day.year}".replace("Sep ", "Sept ")


def _fitted(text: str, room: float) -> ImageFont.FreeTypeFont:
    size = 34
    while _font(size, 600).getlength(text) > room and size > 24:
        size -= 1
    return _font(size, 600)


def draw_frame(plan: SidesPlan, clip: Clip) -> Image.Image:
    """What stays up over a clip: our name, when it was decided, the place and topic, the side, who is speaking and when."""
    sheet = Sheet()
    sheet.image.paste(_background().crop((0, 0, WIDTH, VIDEO_TOP)), (0, 0))
    below = VIDEO_TOP + VIDEO_HEIGHT
    sheet.image.paste(_background().crop((0, below, WIDTH, HEIGHT)), (0, below))
    shade = Image.new("RGBA", (WIDTH, VIDEO_HEIGHT), (0, 0, 0, 0))
    ink = ImageDraw.Draw(shade)
    for y in range(480, VIDEO_HEIGHT):
        ink.line((0, y, WIDTH, y), fill=(4, 24, 26, int(240 * min(1, (y - 480) / 440))))
    sheet.image.alpha_composite(shade, (0, VIDEO_TOP))
    sheet.brand(118)
    place = f"{plan.place}  \u00b7  {plan.topic}"
    sheet.line(LEFT, 190, place, _fitted(place, SAFE_RIGHT - LEFT), "white", "lm")
    stamp, size = plan.decision.stamp.upper(), 48
    while _font(size, 800).getlength(stamp) + 2 * round(size * 0.6) > SAFE_RIGHT - LEFT:
        size -= 1
    sheet.pill(LEFT, 268 - round(size * 1.55) // 2, stamp, size, DARK, MINT if plan.decision.date else PALE)  # fmt: skip
    sheet.pill(LEFT, VIDEO_TOP + 30, clip.label, 44, *SIDES[clip.side])
    spoken = f"{clip.who}  \u00b7  Real audio, {_day(clip.day or plan.date)}"
    sheet.line(LEFT, 1478, spoken, _fitted(spoken, SAFE_RIGHT - LEFT), "#a7f3e6")
    return sheet.image


def draw_hook(hook: tuple[str, ...]) -> Image.Image:
    sheet = Sheet()
    y = CAPTION_MIDDLE - 84 - 104 * len(hook)
    for i, line in enumerate(hook):
        size = 86
        while (
            _font(size, 900).getlength(line.upper()) > SAFE_RIGHT - LEFT - 44
            and size > 40
        ):
            size -= 2
        font = _font(size, 900)
        sheet.draw.rectangle(
            (LEFT, y, LEFT + font.getlength(line.upper()) + 44, y + 102), fill=DARK
        )
        last = i == len(hook) - 1 and i > 0
        sheet.line(
            LEFT + 22, y + 51, line.upper(), font, MINT if last else "white", "lm"
        )
        y += 104
    return sheet.image


def word_times(line: Line) -> tuple[float, ...]:
    """The second each word is said. Without ``at``, the caption's words share its time by their length, as on the site."""
    if line.at:
        return line.at
    words = line.words.split()
    each = (line.end - line.start) / sum(len(w) + 2 for w in words)
    return tuple(
        line.start + each * sum(len(w) + 2 for w in words[:k])
        for k in range(len(words))
    )


def phrases(clip: Clip) -> list[Phrase]:
    """A clip's words a few at a time. A phrase never runs over two captions, and ends where a sentence does."""
    runs: list[list[tuple[str, float]]] = []
    ends: list[float] = []
    for line in clip.captions:
        runs.append([])
        ends.append(line.end)
        for word, at in zip(line.words.split(), word_times(line), strict=True):
            run = runs[-1]
            letters = len(" ".join([*(w for w, _ in run), word]))
            if run and (len(run) == PHRASE_WORDS or letters > PHRASE_LETTERS or run[-1][0][-1] in ".?!"):  # fmt: skip
                ends[-1] = at
                runs.append([])
                ends.append(line.end)
            runs[-1].append((word, at))
    found = []
    for k, (run, end) in enumerate(zip(runs, ends, strict=True)):
        # up until the next words, unless there is a pause
        until = runs[k + 1][0][1] if k + 1 < len(runs) else clip.end
        end = until if until - end <= WORDS_STAY else end + WORDS_STAY
        found.append(
            Phrase(
                tuple(w for w, _ in run),
                tuple(max(0.0, at - clip.start) for _, at in run),
                end - clip.start,
            )
        )
    return found


def draw_words(phrase: Phrase, lit: int) -> Image.Image:
    """One line of large words, the one being said in yellow."""
    sheet = Sheet()
    size = 96
    while True:
        font, gap = _font(size, 900), size * 0.24
        wide = [font.getlength(w) for w in phrase.words]
        across = sum(wide) + gap * (len(wide) - 1)
        if across <= SAFE_RIGHT - LEFT - 20 or size <= 40:
            break
        size -= 2
    x = (LEFT + SAFE_RIGHT - across) / 2
    for k, (word, width) in enumerate(zip(phrase.words, wide, strict=True)):
        sheet.line(x, CAPTION_MIDDLE, word, font, LIT if k == lit else "white", "lm", stroke_width=9, stroke_fill="black")  # fmt: skip
        x += width + gap
    return sheet.image


def _card(sheet: Sheet, top: int, height: int, side: str, said: Said, most: int) -> None:
    """One side: the label, why, what someone said and who."""
    sheet.draw.rounded_rectangle(
        (LEFT, top, SAFE_RIGHT, top + height), 28, fill="white"
    )
    inner, right = LEFT + 36, SAFE_RIGHT - 36
    sheet.pill(inner, top + 26, said.label, 40, *SIDES[side])
    if said.count:
        sheet.line(right, top + 57, said.count, _font(36, 600), "#57534e", "rm")
    y = sheet.text(top + 98, said.reason, _font(44, 800), "#1c1917", 52, inner, right, most=1)  # fmt: skip
    quote = f"\u201c{said.quote}\u201d"
    sheet.text(y + 6, quote, _font(38, 500), "#44403c", 47, inner, right, most=most)
    one_line = _font(32, 700).getlength(said.who) <= right - inner
    sheet.text(top + height - (58 if one_line else 80), said.who, _font(32, 700), TEAL, 36, inner, right, most=2)  # fmt: skip


def _outcome(sheet: Sheet, top: int, bottom: int, decided: Decision) -> None:
    """How it ended, the largest type on the screen."""
    left, right = LEFT + 36, SAFE_RIGHT - 36
    sheet.draw.rounded_rectangle((LEFT, top, SAFE_RIGHT, bottom), 28, fill=MINT if decided.date else PALE)  # fmt: skip
    size = 84
    while _font(size, 900).getlength(decided.outcome.upper()) > right - left:
        size -= 1
    sheet.line(left, top + 66, decided.outcome.upper(), _font(size, 900), DARK, "lm")
    y = top + 120
    if decided.date:
        sheet.line(left, y, f"Decided {_day(decided.date)}", _font(44, 800), DARK)
        y += 58
    sheet.text(y, decided.result, _font(36, 600), DARK, 43, left, right, most=3)


def _heading(plan: SidesPlan, title: str, note: str) -> Sheet:
    sheet = Sheet(solid=True)
    sheet.brand(190)
    sheet.line(LEFT, 262, plan.topic.upper(), _font(38, 800), MINT)
    sheet.line(LEFT, 310, title, _font(80, 800, True), "white")
    sheet.line(LEFT, 428, note, _font(38, 600), PALE)
    return sheet


def draw_slide(plan: SidesPlan, part: Slide) -> Image.Image:
    sheet = _heading(plan, part.title, part.note)
    if part is plan.local:  # the place's slide gives the room to the outcome
        _card(sheet, 486, 345, "for", part.for_, most=2)
        _card(sheet, 847, 345, "against", part.against, most=2)
        _outcome(sheet, 1212, SAFE_BOTTOM - 4, plan.decision)
    else:
        _card(sheet, 500, 385, "for", part.for_, most=3)
        _card(sheet, 903, 385, "against", part.against, most=3)
        sheet.text(1340, part.foot, _font(36, 600), PALE, 46, centred=True, most=3)
    return sheet.image


def draw_next(plan: SidesPlan, side: str) -> Image.Image:
    """The end of one side's Reel: the other side in its own words, how it ended, and where to watch."""
    other = "against" if side == "for" else "for"
    said = plan.local.for_ if other == "for" else plan.local.against
    sheet = _heading(plan, "Now the other side", f"{plan.place}  \u00b7  Next: hear them in full")  # fmt: skip
    _card(sheet, 486, 345, other, said, most=2)
    _outcome(sheet, 851, 1171, plan.decision)
    middle = (LEFT + SAFE_RIGHT) / 2
    sheet.draw.rounded_rectangle((middle - 290, 1203, middle + 290, 1297), 47, fill="white")  # fmt: skip
    sheet.line(middle, 1250, "communityone.com", _font(52, 800), "#115e59", "mm")
    small = _font(30, 500)
    rows = len(base.wrap(NEUTRAL_LINE, small, SAFE_RIGHT - LEFT))
    sheet.text(SAFE_BOTTOM - rows * 38 - 8, NEUTRAL_LINE, small, "#c3dcd9", 38, centred=True)  # fmt: skip
    return sheet.image


def draw_closing(plan: SidesPlan) -> Image.Image:
    sheet = Sheet(solid=True)
    left, right, middle = WIDTH - SAFE_RIGHT, SAFE_RIGHT, WIDTH / 2
    sheet.ring(middle, 330, 88)
    sheet.line(
        middle, 446, "CommunityOne Navigator", _font(60, 700, True), "white", "ma"
    )
    y = sheet.text(
        590,
        plan.question,
        _font(78, 800, True),
        "white",
        96,
        left,
        right,
        centred=True,
        most=4,
    )
    y = sheet.text(
        y + 26,
        "Watch and search public meetings near you, free.",
        _font(44, 500),
        PALE,
        56,
        left,
        right,
        centred=True,
    )
    sheet.draw.rounded_rectangle(
        (middle - 310, y + 28, middle + 310, y + 134), 53, fill="white"
    )
    sheet.line(middle, y + 81, "communityone.com", _font(56, 800), "#115e59", "mm")
    small = _font(30, 500)
    rows = len(base.wrap(NEUTRAL_LINE, small, right - left))
    top = SAFE_BOTTOM - rows * 38 - 8
    if y + 150 > top:
        raise PlanError(
            "The closing slide runs into the neutral line; shorten the question"
        )
    sheet.text(top, NEUTRAL_LINE, small, "#c3dcd9", 38, left, right, centred=True)
    return sheet.image


def draw_all(plan: SidesPlan, side: str | None = None) -> dict[str, Image.Image]:
    """Every still the Reel uses. Copy that doesn't fit is refused here, before anything is downloaded."""
    if side:
        part = plan.full[side]
        stills = {"hook": draw_hook(part.hook), "next": draw_next(plan, side)}
    else:
        stills = {"hook": draw_hook(plan.hook), "local": draw_slide(plan, plan.local), "national": draw_slide(plan, plan.national), "closing": draw_closing(plan)}  # fmt: skip
    for i, clip in enumerate([plan.full[side].clip] if side else plan.clips):
        stills[f"frame{i}"] = draw_frame(plan, clip)
        for k, phrase in enumerate(phrases(clip)):
            for lit in range(len(phrase.words)):
                stills[f"words{i}-{k}-{lit}"] = draw_words(phrase, lit)
    return stills


# --- video -----------------------------------------------------------------------------------------------------------


def _save(url: str, out: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as answer, out.open("wb") as f:
        shutil.copyfileobj(answer, f)


def _refuse_short(file: Path, clip: Clip) -> None:
    """A dropped download still plays: the Reel would go on with a still picture and no sound, and the words running."""
    ends = []
    for stream in ("v:0", "a:0"):
        seen = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(file)],
            capture_output=True, text=True, check=False,
        ).stdout  # fmt: skip
        ends.append(max((float(n) for n in re.findall(r"^-?\d+\.\d+", seen, re.MULTILINE)), default=0.0))  # fmt: skip
    if min(ends) < clip.seconds - 0.4:
        raise RuntimeError(
            f"Only {min(ends):.1f} of {clip.seconds:.1f} seconds arrived from {clip.source}. Fetch it again."
        )


def fetch_clip(clip: Clip, folder: Path) -> Path:
    """Only the clip's seconds, once. Any refusal (a 401, a 403, a 429, a bot check) stops here and isn't retried."""
    name = re.sub(
        r"\W+", "-", urlsplit(clip.source).path.rsplit("/", 1)[-1] or clip.source
    ).strip("-")
    out = folder / f"{name}-{clip.start:g}-{clip.end:g}.mp4"
    if out.exists() and out.stat().st_size:
        return out
    folder.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part.mp4")
    if _ARCHIVE.match(clip.source):
        # archive.org cuts an MP4 itself: opening a whole meeting part-way is slow and often dropped
        _save(f"{clip.source}?start={clip.start:g}&end={clip.end:g}", part)
    elif _FILE.match(clip.source):
        base._run(["ffmpeg", "-v", "error", "-y", "-user_agent", USER_AGENT, "-ss", f"{clip.start:g}", "-t", f"{clip.seconds:g}",
                   "-i", clip.source, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", str(part)])  # fmt: skip
    else:
        with youtube_lock(wait_seconds=base.LOCK_WAIT_SECONDS):
            require_vpn()
            try:
                base._run(
                    [
                        sys.executable, "-m", "yt_dlp", "--no-progress", "--retries", "0", "--extractor-retries", "0",
                        "--fragment-retries", "0", "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080]",
                        "--merge-output-format", "mp4", "--download-sections", f"*{clip.start:.2f}-{clip.end:.2f}",
                        "--force-keyframes-at-cuts", "-o", str(part), f"https://www.youtube.com/watch?v={clip.source}",
                    ]
                )  # fmt: skip
            except RuntimeError as error:
                if not is_block_error(str(error)):
                    raise
                note_youtube_refusal(str(error))
                raise RuntimeError(
                    f"YouTube refused the download, so stop and don't retry now.\n{error}"
                ) from error
    _refuse_short(part, clip)
    part.replace(out)
    return out


_ENCODE = [
    "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high", "-r", str(FPS), "-video_track_timescale", "15360",
    "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
]  # fmt: skip


def words_track(clip: Clip, i: int, stills: dict[str, Path], blank: Path) -> str:
    """The list ffmpeg plays the word pictures from: each one from its word until the next, with nothing in the pauses."""
    shown: list[tuple[float, Path]] = [(0.0, blank)]
    for k, phrase in enumerate(phrases(clip)):
        shown += [(at, stills[f"words{i}-{k}-{lit}"]) for lit, at in enumerate(phrase.at)]  # fmt: skip
        shown.append((phrase.end, blank))
    rows = ["ffconcat version 1.0"]
    for (at, picture), until in zip(shown, [*(a for a, _ in shown[1:]), clip.seconds + 1], strict=True):  # fmt: skip
        if until - at > 0.001:
            rows += [f"file '{picture}'", f"duration {until - at:.3f}"]
    return "\n".join([*rows, f"file '{blank}'"])


def _clip_part(
    clip: Clip, recording: Path, stills: dict[str, Path], i: int, out: Path, preset: str
) -> None:
    length = clip.seconds
    command = ["ffmpeg", "-v", "error", "-y", "-t", f"{length:g}", "-i", str(recording)]
    command += ["-loop", "1", "-framerate", str(FPS), "-i", str(stills[f"frame{i}"])]
    chain = (
        f"color=c=0x04181a:s={WIDTH}x{HEIGHT}:r={FPS}:d={length}[back];"
        f"[0:v]crop='min(iw,ih/{clip.zoom:g}*4/5)':'ih/{clip.zoom:g}':'(iw-ow)*{clip.left:g}':'(ih-oh)*{clip.top:g}',scale={WIDTH}:{VIDEO_HEIGHT}:flags=lanczos,setsar=1,fps={FPS},"
        f"tpad=stop_mode=clone:stop_duration=1[video];[back][video]overlay=0:{VIDEO_TOP}[a];[a][1:v]overlay=0:0[c0]"
    )
    words, blank = out.with_suffix(".words.txt"), out.with_name("blank.png")
    Sheet().image.crop(WORDS_STRIP).save(blank)
    words.write_text(words_track(clip, i, stills, blank), encoding="utf-8")
    command += ["-f", "concat", "-safe", "0", "-i", str(words)]
    chain += f";[2:v]fps={FPS},format=rgba[words];[c0][words]overlay=0:{WORDS_STRIP[1]}:eof_action=pass[c1]"
    last = "c1"
    if i == 0:
        command += [
            "-loop",
            "1",
            "-framerate",
            str(FPS),
            "-t",
            str(HOOK_SECONDS),
            "-i",
            str(stills["hook"]),
        ]
        chain += f";[3:v]format=rgba,fade=t=out:st={HOOK_SECONDS - 0.4:g}:d=0.4:alpha=1[hook];[{last}][hook]overlay=eof_action=pass[h]"
        last = "h"
    chain += (
        f";[{last}]trim=0:{length},setpts=PTS-STARTPTS,format=yuv420p[v];[0:a]{base._normalized(recording, 0, length)},aresample=48000,"
        f"aformat=channel_layouts=stereo,afade=t=in:d=0.06,afade=t=out:st={max(0, length - 0.12):g}:d=0.12,apad=whole_dur={length}[s]"
    )
    base._run(
        [
            *command,
            "-filter_complex",
            chain,
            "-map",
            "[v]",
            "-map",
            "[s]",
            "-t",
            f"{length:g}",
            "-preset",
            preset,
            *_ENCODE,
            str(out),
        ]
    )


def render(
    plan: SidesPlan,
    recordings: list[Path],
    music: Path | None,
    output: Path,
    preset: str = "veryfast",
    side: str | None = None,
) -> Path:
    """``recordings`` holds one file for each clip, already cut to the clip's seconds. ``side`` makes that side's own Reel."""
    clips = (plan.full[side].clip,) if side else plan.clips
    slides = (("next", NEXT_SECONDS),) if side else (("local", SLIDE_SECONDS), ("national", SLIDE_SECONDS), ("closing", CLOSING_SECONDS))  # fmt: skip
    clip_seconds = round(sum(c.seconds for c in clips), 3)
    seconds_in_all = round(clip_seconds + sum(s for _, s in slides), 3)
    with tempfile.TemporaryDirectory() as tmp:
        folder, stills = Path(tmp), {}
        for name, image in draw_all(plan, side).items():
            stills[name] = folder / f"{name}.png"
            # the word pictures change many times a second, so only their own strip of the screen is drawn
            (image.crop(WORDS_STRIP) if name.startswith("words") else image).save(stills[name])  # fmt: skip
        parts = []
        for i, (clip, recording) in enumerate(zip(clips, recordings, strict=True)):
            parts.append(folder / f"part{i}.mp4")
            _clip_part(clip, recording, stills, i, parts[-1], preset)
        for name, seconds in slides:
            parts.append(folder / f"{name}.mp4")
            base._run(
                ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(stills[name]), "-f", "lavfi",
                 "-i", "anullsrc=r=48000:cl=stereo", "-vf", "fade=t=in:d=0.35,format=yuv420p,setsar=1", "-t", f"{seconds:g}",
                 "-preset", preset, *_ENCODE, str(parts[-1])]
            )  # fmt: skip
        listing = folder / "parts.txt"
        listing.write_text("\n".join(f"file '{p}'" for p in parts), encoding="utf-8")
        command = [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(listing),
        ]
        if music:
            begin = max(0.0, clip_seconds - MUSIC_LEAD)
            length = seconds_in_all - begin
            gain = MUSIC_LUFS - float(base._loudness(music, 0, length)["input_i"])
            bed = (
                f"[1:a]atrim=0:{length:g},volume={gain:.2f}dB,aresample=48000,aformat=channel_layouts=stereo,"
                f"afade=t=in:d=1.6,afade=t=out:st={length - 2:g}:d=2,adelay={round(begin * 1000)}:all=1[bed];"
                "[0:a][bed]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84:level=0[s]"
            )
            command += [
                "-stream_loop",
                "-1",
                "-i",
                str(music),
                "-filter_complex",
                bed,
                "-map",
                "0:v",
                "-map",
                "[s]",
            ]
        output.parent.mkdir(parents=True, exist_ok=True)
        base._run(
            [
                *command,
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                "-t",
                f"{seconds_in_all:g}",
                "-movflags",
                "+faststart",
                str(output),
            ]
        )
    return output


def run(
    action: str,
    plan: SidesPlan,
    music: Path | None,
    output: Path | None,
    side: str | None = None,
) -> Path | None:
    if side and not plan.full:
        raise PlanError(f"{plan.slug} has no full statements; add a full section to its plan")  # fmt: skip
    for part in (None, *plan.full) if action == "check" else (side,):
        draw_all(plan, part)
    refuse_missing_quotes(plan)
    if action == "check":
        print(describe(plan))
        return None
    folder = base.OUTPUT / plan.slug
    if action == "fetch":
        for clip in plan.every_clip:
            fetch_clip(clip, folder)
        return folder
    clips = (plan.full[side].clip,) if side else plan.clips
    recordings = [fetch_clip(clip, folder) for clip in clips]
    name = f"{plan.slug}-{side}" if side else plan.slug
    return render(plan, recordings, music, output or folder / f"{name}.mp4", side=side)


__all__ = [
    "SidesPlan",
    "check_plan",
    "describe",
    "find_plan",
    "parse_plan",
    "render",
    "run",
]
