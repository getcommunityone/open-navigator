"""Review page for Pass 2 results (#3042): every meeting's summary, votes and quoted sides, each linked to its moment.

Reads the latest ``pass2-*-report.json`` per meeting under ``data/cache/gemini_audio/<video_id>/`` and the meeting
list(s) the batch ran from, and writes one self-contained HTML page. Each vote and quote links to the YouTube video at
its second. The page shows no speaker names, drops sides from flagged speakers (possible minor, student, individual
case) and strips phone numbers, emails and street addresses from quotes (AGENTS.md "Privacy and data ethics").

    python -m llm.gemini.pass2_review --meetings data/cache/gemini_audio/al2026-pilot-meetings.json \
        --out data/cache/gemini_audio/review/index.html
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from loguru import logger

TOPIC_NAMES = {
    "data-centers": "Data centers",
    "license-plate-readers": "License plate readers",
    "short-term-rentals": "Short-term rentals",
    "homelessness-and-shelters": "Homelessness and shelters",
    "traffic-safety": "Traffic safety",
    "access-to-health-care": "Health care",
    "water-fluoridation": "Health care",
    "jobs-and-workforce": "Jobs and workforce",
    "local-taxation": "Jobs and workforce",
}

_PHONE = re.compile(r"\b(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_ADDRESS = re.compile(
    r"\b\d{2,6}\s+(?:[A-Z][a-z]+\s){1,3}(?:Street|St|Road|Rd|Avenue|Ave|Drive|Dr|Lane|Ln|Court|Ct|Way|Boulevard|Blvd)\b"
)


def scrub(text: str) -> str:
    """Remove phone numbers, emails and street addresses from served text (G10)."""
    text = _PHONE.sub("[phone removed]", text or "")
    text = _EMAIL.sub("[email removed]", text)
    return _ADDRESS.sub("[address removed]", text)


def topic_of(slug: str | None) -> str | None:
    if not slug:
        return None
    return TOPIC_NAMES.get(slug.split(".")[0])


def _latest(paths: list[Path]) -> Path | None:
    return max(paths, key=lambda p: p.name) if paths else None


def collect(cache_root: Path, meetings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One record per meeting that has a Pass 2 report, ready for the page."""
    from llm.claude.meeting_pass2 import number_turns
    from llm.gemini.audio_extract import parse_turns, tier1_subquestions

    verbs = {slug: verb for _, slug, verb in tier1_subquestions()}
    out = []
    for m in meetings:
        vid = m["video_id"]
        folder = cache_root / vid
        report_path = _latest(list(folder.glob("pass2-*-report.json")))
        if report_path is None:
            continue
        r = json.loads(report_path.read_text())
        t0 = {}
        transcript = Path(r.get("transcript") or "")
        if transcript.is_file():
            t0 = {
                t.turn_id: t.t0_sec
                for t in number_turns(parse_turns(transcript.read_text()))
            }
        compare_path = _latest(list(folder.glob("transcribe-*-compare.json")))
        compare = json.loads(compare_path.read_text()) if compare_path else {}
        outcomes = r.get("outcomes") or {}
        items = [
            {
                "title": str(
                    i.get("title") or ""
                ),  # agenda items are public business, not speech
                "citation": i.get("citation"),
                "type": i.get("legislation_type"),
                "topic": topic_of(i.get("topic_id")),
                "outcome": outcomes.get(str(i.get("item_id")), "no_vote"),
                "t": t0.get(str(i.get("turn_id"))),
            }
            for i in r.get("items") or []
            if isinstance(i, dict)
        ]
        sides = [
            {
                "topic": topic_of(s.get("proposition_slug")),
                "question": verbs.get(
                    str(s.get("proposition_slug")), s.get("proposition_slug")
                ),
                "side": s.get("side"),
                "role": s.get("role"),
                "t": s.get("t0_sec"),
                "quote": scrub(str(s.get("quote") or "")),
            }
            for s in r.get("sides_kept") or []
            if not s.get("flagged")
        ]
        summary = r.get("summary") or {}
        meeting = r.get("meeting") or {}
        out.append(
            {
                "video_id": vid,
                "place": m.get("place"),
                "date": str(m.get("date")),
                "title": m.get("title") or "",
                "minutes": m.get("minutes"),
                "body": meeting.get("body_heard"),
                "summary_title": summary.get("title"),
                "summary": scrub(str(summary.get("text") or "")),
                "passed": r.get("passed"),
                "problems": r.get("problems") or [],
                "model": r.get("model_used"),
                "cost": r.get("cost_usd"),
                "recall": compare.get("word_recall"),
                "match": compare.get("match_rate"),
                "check_passed": compare.get("passed"),
                "items": items,
                "sides": sides,
                "missed": [
                    scrub(str(x.get("what") or ""))
                    for x in r.get("missed_items_audit") or []
                    if isinstance(x, dict)
                ],
            }
        )
    out.sort(key=lambda x: x["date"], reverse=True)
    return out


def render(records: list[dict[str, Any]], *, title: str, transcribe_cost: float) -> str:
    template = (Path(__file__).with_name("pass2_review_template.html")).read_text()
    payload = json.dumps(
        {"meetings": records, "transcribe_cost": transcribe_cost}, ensure_ascii=False
    )
    payload = payload.replace("</", "<\\/")  # never close the script tag from data
    return template.replace("__TITLE__", title).replace("__DATA__", payload)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m llm.gemini.pass2_review", description=__doc__.split("\n\n")[0]
    )
    ap.add_argument(
        "--meetings",
        nargs="+",
        required=True,
        help="meeting list JSON files the batch ran from",
    )
    ap.add_argument("--cache", default="data/cache/gemini_audio")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="Alabama meetings, 2026")
    ns = ap.parse_args(argv)
    meetings: list[dict[str, Any]] = []
    for f in ns.meetings:
        meetings.extend(json.loads(Path(f).read_text()))
    cache = Path(ns.cache)
    records = collect(cache, meetings)
    gem = 0.0
    for m in records:
        t = _latest(list((cache / m["video_id"]).glob("transcribe-*Z.json")))
        if t:
            gem += float(json.loads(t.read_text()).get("cost_usd") or 0)
    out = Path(ns.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(records, title=ns.title, transcribe_cost=round(gem, 4)))
    logger.success("{} meetings written to {}", len(records), out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
