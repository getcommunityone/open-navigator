"""One speaker label per person across a meeting's 30-minute slices, from text cues only (#3396).

Pass 1 transcribes a meeting in slices, and ``audio_extract.absolute_lines`` gives every speaker a slice-local label
(``s1:S1``, ``s3:S3``). The same council president can be ``s1:S1`` in the first slice and ``s3:S3`` in the third,
so one person counts as two speakers.

This module maps slice labels to meeting-wide labels ``S1``, ``S2``, … using only what the transcript says:

* the name heard for the speaker (a self-introduction, the chair calling on them, a roll call), with titles such as
  "Mayor" or "Council President" removed and compared by surname, and by first name when both have one. A full name
  proves identity; a bare surname does only for officials and staff; a resident's "First L." or a bare first name never
  does;
* the role the transcript gives (``official``, ``staff``, ``public``): a name heard as an official and the same name
  heard as a member of the public are kept apart.

It never merges two labels from the same slice: within a slice Gemini already told those voices apart. A slice label
with no name heard stays its own speaker. Meeting labels are numbered in order of first appearance.

**No biometrics.** Nothing here reads audio, and no voice embedding, voiceprint or audio fingerprint of anyone is
made or stored (AGENTS.md "Privacy and data ethics", "Voice fingerprints: public officials only", #3559). Residents are
matched only within one meeting, and only by the name the record shows.

The map is written beside the turn file as ``<turn file stem>.speakers.json``:
``{"version": 1, "labels": {"s1:S1": "S1", "s3:S3": "S1", ...}}``.

    python -m llm.gemini.speaker_stitch data/cache/.../transcribe-20261212_101500.txt          # print the map
    python -m llm.gemini.speaker_stitch data/cache/.../transcribe-20261212_101500.txt --write  # save the sidecar
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

STITCH_VERSION = 1

_SLICE_LABEL = re.compile(r"^s(\d+):(.+)$")
_TITLES = frozenset(
    {
        "mayor", "vice", "deputy", "pro", "tem", "council", "councilman", "councilwoman", "councilmember",
        "councillor", "councilor", "member", "president", "chair", "chairman", "chairwoman", "chairperson",
        "commissioner", "alderman", "alderwoman", "alder", "supervisor", "trustee", "selectman", "selectwoman",
        "clerk", "manager", "city", "town", "county", "attorney", "director", "secretary", "treasurer", "judge",
        "mr", "mrs", "ms", "miss", "dr", "hon", "honorable", "the", "board", "madam", "sir", "rep", "senator",
        "jr", "sr", "ii", "iii",
    }
)  # fmt: skip
_UNKNOWN = frozenset({"", "-", "?", "null", "none", "unknown", "unnamed", "n/a", "na"})
# Roles that can't be told apart from each other by the transcript count as one ("staff" speak for officials).
_ROLE_GROUP = {"official": "gov", "staff": "gov", "public": "public"}


@dataclass(frozen=True)
class PersonName:
    first: str | None
    last: str

    def compatible(self, other: PersonName) -> bool:
        if self.last != other.last:
            return False
        return self.first is None or other.first is None or self.first == other.first


def person_name(raw: str | None) -> PersonName | None:
    """The name heard, without titles: ``"Council President Jane Doe"`` → ``PersonName("jane", "doe")``.

    ``None`` when no name was heard (empty, ``unknown``, only titles)."""
    text = unicodedata.normalize("NFC", str(raw or "")).strip().casefold()
    if text in _UNKNOWN:
        return None
    # Letters in any script ("José Núñez" stays whole, never "jos ez"); digits and underscores split words.
    words = [w.strip("'-.") for w in re.findall(r"[^\W\d_][^\W\d_'\-.]*(?:['\-.][^\W\d_]+)*\.?", text)]
    words = [w for w in words if w and w not in _TITLES]
    if not words:
        return None
    if len(words) == 1:
        return PersonName(None, words[0])
    return PersonName(words[0], words[-1])


def proves_identity(name: PersonName, role_groups: set[str]) -> bool:
    """Whether a name alone is enough to say two slice labels are one person.

    A full name (first name and a surname longer than an initial) is. A bare surname is only for officials and staff,
    who are called by surname from the chair ("Councilman Lee"). A resident's "First L." or a bare first name ("thank
    you, Jane") is not: two residents can share it, and a wrong merge joins two people's sides (#3396)."""
    if name.first and len(name.last) > 1:
        return True
    return len(name.last) > 1 and bool(role_groups) and role_groups <= {"gov"}


def slice_of(label: str) -> int | None:
    """``s3:S2`` → 3; ``None`` for a label with no slice prefix."""
    m = _SLICE_LABEL.match(str(label or "").strip())
    return int(m.group(1)) if m else None


@dataclass
class _Speaker:
    label: str
    first_sec: int
    slice_no: int | None
    names: list[PersonName]
    role_groups: set[str]


def _collect(turns: Sequence[tuple[int, str, str, str]]) -> list[_Speaker]:
    by_label: dict[str, _Speaker] = {}
    for t0, label, role, name in turns:
        label = str(label or "").strip()
        if not label:
            continue
        sp = by_label.get(label)
        if sp is None:
            sp = by_label[label] = _Speaker(label, int(t0), slice_of(label), [], set())
        sp.first_sec = min(sp.first_sec, int(t0))
        pn = person_name(name)
        if pn is not None and pn not in sp.names:
            sp.names.append(pn)
        group = _ROLE_GROUP.get(str(role or "").strip().lower())
        if group:
            sp.role_groups.add(group)
    return sorted(by_label.values(), key=lambda s: (s.first_sec, s.label))


def _same_person(a: _Speaker, b: _Speaker) -> bool:
    if not a.names or not b.names:
        return False
    if not any(proves_identity(n, a.role_groups) for n in a.names) or not any(
        proves_identity(n, b.role_groups) for n in b.names
    ):
        return False
    if a.role_groups and b.role_groups and not (a.role_groups & b.role_groups):
        return False
    # Every name heard for one must fit some name heard for the other, both ways: a label that was called two
    # different surnames is not proof of anything.
    return all(any(x.compatible(y) for y in b.names) for x in a.names) and all(
        any(y.compatible(x) for x in a.names) for y in b.names
    )


def stitch(turns: Sequence[tuple[int, str, str, str]]) -> dict[str, str]:
    """Map each slice label to a meeting-wide label ``S{n}``.

    ``turns`` are ``(t0_sec, speaker_label, role, name)`` in any order (``audio_extract.Turn`` fits:
    ``[(t.t0_sec, t.speaker, t.role, t.name) for t in turns]``)."""
    speakers = _collect(turns)
    groups: list[list[_Speaker]] = []
    for sp in speakers:
        matches = [
            g
            for g in groups
            if all(_same_person(sp, m) for m in g)
            and not any(m.slice_no is not None and m.slice_no == sp.slice_no for m in g)
        ]
        # Join a group only when exactly one fits: two candidate people means the name doesn't tell them apart.
        if len(matches) == 1:
            matches[0].append(sp)
        else:
            groups.append([sp])
    out: dict[str, str] = {}
    for n, g in enumerate(groups, start=1):  # groups are already in order of first appearance
        for m in g:
            out[m.label] = f"S{n}"
    return out


def stitch_lines(lines: Sequence[str]) -> dict[str, str]:
    """``stitch`` over turn-file lines ``'abs_sec | speaker | role | name | text'``."""
    rows: list[tuple[int, str, str, str]] = []
    for ln in lines:
        parts = [x.strip() for x in str(ln).split("|", 4)]
        if len(parts) == 5 and parts[0].isascii() and parts[0].isdigit():
            rows.append((int(parts[0]), parts[1], parts[2], parts[3]))
    return stitch(rows)


EARLIER_SPEAKERS_MAX = 30  # speakers listed in a slice's prompt: the most recent ones, so the prompt stays short
EARLIER_WORDS_MAX = 12  # words of each speaker's last line


def _cell(value: str) -> str:
    """One prompt cell: no ``|`` (the column separator) and no line breaks."""
    return " ".join(str(value or "").replace("|", "/").split())


def earlier_speakers(
    lines: Sequence[str], *, max_speakers: int = EARLIER_SPEAKERS_MAX, max_words: int = EARLIER_WORDS_MAX
) -> list[str]:
    """The speakers already heard in a meeting, as text for the next slice's Pass 1 prompt (#3396).

    ``lines`` are the turn lines read so far (``'abs_sec | s1:S1 | role | name | text'``). One row per slice label:
    ``'s1:S1 | official | Jane Doe | last said: "..."'``, with the role and name last given for it (``-`` when no
    name was heard) and the first ``max_words`` words of its last turn. Only the ``max_speakers`` who spoke most
    recently are kept, listed in order of first appearance.

    Text only: the list carries what the transcript already says, never audio or a voice profile (AGENTS.md "Voice
    fingerprints: public officials only", #3559)."""
    seen: dict[str, dict[str, object]] = {}
    for ln in lines:
        parts = [x.strip() for x in str(ln).split("|", 4)]
        if len(parts) != 5 or not (parts[0].isascii() and parts[0].isdigit()):
            continue
        sec, label, role, name, text = int(parts[0]), parts[1], parts[2], parts[3], parts[4]
        if not label:
            continue
        row = seen.setdefault(label, {"first": sec, "last": -1, "role": "", "name": "", "text": ""})
        row["first"] = min(int(row["first"]), sec)
        if role and role.strip().lower() not in _UNKNOWN:
            row["role"] = role
        if person_name(name) is not None:
            row["name"] = name
        if sec >= int(row["last"]):
            row["last"], row["text"] = sec, text
    recent = sorted(seen.items(), key=lambda kv: (int(kv[1]["last"]), kv[0]), reverse=True)[: max(0, max_speakers)]
    recent.sort(key=lambda kv: (int(kv[1]["first"]), kv[0]))
    out = []
    for label, row in recent:
        words = _cell(str(row["text"])).split()
        said = " ".join(words[:max_words]) + (" ..." if len(words) > max_words else "")
        out.append(
            f'{_cell(label)} | {_cell(str(row["role"])) or "unknown"} | {_cell(str(row["name"])) or "-"} | '
            f'last said: "{said}"'
        )
    return out


def sidecar_path(turn_file: Path) -> Path:
    return turn_file.with_name(turn_file.stem + ".speakers.json")


def write_speaker_map(turn_file: Path, lines: Sequence[str] | None = None) -> Path:
    """Write ``<stem>.speakers.json`` beside ``turn_file`` and return its path."""
    if lines is None:
        lines = turn_file.read_text(encoding="utf-8").splitlines()
    labels = stitch_lines(lines)
    out = sidecar_path(turn_file)
    out.write_text(
        json.dumps({"version": STITCH_VERSION, "labels": labels}, indent=1, sort_keys=True), encoding="utf-8"
    )
    logger.info(
        "speaker map: {} slice labels → {} meeting speakers ({})",
        len(labels),
        len(set(labels.values())),
        out.name,
    )
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Meeting-wide speaker labels from text cues (#3396)")
    parser.add_argument("turn_file", type=Path, help="A transcribe-<stamp>.txt turn file")
    parser.add_argument("--write", action="store_true", help="Save <stem>.speakers.json beside it")
    args = parser.parse_args(argv)
    if not args.turn_file.is_file():
        logger.error("No turn file at {}", args.turn_file)
        return 2
    if args.write:
        print(write_speaker_map(args.turn_file))
    else:
        lines = args.turn_file.read_text(encoding="utf-8").splitlines()
        print(json.dumps(stitch_lines(lines), indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
