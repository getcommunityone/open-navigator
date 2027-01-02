"""Make a short vertical Reel (1080x1920, 30 fps) from one public meeting recording.

Three cards: a text card, a clip with the real chamber audio, and a closing text card. There is no AI voice. Every word on
the cards comes from the meeting's plan, a YAML file in ``reel_plans/`` that a person writes and checks against the public
record. Nothing here writes copy or guesses a fact.

A plan is either a ``recap`` (the vote has happened, so card 3 shows it) or a ``preview`` (it hasn't, so there is no vote).

    python -m ingestion.meetings.reel_export check  PLAN                      # check the plan and print the cut
    python -m ingestion.meetings.reel_export fetch  PLAN                      # download the recording
    python -m ingestion.meetings.reel_export render PLAN --music bed.mp3      # write the MP4
    python -m ingestion.meetings.reel_export render PLAN --no-music           # text cards are silent

PLAN is a path or the video id of a plan in ``reel_plans/``. A plan in ``reel_plans/sides/`` (``style: sides``, named by its file)
makes the two-sided Reel instead: see ``ingestion.meetings.reel_sides``. Recordings and exports go to
``data/cache/meeting_reels/<video_id>/``, which git ignores.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any

import yaml
from llm.typesafe.screen_reel_minutes import _dbt_rule
from loguru import logger
from PIL import Image, ImageDraw, ImageFont
from scrapers.youtube.continuous import youtube_lock
from scrapers.youtube.download_meeting_audio import is_block_error
from scrapers.youtube.vpn_guard import (
    VpnRequiredError,
    exit_if_vpn_off,
    note_youtube_refusal,
    require_vpn,
)

WIDTH, HEIGHT, FPS = 1080, 1920, 30
# Reels and Shorts draw their own buttons over the bottom 20% and the right 15%
SAFE_RIGHT, SAFE_BOTTOM = int(WIDTH * 0.85), int(HEIGHT * 0.80)
LEFT, TOP = 64, 240
CLIP_WIDTH = SAFE_RIGHT - LEFT
CLIP_HEIGHT = CLIP_WIDTH * 9 // 16 // 2 * 2
CLIP_TOP = 400
NEUTRAL_SIZE = 40

# Short on purpose: the opening card is on screen for three seconds at most
MAX_SECONDS, MAX_OPENING, MAX_CLOSING = 30.0, 3.0, 4.0
VOICE_LUFS = -14
# shares of the voice's loudness: about -28 LUFS on the text cards and -40 under the clip
MUSIC_ON_CARDS, MUSIC_UNDER_VOICE, DUCK_SECONDS = 0.2, 0.05, 0.5

REPO = Path(__file__).resolve().parents[5]
PLANS = Path(__file__).resolve().parent / "reel_plans"
OUTPUT = REPO / "data" / "cache" / "meeting_reels"
FONTS = Path("/usr/share/fonts/truetype/dejavu")

BACKGROUND, WHITE, SOFT, TEAL = "#0f1716", "#ffffff", "#c9d6d3", "#5eead4"
PANEL = "#17302d"

# NEUTRAL_LINE in web_app/src/utils/neutralLine.ts, word for word (a test checks). Every closing card shows it.
NEUTRAL_LINE = (
    "For information and research only. CommunityOne is a nonprofit and takes no position on legislation, "
    "ballot measures, candidates, parties or religion."
)

# How long to wait for another YouTube download on this machine to finish
LOCK_WAIT_SECONDS = 300

# Words that take a side, ask for a side, or claim to know what viewers were doing. A plan that uses one is refused. This
# is a backstop: it can't catch every loaded phrase, so a person still reads the copy.
LOADED = re.compile(
    r"\b(red flags?|sneak\w*|slipped through|quietly|secret|secretly|scandal\w*|outrag\w*|shocking|controversial"
    r"|slam(s|med|ming)?|rammed|rubber[- ]stamp\w*|they didn't tell you|didn't want you to|at work(?! session)"
    r"|while you were|hat(e|es|ed|ing)|lov(es?|ed|ing)(?! (county|field))|(?<!fire )fight(s|ing)?|fought|furious"
    r"|backlash|saying no|being stopped|america (wants|opposes)"
    r"|(say|vote) (yes|no)|(tell|urge) (the |your )?((city|town|county|village) )?(council|commission|board|mayor)"
    r"|(please|must|should|let's|help|we) (support|oppose))\b"
    r"|(^|[.!?:;·] ?)(support|oppose)\b",
    re.IGNORECASE,
)
# An outcome or a tally, which a preview can't show. "If the council approves it" is not one.
OUTCOME = re.compile(
    r"\b(approve[sd]|adopt(s|ed)|pass(es|ed)|denie[sd]|reject(s|ed)|tabled|fail(s|ed)|defeated|carrie[sd]|voted"
    r"|unanimous(ly)?|\d+ (yes|no|ayes?|nays?)|\d+ ?[-–] ?0|vote of \d+|\d+ ?(-|–|to) ?\d+ vote)\b"
    r"|^\d+ ?[-–] ?\d+$",
    re.IGNORECASE,
)
_NOT_YET = re.compile(r"\b(if|whether)\b", re.IGNORECASE)
# What the Reels page leaves out (web_docs/docs/development/reels-design.md), by the same dbt rules
SPOKEN_RULES = {
    "decision_clip_youth_pattern": "a child or young person",
    "reel_young_age_pattern": "an age under 18",
    "reel_unsafe_speech_pattern": "unsafe or strong language",
    "reel_home_words_pattern": "a home address",
    "reel_name_and_address_pattern": "a name and a street address",
    "reel_spoken_address_pattern": "a street address",
    "reel_own_story_pattern": "a speaker's own health, housing or arrest story",
    "first_person_status_regex": "a speaker's own health, housing or immigration story",
}
_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


class PlanError(ValueError):
    """The plan is missing something, or breaks one of the rules above."""


@dataclass(frozen=True)
class Caption:
    start: float
    end: float
    speaker: str
    words: str


@dataclass(frozen=True)
class Plan:
    video_id: str
    kind: str
    place: str
    meeting: str
    opening: dict[str, Any]
    clip_start: float
    clip_end: float
    captions: tuple[Caption, ...]
    receipt: tuple[str, ...]
    closing: dict[str, Any]
    sources: tuple[str, ...]

    @property
    def clip_seconds(self) -> float:
        return round(self.clip_end - self.clip_start, 3)

    @property
    def seconds(self) -> float:
        return round(
            self.opening["seconds"] + self.clip_seconds + self.closing["seconds"], 3
        )


def find_plan(name: str) -> Path:
    path = Path(name)
    return path if path.suffix else PLANS / f"{name}.yaml"


def load_plan(path: Path) -> Plan:
    return parse_plan(yaml.safe_load(path.read_text(encoding="utf-8")))


def parse_plan(raw: dict[str, Any]) -> Plan:
    try:
        clip = raw["clip"]
        plan = Plan(
            video_id=str(raw["video_id"]),
            kind=raw["kind"],
            place=raw["place"],
            meeting=raw["meeting"],
            opening=raw["opening"],
            clip_start=float(clip["start"]),
            clip_end=float(clip["end"]),
            captions=tuple(Caption(**c) for c in clip["captions"]),
            receipt=tuple(clip["receipt"]),
            closing=raw["closing"],
            sources=tuple(raw["sources"]),
        )
        check_plan(plan)
    except (KeyError, TypeError) as error:
        raise PlanError(f"The plan is missing or misspells a field: {error}") from error
    return plan


def check_plan(plan: Plan) -> None:
    if not _VIDEO_ID.match(plan.video_id):
        raise PlanError(f"Not a YouTube video id: {plan.video_id!r}")
    if plan.kind not in ("recap", "preview"):
        raise PlanError("kind must be 'recap' or 'preview'")
    if plan.kind == "recap" and not plan.closing.get("result"):
        raise PlanError("A recap needs closing.result, the recorded outcome")
    if plan.kind == "preview" and plan.closing.get("result"):
        raise PlanError("A preview can't show a result: the vote hasn't happened")
    closing_lines(plan)
    if not plan.sources:
        raise PlanError("List the public records the copy was checked against")
    for name, seconds, most in (
        ("opening card", plan.opening["seconds"], MAX_OPENING),
        ("closing card", plan.closing["seconds"], MAX_CLOSING),
        ("Reel", plan.seconds, MAX_SECONDS),
    ):
        if not 0 < seconds <= most:
            raise PlanError(f"The {name} is {seconds:g}s; the most is {most:g}s")
    previous = plan.clip_start
    for caption in plan.captions:
        if caption.start < previous or not caption.start < caption.end <= plan.clip_end:
            raise PlanError(
                f"Caption out of order or outside the clip: {caption.words!r}"
            )
        previous = caption.end
    # what a speaker said is quoted as said; only our own words are held to this
    ours = [plan.opening["headline"], *plan.opening.get("lines", []), *plan.receipt]
    ours += [plan.closing.get("result") or "", *closing_lines(plan, date.min)]
    labels = [plan.place, plan.meeting, *(c.speaker for c in plan.captions)]
    for text in map(_plain, [*ours, *labels]):
        found = LOADED.search(text)
        if found:
            raise PlanError(f"Loaded or assumed wording {found[0]!r} in {text!r}")
    if plan.kind == "preview":
        for text in map(_plain, [plan.meeting, *ours]):
            if OUTCOME.search(text) and not _NOT_YET.search(text):
                raise PlanError(
                    f"A preview can't show a result: the vote hasn't happened. See {text!r}"
                )
    if _reels_rule("decision_clip_school_name_pattern").search(
        _plain(f"{plan.place} {plan.meeting}")
    ):
        raise PlanError("School meetings are left out: a student may be on video")
    said = [c.words for c in plan.captions]
    # an address can run over two captions or two lines, so they are read together as well
    for text in map(_plain, [*ours, *labels, *said, " ".join(ours), " ".join(said)]):
        for rule, what in SPOKEN_RULES.items():
            if _reels_rule(rule).search(text):
                # the words themselves are not repeated: they may be a private address
                raise PlanError(
                    f"The plan has {what}. The recording can't be redacted, so leave this clip out"
                )


def _plain(text: str) -> str:
    """Single spaces and straight apostrophes, as the rules expect."""
    return " ".join(text.replace("\u2019", "'").split())


@cache
def _reels_rule(name: str) -> re.Pattern[str]:
    """One of the Reels page's own dbt patterns, so an export leaves out what the page leaves out."""
    pattern = _dbt_rule(name).replace("%%", "%").strip()[1:-1].replace("''", "'")
    for postgres, python in ((r"\m", r"\b(?=\w)"), (r"\M", r"\b(?<=\w)"), (r"\y", r"\b")):  # fmt: skip
        pattern = pattern.replace(postgres, python)
    # this one needs the capitals of a name
    minds_case = name == "reel_name_and_address_pattern"
    return re.compile(pattern, 0 if minds_case else re.IGNORECASE)


def closing_lines(plan: Plan, today: date | None = None) -> list[str]:
    """The closing card's lines. The next meeting is left off once its date has passed."""
    lines = list(plan.closing.get("lines", []))
    if any("next meeting" in line.lower() for line in lines):
        raise PlanError("Put the next meeting in closing.next_meeting, with its date")
    coming = plan.closing.get("next_meeting")
    if coming and (today or date.today()) <= coming["date"]:
        lines.insert(0, coming["line"])
    return lines


def describe(plan: Plan) -> str:
    rows = [
        f"{plan.kind} of {plan.meeting}, {plan.seconds:.1f}s",
        f"Card 1 ({plan.opening['seconds']}s): {plan.opening['headline']}",
    ]
    rows += [f"    {line}" for line in plan.opening.get("lines", [])]
    rows.append(
        f"Card 2 ({plan.clip_seconds}s): video {plan.clip_start} to {plan.clip_end}"
    )
    rows += [
        f"    {c.start:.1f}-{c.end:.1f} {c.speaker}: {c.words}" for c in plan.captions
    ]
    rows += [f"    receipt: {line}" for line in plan.receipt]
    rows.append(
        f"Card 3 ({plan.closing['seconds']}s): {plan.closing.get('result') or ''}"
    )
    rows += [f"    {line}" for line in closing_lines(plan)]
    rows.append(f"    {NEUTRAL_LINE}")
    rows += [f"Source: {source}" for source in plan.sources]
    return "\n".join(rows)


# --- drawing ---------------------------------------------------------------------------------------------------------


def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(
        str(FONTS / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size
    )


def wrap(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    lines: list[str] = []
    for word in text.split():
        joined = f"{lines[-1]} {word}" if lines else word
        if lines and font.getlength(joined) <= width:
            lines[-1] = joined
        elif font.getlength(word) > width:
            raise PlanError(f"{word!r} is too wide for the safe area")
        else:
            lines.append(word)
    return lines


class Card:
    """A transparent or solid frame that refuses to put text under the app's own buttons."""

    def __init__(self, background: str | None = None) -> None:
        self.image = Image.new("RGBA", (WIDTH, HEIGHT), background or (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.image)

    def text(
        self,
        y: int,
        text: str,
        size: int,
        color: str = WHITE,
        bold: bool = True,
        x: int = LEFT,
        right: int = SAFE_RIGHT,
    ) -> int:
        """Draw wrapped text from ``y`` down and return the y below it."""
        font = _font(size, bold)
        for line in wrap(text, font, right - x):
            bottom = self.draw.textbbox((x, y), line, font=font)[3]
            if bottom > SAFE_BOTTOM:
                raise PlanError(
                    f"{text!r} runs into the bottom fifth of the screen; shorten the copy"
                )
            self.draw.text((x, y), line, font=font, fill=color)
            y += round(size * 1.28)
        return y


def draw_opening(plan: Plan) -> Image.Image:
    card = Card(BACKGROUND)
    y = card.text(TOP, plan.place, 38, TEAL)
    y = card.text(y + 60, plan.opening["headline"], 84)
    y += 50
    for line in plan.opening.get("lines", []):
        y = card.text(y + 14, line, 46, SOFT, bold=False)
    return card.image


def draw_closing(plan: Plan) -> Image.Image:
    card = Card(BACKGROUND)
    y = card.text(TOP, plan.place, 38, TEAL)
    if plan.closing.get("result"):
        y = card.text(y + 60, plan.closing["result"], 108)
    y += 30
    for line in closing_lines(plan):
        y = card.text(y + 28, line, 44, SOFT, bold=False)
    font = _font(NEUTRAL_SIZE, bold=False)
    rows = len(wrap(NEUTRAL_LINE, font, SAFE_RIGHT - LEFT))
    top = SAFE_BOTTOM - rows * round(NEUTRAL_SIZE * 1.28) - 10
    if y + 28 > top:
        raise PlanError("The closing card runs into the neutral line; shorten the copy")
    card.text(top, NEUTRAL_LINE, NEUTRAL_SIZE, WHITE, bold=False)
    return card.image


def draw_clip_frame(plan: Plan) -> Image.Image:
    card = Card(BACKGROUND)
    card.text(TOP, plan.place, 38, TEAL)
    card.text(TOP + 62, plan.meeting, 34, SOFT, bold=False)
    top = 1230
    inner = LEFT + 28
    trial = Card()
    y = top + 26
    for line in plan.receipt:
        y = trial.text(y, line, 34, x=inner, right=SAFE_RIGHT - 28) + 8
    if y + 18 > SAFE_BOTTOM:
        raise PlanError("The receipt strip runs into the bottom fifth of the screen")
    card.draw.rounded_rectangle((LEFT, top, SAFE_RIGHT, y + 18), 24, fill=PANEL)
    card.image.alpha_composite(trial.image)
    return card.image


def draw_caption(caption: Caption) -> Image.Image:
    card = Card()
    y = CLIP_TOP + CLIP_HEIGHT + 36
    y = card.text(y, caption.speaker, 34, TEAL)
    if card.text(y + 8, caption.words, 50) > 1220:
        raise PlanError(f"Caption is too long, split it: {caption.words!r}")
    return card.image


def draw_cards(plan: Plan) -> list[tuple[str, Image.Image]]:
    """Every still of the Reel, in the order ``render`` uses them. Copy that doesn't fit is refused here."""
    return [
        ("opening", draw_opening(plan)),
        ("frame", draw_clip_frame(plan)),
        ("closing", draw_closing(plan)),
        *((f"caption{i}", draw_caption(c)) for i, c in enumerate(plan.captions)),
    ]


# --- audio and video -------------------------------------------------------------------------------------------------


def _run(command: list[str]) -> str:
    done = subprocess.run(
        command, check=False, capture_output=True, text=True, stdin=subprocess.DEVNULL
    )
    if done.returncode:
        raise RuntimeError(f"{command[0]} failed:\n{done.stderr[-2000:]}")
    return done.stderr


def _loudness(path: Path, start: float, seconds: float) -> dict[str, str]:
    log = _run(
        [
            "ffmpeg", "-hide_banner", "-ss", str(start), "-t", str(seconds), "-i", str(path), "-vn",
            "-af", f"loudnorm=I={VOICE_LUFS}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-",
        ]
    )  # fmt: skip
    return json.loads(log[log.rindex("{") : log.rindex("}") + 1])


def _normalized(path: Path, start: float, seconds: float) -> str:
    m = _loudness(path, start, seconds)
    return (
        f"loudnorm=I={VOICE_LUFS}:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
        f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}"
    )


def music_volume(clip_from: float, clip_to: float) -> str:
    """ffmpeg volume expression: quiet on the text cards, barely there under the clip, half a second between the two."""
    down = f"clip((t-{clip_from - DUCK_SECONDS:g})/{DUCK_SECONDS:g},0,1)"
    up = f"clip((t-{clip_to:g})/{DUCK_SECONDS:g},0,1)"
    return f"{MUSIC_ON_CARDS}-{MUSIC_ON_CARDS - MUSIC_UNDER_VOICE:g}*({down}-{up})"


def render(
    plan: Plan,
    recording: Path,
    music: Path | None,
    output: Path,
    preset: str = "medium",
) -> Path:
    first, middle, last = (
        float(plan.opening["seconds"]),
        plan.clip_seconds,
        float(plan.closing["seconds"]),
    )
    with tempfile.TemporaryDirectory() as folder:
        stills = draw_cards(plan)
        command = ["ffmpeg", "-y", "-hide_banner"]
        for name, image in stills:
            path = Path(folder) / f"{name}.png"
            image.save(path)
            # a caption is read once and held by the overlay; decoding it for every frame made a render take minutes
            if not name.startswith("caption"):
                command += ["-loop", "1", "-framerate", str(FPS)]
            command += ["-i", str(path)]
        clip = len(stills)
        command += ["-ss", str(plan.clip_start), "-t", str(middle), "-i", str(recording)]  # fmt: skip

        filters = [
            (
                f"[{clip}:v]fps={FPS},scale={CLIP_WIDTH}:{CLIP_HEIGHT}:force_original_aspect_ratio=decrease,"
                f"pad={CLIP_WIDTH}:{CLIP_HEIGHT}:-1:-1,tpad=stop_mode=clone:stop_duration=1[clip]"
            ),
            f"[1:v][clip]overlay={LEFT}:{CLIP_TOP}[c0]",
        ]
        for i, caption in enumerate(plan.captions):
            begin, end = caption.start - plan.clip_start, caption.end - plan.clip_start
            filters.append(
                f"[c{i}][{3 + i}:v]overlay=enable='gte(t,{begin:.3f})*lt(t,{end:.3f})'[c{i + 1}]"
            )
        for source, seconds, label in (
            ("0:v", first, "a"),
            (f"c{len(plan.captions)}", middle, "b"),
            ("2:v", last, "c"),
        ):
            filters.append(
                f"[{source}]trim=duration={seconds},setpts=PTS-STARTPTS,format=yuv420p,setsar=1[{label}]"
            )
        filters.append("[a][b][c]concat=n=3:v=1:a=0[video]")
        delay = round(first * 1000)
        filters.append(
            f"[{clip}:a]{_normalized(recording, plan.clip_start, middle)},aresample=48000,"
            f"aformat=channel_layouts=stereo,afade=t=in:d=0.05,afade=t=out:st={middle - 0.1:g}:d=0.1,"
            f"adelay={delay}:all=1,apad=whole_dur={plan.seconds}[voice]"
        )
        if music:
            command += ["-stream_loop", "-1", "-i", str(music)]
            # one fixed gain: evening out the loudness as it plays would push quiet passages up
            gain = VOICE_LUFS - float(_loudness(music, 0, plan.seconds)["input_i"])
            filters.append(
                f"[{clip + 1}:a]volume={gain:.2f}dB,aresample=48000,aformat=channel_layouts=stereo,"
                f"atrim=duration={plan.seconds},volume='{music_volume(first, first + middle)}':eval=frame,"
                f"afade=t=in:d=0.3,afade=t=out:st={plan.seconds - 2:g}:d=2[bed]"
            )
            filters.append(
                "[voice][bed]amix=inputs=2:normalize=0,alimiter=limit=0.84:level=0[audio]"
            )
        else:
            filters.append("[voice]anull[audio]")
        output.parent.mkdir(parents=True, exist_ok=True)
        command += [
            "-filter_complex", ";".join(filters), "-map", "[video]", "-map", "[audio]", "-t", str(plan.seconds),
            "-r", str(FPS), "-c:v", "libx264", "-preset", preset, "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(output),
        ]  # fmt: skip
        _run(command)
    return output


def fetch(plan: Plan) -> Path:
    """Download the recording once, through the VPN guard and one YouTube download at a time.

    A 403, a 429, a sign-in page or a bot check stops here; it is never worked around.
    """
    path = OUTPUT / plan.video_id / "source.mp4"
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with youtube_lock(wait_seconds=LOCK_WAIT_SECONDS):
        require_vpn()
        try:
            _run(
                [
                    sys.executable, "-m", "yt_dlp", "--no-progress", "--retries", "0", "--extractor-retries", "0",
                    "--fragment-retries", "0", "--abort-on-unavailable-fragments", "-f",
                    "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080]", "--merge-output-format", "mp4",
                    "-o", str(path.with_suffix(".%(ext)s")), f"https://www.youtube.com/watch?v={plan.video_id}",
                ]
            )  # fmt: skip
        except RuntimeError as error:
            if not is_block_error(str(error)):
                raise
            note_youtube_refusal(str(error))
            raise RuntimeError(
                f"YouTube refused the download, so stop and don't retry now.\n{error}"
            ) from error
    return path


def _two_sided(args: argparse.Namespace) -> int | None:
    """Run a ``style: sides`` plan. None when the plan isn't one."""
    from ingestion.meetings import reel_sides

    path = reel_sides.find_plan(args.plan) or find_plan(args.plan)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if raw.get("style") != "sides":
        return None
    if args.recording:
        raise PlanError(
            "A two-sided plan names the recording of each clip; leave out --recording"
        )
    made = reel_sides.run(
        args.action,
        reel_sides.parse_plan(raw, path.stem),
        args.music,
        args.output,
        args.side,
    )
    if made:
        logger.info("Saved: {}", made)
    return 0


@exit_if_vpn_off
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("action", choices=("check", "fetch", "render"))
    parser.add_argument("plan", help="path to a plan, or the video id of one in reel_plans/")  # fmt: skip
    parser.add_argument("--recording", type=Path, help="use this file, not a download")
    sound = parser.add_mutually_exclusive_group()
    sound.add_argument("--music", type=Path, help="a music file you have the rights to use")  # fmt: skip
    sound.add_argument("--no-music", action="store_true", help="leave the text cards silent")  # fmt: skip
    parser.add_argument("--side", choices=("for", "against"), help="a two-sided plan: only this side's full statement")  # fmt: skip
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        for path in (args.music, args.recording):
            if path and not path.is_file():
                raise PlanError(f"No such file: {path}")
        if args.action == "render" and not args.music and not args.no_music:
            raise PlanError("Give --music FILE, or --no-music for silent text cards")
        made = _two_sided(args)
        if made is not None:
            return made
        if args.side:
            raise PlanError("--side is for a two-sided plan")
        plan = load_plan(find_plan(args.plan))
        draw_cards(
            plan
        )  # copy that doesn't fit is refused before anything is downloaded
        if args.action == "check":
            print(describe(plan))
            return 0
        if args.action == "fetch":
            logger.info("Recording: {}", fetch(plan))
            return 0
        output = args.output or OUTPUT / plan.video_id / f"{plan.video_id}-{plan.kind}.mp4"  # fmt: skip
        render(plan, args.recording or fetch(plan), args.music, output)
        logger.info("Reel: {}", output)
        return 0
    except VpnRequiredError:
        raise  # exit_if_vpn_off says so and exits with 5, as every YouTube tool here does
    except (PlanError, RuntimeError, OSError) as error:
        logger.error("{}", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
