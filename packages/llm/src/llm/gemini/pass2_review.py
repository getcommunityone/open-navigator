"""Review page for Pass 2 results (#3042): every meeting's summary, votes and quoted sides, each linked to its moment.

Reads the latest ``pass2-*-report.json`` per meeting under ``data/cache/gemini_audio/<video_id>/`` and the meeting
list(s) the batch ran from, and writes one self-contained HTML page. Each vote and quote links to the YouTube video at
its second. Topic chips use the names in ``dbt_project/seeds/curated_topics.csv``.

What the page does for privacy (AGENTS.md "Privacy and data ethics"): it shows no speaker label or name field; it drops
sides from flagged speakers (possible minor, student, individual case); it strips phone numbers, emails and street
addresses from quotes, the summary and the missed-items list; and in quotes from speakers who are not officials or
staff it cuts a self-introduced full name ("my name is Jane Doe", "I'm Jane Doe", "this is Jane Doe", "Jane Doe,
123 ...") and the turn's own heard name to "First L.". Officials' and staff's names in their own quotes are kept
(public role). The summary and agenda titles are shown as the model wrote them; it is told to name no member of the
public there, and nothing here checks that.

    python -m llm.gemini.pass2_review --meetings data/cache/gemini_audio/al2026-pilot-meetings.json \
        --out data/cache/gemini_audio/review/index.html
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

from loguru import logger

#: Roles whose names may be shown (public role); every other role's quotes get names cut to "First L.".
PUBLIC_ROLES = ("official", "staff")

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


# A capitalised name word: "Jane", "O'Brien", "McDonald", "Smith-Jones". Case matters here, so "I am against this"
# is not read as a name; only the introduction words are matched without case.
_NAME_WORD = r"(?:Mc|Mac|[A-Z]')?[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)*"
_FULL_NAME = rf"(?P<first>{_NAME_WORD})(?:\s+{_NAME_WORD})?\s+(?P<last>{_NAME_WORD})"
_INTRO = re.compile(
    r"\b(?P<intro>(?i:my\s+name\s+is|my\s+name's|name\s+is|i\s+am|i'm|i\u2019m|this\s+is))\s+"
    + _FULL_NAME
    + r"\b"
)
_NAME_THEN_NUMBER = re.compile(r"^\s*" + _FULL_NAME + r"(?P<tail>,\s*\d)")
#: Second words that make a capitalised pair a place or body, not a person ("this is Tuscaloosa County").
_NOT_SURNAMES = {
    "County", "City", "Town", "Council", "Commission", "Board", "Department", "Street", "Road", "Avenue", "Drive",
    "Lane", "Park", "School", "Schools", "District", "Committee", "Church", "Center", "Hall", "Way", "Boulevard",
}  # fmt: skip


def _short(first: str, last: str) -> str:
    return f"{first} {last[0]}."


def shorten_names(text: str, known_name: str | None = None) -> str:
    """Cut private people's full names in ``text`` to "First L." (AGENTS.md "Privacy and data ethics").

    Self-introductions ("my name is Jane Doe", "name is Jane Doe and", "I am / I'm Jane Doe", "this is Jane Doe"), a
    quote that opens with "Jane Doe, 123 ...", and ``known_name`` (the name the transcript heard for the turn; a
    surname alone becomes its initial) wherever it appears. A middle name is dropped with the surname. A pair whose
    second word is a place or body ("Tuscaloosa County") is left alone."""

    def intro(m: re.Match[str]) -> str:
        if m.group("last") in _NOT_SURNAMES:
            return m.group(0)
        short = _short(m.group("first"), m.group("last"))
        if m.string[m.end() : m.end() + 1] == ".":  # "I am Tracy Etter." -> "I am Tracy E." not "E.."
            short = short[:-1]
        return f"{m.group('intro')} {short}"

    def opening(m: re.Match[str]) -> str:
        if m.group("last") in _NOT_SURNAMES:
            return m.group(0)
        return m.group(0)[: m.start("first") - m.start()] + _short(
            m.group("first"), m.group("last")
        ) + m.group("tail")

    text = _INTRO.sub(intro, text or "")
    text = _NAME_THEN_NUMBER.sub(opening, text)
    words = [w for w in re.split(r"\s+", str(known_name or "").strip()) if w and w != "-"]
    if len(words) >= 2:
        # a following full stop is taken into the "L." so "Tracy Etter." doesn't become "Tracy E.."
        full = r"\b" + r"\s+".join(re.escape(w) for w in words) + r"\b\.?"
        text = re.sub(full, _short(words[0], words[-1]), text, flags=re.IGNORECASE)
        # the surname alone ("Ms. Doe") also identifies the speaker
        text = re.sub(rf"\b{re.escape(words[-1])}\b\.?", f"{words[-1][0]}.", text)
    elif len(words) == 1 and len(words[0]) > 1:
        text = re.sub(rf"\b{re.escape(words[0])}\b\.?", f"{words[0][0]}.", text)
    return text


def private_quote(quote: str, role: str | None, known_name: str | None) -> str:
    """A quote as the page shows it: contact details removed, and for anyone but officials and staff, names cut."""
    text = scrub(quote)
    if str(role or "").lower() in PUBLIC_ROLES:
        return text
    return shorten_names(text, known_name)


def _repo_root() -> Path:
    return Path(os.environ.get("OPEN_NAVIGATOR_ROOT", Path(__file__).resolve().parents[5]))


@lru_cache(maxsize=1)
def topic_names() -> dict[str, str]:
    """Topic slug (``query_id``) -> name, from the curated topic seed, the same names the site shows."""
    path = _repo_root() / "dbt_project" / "seeds" / "curated_topics.csv"
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            return {
                row["query_id"]: row["name"]
                for row in csv.DictReader(fh)
                if row.get("query_id") and row.get("name")
            }
    except OSError as err:
        logger.warning("No topic names ({}): topic chips are left blank", err)
        return {}


def topic_of(slug: str | None) -> str | None:
    """The topic's name for a topic or sub-question slug (``water-fluoridation.p1-fluoridate``), or None."""
    if not slug:
        return None
    return topic_names().get(slug.split(".")[0])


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
        t0: dict[str, int] = {}
        heard: dict[str, str] = {}
        transcript = Path(r.get("transcript") or "")
        if transcript.is_file():
            for t in number_turns(parse_turns(transcript.read_text())):
                t0[t.turn_id] = t.t0_sec
                heard[t.turn_id] = t.name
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
                "quote": private_quote(
                    str(s.get("quote") or ""),
                    s.get("role"),
                    heard.get(str(s.get("turn_id"))),
                ),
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


def render(records: list[dict[str, Any]], *, title: str, spent_total: float) -> str:
    template = (Path(__file__).with_name("pass2_review_template.html")).read_text()
    payload = json.dumps(
        {"meetings": records, "spent_total": spent_total}, ensure_ascii=False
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
    from llm.gemini.audio_extract import spent_on_disk

    # Everything paid for these meetings, Gemini and Claude, from the saved replies (each paid call once).
    spent = spent_on_disk([m["video_id"] for m in records])
    out = Path(ns.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(records, title=ns.title, spent_total=spent))
    logger.success("{} meetings written to {}", len(records), out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
