"""The second each word is said, for the lit words of a two-sided Reel (#6072).

Hears the clips a plan already uses, on this machine and for free, and writes ``at`` under each caption of the plan:

    python -m ingestion.meetings.reel_words tuscaloosa-short-term-rentals

Run ``reel_export fetch`` first. The words on screen stay the ones a person wrote: only their times come from here. The share
of them heard the same is printed, and a caption with fewer than half is named, so a person can listen to it.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from difflib import SequenceMatcher
from itertools import pairwise
from pathlib import Path

import yaml
from loguru import logger

from ingestion.meetings import reel_export as base
from ingestion.meetings import reel_sides as sides

# faster-whisper isn't one of this package's own requirements, so it runs beside it
_HEAR = """
import json, subprocess, sys
import numpy
from faster_whisper import WhisperModel
model = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=2)
for path in sys.argv[1:]:
    # ffmpeg reads the clip: faster-whisper's own reader breaks with some versions of PyAV
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         check=True, capture_output=True).stdout
    sound = numpy.frombuffer(raw, numpy.int16).astype(numpy.float32) / 32768
    parts, _ = model.transcribe(sound, language="en", word_timestamps=True, beam_size=3)
    print(json.dumps([[w.word.strip(), w.start, w.end] for p in parts for w in p.words]), flush=True)
"""
Heard = list[tuple[str, float, float]]


def hear(recordings: list[Path]) -> list[Heard]:
    done = subprocess.run(
        ["uv", "run", "--no-project", "--with", "faster-whisper", "python", "-c", _HEAR, *map(str, recordings)],
        check=True, capture_output=True, text=True,
    )  # fmt: skip
    return [json.loads(row) for row in done.stdout.splitlines()]


def _bare(word: str) -> str:
    return re.sub(r"[^a-z0-9]", "", word.lower())


def align(captions: tuple[sides.Line, ...], heard: Heard, offset: float) -> list[tuple[list[float], float]]:  # fmt: skip
    """Each caption's word times and the share of its words heard the same. ``offset`` is the second the clip starts."""
    said = [(k, w) for k, c in enumerate(captions) for w in c.words.split()]
    found: dict[int, float] = {}
    for a, b, size in SequenceMatcher(
        None, [_bare(w) for _, w in said], [_bare(w) for w, _, _ in heard], False
    ).get_matching_blocks():
        for n in range(size):
            k = said[a + n][0]
            at = heard[b + n][1] + offset
            # a word said twice can be matched to the other time
            if captions[k].start - 0.6 <= at <= captions[k].end + 0.3:
                found[a + n] = at
    rows, first = [], 0
    for caption in captions:
        words = caption.words.split()
        known = {n: found[first + n] for n in range(len(words)) if first + n in found}
        rows.append((_spread(words, known, caption), len(known) / len(words)))
        first += len(words)
    return rows


def _spread(words: list[str], known: dict[int, float], caption: sides.Line) -> list[float]:  # fmt: skip
    """Words we didn't hear the same share the time between the ones we did, by their length."""
    marks = {0: caption.start, **known, len(words): caption.end}
    times: list[float] = []
    places = sorted(marks)
    for a, b in pairwise(places):
        room = max(0.0, marks[b] - marks[a])
        total = sum(len(w) + 2 for w in words[a:b])
        done = 0
        for word in words[a:b]:
            times.append(marks[a] + room * done / total)
            done += len(word) + 2
    low, kept = caption.start, []
    for n, at in enumerate(times):
        latest = caption.end - 0.02 * (len(times) - n)
        low = round(min(max(at, low), latest), 2)
        kept.append(low)
    return kept


def write(path: Path, rows: list[list[float]]) -> None:
    """Puts ``at`` under each caption, in order, and leaves the rest of the file, its comments too, as it was."""
    left = iter(rows)
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if re.match(r"^ +at: \[", line):
            continue
        lines.append(line)
        if found := re.match(r"^( +)words: ", line):
            lines.append(f"{found[1]}at: [{', '.join(f'{t:g}' for t in next(left))}]")
    if next(left, None) is not None:
        raise base.PlanError(f"A caption in {path.name} runs over two lines; put its words on one")  # fmt: skip
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)  # fmt: skip
    parser.add_argument("plans", nargs="+", help="names in reel_plans/sides")
    found = []
    for name in parser.parse_args().plans:
        path = sides.find_plan(name)
        if path is None:
            raise SystemExit(f"No two-sided plan called {name}")
        plan = sides.parse_plan(yaml.safe_load(path.read_text(encoding="utf-8")), path.stem)  # fmt: skip
        found.append((path, plan, [sides.fetch_clip(c, base.OUTPUT / plan.slug) for c in plan.every_clip]))  # fmt: skip
    # all in one go: loading the model takes longer than hearing a Reel
    heard = iter(hear([r for _, _, recordings in found for r in recordings]))
    for path, plan, _ in found:
        rows = []
        for clip in plan.every_clip:
            for caption, (times, share) in zip(clip.captions, align(clip.captions, next(heard), clip.start), strict=True):  # fmt: skip
                rows.append((times, share))
                if share < 0.5:
                    logger.warning("{}: listen to this one, {:.0%} heard the same: {}", plan.slug, share, caption.words)  # fmt: skip
        write(path, [times for times, _ in rows])
        logger.success("{}: {:.0%} of the words heard the same", plan.slug, sum(s * len(t) for t, s in rows) / sum(len(t) for t, _ in rows))  # fmt: skip


if __name__ == "__main__":
    main()
