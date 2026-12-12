"""Find what each transcript turn mentions, free and by code (#3264).

Reads the stored Pass 1 transcript (``data/cache/gemini_audio/<video_id>/transcribe-*Z.txt``), numbers its turns the way
Pass 2 does (T1, T2 ... so ``turn_id`` joins ``bronze_meeting_pass2_turn``), and finds places, roads and addresses,
parks and other named features, organizations, projects, roster officials and people. Three layers, in this order:

1. rule patterns (``llm.mentions.patterns``): roads, features, company suffixes, hotel/retail brands, "Project X";
2. the gazetteer (``llm.mentions.gazetteer``): governments, roster officials, project and company terms, with
   fuzzy spelling; the corrected form goes in ``matched_text``/``matched_id``, ``mention_text`` stays as heard;
3. spaCy NER for the rest, when ``spacy`` and ``en_core_web_sm`` are installed (skipped with a warning otherwise).

Writes ``mentions.json`` next to the transcript. No model or paid call.

Usage::

    python -m llm.mentions.extract --video-id u2u5LVKGJPk
    python -m llm.mentions.extract --dir data/cache/gemini_audio
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from llm.mentions.gazetteer import Gazetteer, norm, strip_title
from llm.mentions.gazetteer import build as build_gazetteer
from llm.mentions.patterns import CAPS_RUN_RE, LEAD_STOP, Span, pattern_spans, trim_lead

DEFAULT_DIR = Path("data/cache/gemini_audio")
# NER guesses that are common words or not names of anything we want on a place page
NER_BLOCK = frozenset(
    [
        "heavenly",
        "father",
        "god",
        "lord",
        "planning",
        "engineering",
        "sustainability",
        "madam",
        "city",
        "co-chairman",
        "earth",
        "southeast",
        "southwest",
        "northeast",
        "northwest",
        "city",
        "council",
        "council",
        "member",
        "mayor",
        "police",
        "fire",
        "public",
        "works",
        "finance",
    ]
)
NER_KINDS = {
    "GPE": "place",
    "LOC": "place",
    "FAC": "place",
    "ORG": "organization",
    "PERSON": "person",
}


def latest_transcript(folder: Path) -> Path | None:
    """The transcript the newest passed Pass 2 read used (so turn ids match bronze_meeting_pass2_turn), else the newest
    stored transcript, preferring the caption-snapped one."""
    for report in sorted(
        folder.glob("pass2-*-report.json"),
        key=lambda p: p.name.split("-")[2],
        reverse=True,
    ):
        try:
            doc = json.loads(report.read_text(encoding="utf-8"))
        except ValueError:
            continue
        name = Path(doc.get("transcript") or "").name
        if doc.get("passed") and name and (folder / name).exists():
            return folder / name
    files = sorted(
        f
        for f in folder.glob("transcribe-*.txt")
        if not f.name.endswith(("-compare.txt", "-poll.txt"))
    )
    snapped = [f for f in files if f.name.endswith("-snapped.txt")]
    return (snapped or files or [None])[-1]


def load_ner() -> Any | None:
    """spaCy ``en_core_web_sm``, or None (with a warning) when it isn't installed."""
    try:
        import spacy

        return spacy.load(
            "en_core_web_sm",
            disable=["lemmatizer", "tagger", "attribute_ruler", "parser"],
        )
    except (ImportError, OSError) as exc:  # spaCy, or its model, is not installed
        logger.warning(
            "spaCy NER unavailable ({}); gazetteer and pattern mentions only", exc
        )
        return None


def _overlaps(a: Span, b: Span) -> bool:
    return a.start < b.end and b.start < a.end


def _gazetteer_spans(text: str, gz: Gazetteer) -> list[Span]:
    """Capitalised runs checked against the gazetteer, longest window first, fuzzy on spelling."""
    out: list[Span] = []
    for m in CAPS_RUN_RE.finditer(text):
        run, base = trim_lead(m.group(0), m.start())
        words = run.split(" ")
        i = 0
        while i < len(words):
            hit = None
            for j in range(min(len(words), i + 5), i, -1):
                cand = " ".join(words[i:j])
                if cand.lower() in LEAD_STOP:
                    continue
                found = gz.lookup(strip_title(cand))
                if found is None and j - i == 1:
                    off = gz.official_by_surname(cand)
                    found = (off, 0.9) if off else None
                if found and found[0].kind != "official" and strip_title(cand) != cand:
                    found = None  # "President Alexander" is a person, not the town of Alexander
                if (
                    found
                    and j - i == 1
                    and found[0].kind == "place"
                    and (
                        found[0].rank < 20_000
                        or (found[1] < 1.0 and (found[1] < 0.92 or len(cand) < 8))
                    )
                ):
                    found = None  # a one-word small-town name is too often an ordinary word or surname
                if found:
                    entry, score = found
                    start = base + len(" ".join(words[:i])) + (1 if i else 0)
                    hit = Span(
                        start,
                        start + len(cand),
                        cand,
                        entry.kind,
                        "gazetteer",
                        entry.matched_id,
                        entry.text,
                        round(score, 3),
                        1,
                    )
                    i = j
                    break
            if hit:
                out.append(hit)
            else:
                i += 1
    return out


def extract_turn_text(text: str, gz: Gazetteer, nlp: Any | None) -> list[Span]:
    """Every mention in one turn, with overlaps resolved (rules and gazetteer first, NER fills the rest)."""
    spans = pattern_spans(text) + _gazetteer_spans(text, gz)
    if nlp is not None:
        for ent in nlp(text).ents:
            kind = NER_KINDS.get(ent.label_)
            raw = ent.text.strip()
            end_char = ent.end_char
            while (
                " " in raw and raw.rsplit(" ", 1)[1].lower() in LEAD_STOP
            ):  # "Planning and" -> "Planning"
                end_char -= len(raw.rsplit(" ", 1)[1]) + 1
                raw = raw.rsplit(" ", 1)[0]
            if "_" in raw or (kind == "place" and " " not in raw):
                continue  # a lone NER "place" ("Cozy", "North", "Main") is nearly always an ordinary word
            if (
                kind is None
                or len(raw) < 3
                or not raw[0].isupper()
                or any(c.isdigit() for c in raw)
            ):
                continue
            if (
                raw.lower() in LEAD_STOP
                or norm(raw) in NER_BLOCK
                or norm(raw).split()[0] in ("madam", "councilmember")
            ):
                continue
            if (
                kind == "organization"
                and " " not in raw
                and not (raw.isupper() and len(raw) >= 2)
            ):
                continue  # a one-word ORG that isn't an acronym ("Hyperscale", "Notice") is noise
            if kind == "person" and " " not in strip_title(raw):
                continue  # a single name is never kept as a person
            spans.append(
                Span(
                    ent.start_char,
                    end_char,
                    text[ent.start_char : end_char],
                    kind,
                    "ner",
                    None,
                    None,
                    0.6,
                    9,
                )
            )
    chosen: list[Span] = []
    for sp in sorted(
        spans, key=lambda x: (-(x.end - x.start), x.priority, x.start)
    ):  # longest span wins
        if not any(_overlaps(sp, c) for c in chosen):
            chosen.append(sp)
    for idx, sp in enumerate(chosen):  # NER saw a person the roster holds: an official
        if sp.kind == "person" and sp.method == "ner":
            found = gz.lookup(strip_title(sp.text), ("official",))
            if found:
                chosen[idx] = Span(
                    sp.start,
                    sp.end,
                    sp.text,
                    "official",
                    "gazetteer",
                    found[0].matched_id,
                    found[0].text,
                    round(found[1], 3),
                    1,
                )
    return sorted(chosen, key=lambda x: x.start)


def extract_transcript(
    video_id: str, transcript: Path, gz: Gazetteer, nlp: Any | None
) -> dict[str, Any]:
    """The mentions.json document for one stored transcript."""
    from llm.claude.meeting_pass2 import number_turns
    from llm.gemini.audio_extract import parse_turns

    turns = number_turns(parse_turns(transcript.read_text(encoding="utf-8")))
    mentions: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for t in turns:
        for sp in extract_turn_text(t.text, gz, nlp):
            key = (t.turn_id, sp.kind, norm(sp.text))
            if key in seen or not key[2]:
                continue
            seen.add(key)
            mentions.append(
                {
                    "turn_id": t.turn_id,
                    "start_seconds": t.t0_sec,
                    "mention_text": sp.text.strip(),
                    "mention_norm": key[2],
                    "mention_kind": sp.kind,
                    "matched_id": sp.matched_id,
                    "matched_text": sp.matched_text,
                    "match_method": sp.method,
                    "score": sp.score,
                }
            )
    return {
        "video_id": video_id,
        "transcript_id": transcript.stem,
        "extracted_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "turn_count": len(turns),
        "ner": nlp is not None,
        "mentions": mentions,
    }


def _meeting_place(conn: Any | None, video_id: str) -> tuple[str | None, str | None]:
    if conn is None:
        return None, None
    with conn.cursor() as cur:
        cur.execute(
            "select jurisdiction_id, state_code from public.meeting_reading where video_id = %s limit 1",
            (video_id,),
        )
        row = cur.fetchone()
    return (row[0], row[1]) if row else (None, None)


def connect(no_db: bool) -> Any | None:
    if no_db:
        return None
    try:
        import psycopg2
        from core_lib.db.target_url import resolve_target_database_url

        return psycopg2.connect(resolve_target_database_url("dev"))
    except Exception as exc:  # noqa: BLE001 - any connection failure falls back to the built-in lists
        logger.warning("no warehouse ({}); using the built-in lists only", exc)
        return None


def run(folders: Sequence[Path], no_db: bool = False) -> int:
    conn = connect(no_db)
    nlp = load_ner()
    cache: dict[tuple[str | None, str | None], Gazetteer] = {}
    done = 0
    for folder in folders:
        tfile = latest_transcript(folder)
        if tfile is None:
            continue
        jid, sc = _meeting_place(conn, folder.name)
        if (jid, sc) not in cache:
            cache[(jid, sc)] = build_gazetteer(conn, sc, jid)
        doc = extract_transcript(folder.name, tfile, cache[(jid, sc)], nlp)
        doc["jurisdiction_id"], doc["state_code"] = jid, sc
        (folder / "mentions.json").write_text(
            json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8"
        )
        done += 1
        logger.success(
            "{}: {:,} mentions in {:,} turns",
            folder.name,
            len(doc["mentions"]),
            doc["turn_count"],
        )
    if conn is not None:
        conn.close()
    return done


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Extract what each transcript turn mentions (#3264)"
    )
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--video-id")
    g.add_argument("--dir", help="folder of <video_id>/ cache folders")
    p.add_argument(
        "--base", default=str(DEFAULT_DIR), help="cache folder used with --video-id"
    )
    p.add_argument("--no-db", action="store_true", help="skip the warehouse gazetteer")
    args = p.parse_args(argv)
    if args.video_id:
        folders = [Path(args.base) / args.video_id]
    else:
        folders = sorted(d for d in Path(args.dir).iterdir() if d.is_dir())
    n = run(folders, args.no_db)
    logger.info("{:,} meetings written", n)
    return 0 if n else 1


if __name__ == "__main__":
    raise SystemExit(main())
