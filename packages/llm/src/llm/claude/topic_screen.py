"""Caption screen on Haiku 5.5 before the paid meeting read (#3140, plan #3040 section 4c).

The free caption gate (``llm.gemini.topic_gate``) cannot tell a passing mention from a short agenda item, so it reads
every meeting. This screen reads a meeting's stored YouTube captions once, on ``claude-haiku-5-5``, and says for each
Tier 1 topic whether the meeting has an agenda item, hearing, vote, public comment or sustained discussion on it
(owner rule #3099). Each yes is backed by a quoted caption line and its timestamp, and code checks the quote is in the
captions; a yes whose quote is not there is not kept. ``decision`` is ``read`` when any topic is yes, else ``skip``.
It errs toward ``read``: no captions, a caption too long to send, an unusable reply, or a yes whose quote could not be
found all give ``read``.

v2 (#3212): v1 asked whether a meeting is *substantive* about a topic and said ``read`` for 204 of the 207 meetings it
screened that were then read (#3203). v2 asks, per topic, the two things the map shows: does a member of the public take
a side (``public_side``), or do the officials take a yes/no vote (``vote``). Each yes still needs a caption quote that
code finds. Rows are saved as ``topic-screen-v2-<model>-row.json``, so a v1 row is never reused for v2. v2 stays only if
the capped first run on the read meetings shows it skips more empty reads than it costs, at about 90% recall
(``python -m llm.claude.side_vote_score calibrate --screen-version topic-screen-v2``); see
``web_docs/docs/development/side-vote-scorer.md``.

Run: ``python -m llm.claude.topic_screen --meetings <json list with video_id> --out <json> --cap-usd <float>``.

Cost: the worst case of a call (prompt at the input rate, the cached prefix at the cache-write rate, output at its cap)
is reserved on disk before the call and checked against ``--cap-usd`` together with what these meetings have already
cost (this run, earlier runs' saved rows, and leftover reservations of a crashed run); the spend is recorded with
``record_llm_call``. The instructions are a cached prefix. A paid answer is saved per meeting and reused
on a rerun, so a meeting is never paid for twice under one prompt version.
"""

from __future__ import annotations

import argparse
import bisect
import json
import re
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

PROMPT_VERSION = "topic-screen-v2"
DEFAULT_MODEL = "claude-haiku-5-5"
#: Output cap per call, thinking included. The cost cap uses it, so the estimate is an upper bound.
MAX_OUTPUT_TOKENS = 3_000
MAX_PROMPT_TOKENS = 100_000
LINE_SECONDS = 30
#: What v2 asks for (#3212): a member of the public takes a side, or the officials take a yes/no vote.
ASKED_KINDS = ("public_side", "vote")
#: v1's kinds, still found in saved v1 rows (``topic-screen-v1-*-row.json``); v2 never asks for them.
V1_KINDS = ("agenda_item", "hearing", "vote", "public_comment", "sustained_discussion")
KINDS = tuple(dict.fromkeys(V1_KINDS + ASKED_KINDS))
QUOTE_MIN_WORDS = 4

TOPIC_GLOSS = {
    "data-centers": "data centers (siting, zoning, incentives, power or water use for a data center)",
    "license-plate-readers": "license plate readers, ALPR or Flock cameras and similar plate-reading cameras",
    "short-term-rentals": "short-term rentals (Airbnb, VRBO, vacation rentals, their permits or limits)",
    "homelessness-and-shelters": "homelessness, shelters, encampments, camping bans, transitional housing",
    "traffic-safety": "traffic safety (speeding, speed bumps, crosswalks, signals, crashes, Vision Zero, road safety)",
    "access-to-health-care": "access to health care (clinics, hospitals, mental health, addiction treatment, "
    "harm reduction, fluoridation)",
    "jobs-and-workforce": "jobs and workforce (job creation, wages, job training, local hiring, economic-development "
    "incentives and tax abatements tied to jobs)",
    "entertainment": "entertainment (ballparks, stadiums, arenas and sports complexes, pickleball courts, concerts, "
    "festivals and event venues, public art, libraries, pools and recreation centers)",
}


# --- Captions ----------------------------------------------------------------------------------------------------


def clock(seconds: float) -> str:
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


_STAMP = re.compile(r"^\s*\[?(?:(\d+):)?(\d{1,3}):(\d{2})\]?\s*$")


def parse_stamp(value: Any) -> int | None:
    """Seconds from ``1:02:03``, ``12:34`` or a bare number; ``None`` when it is neither."""
    if isinstance(value, (int, float)):
        return int(value)
    m = _STAMP.match(str(value or ""))
    if not m:
        return None
    h, mm, ss = m.groups()
    return int(h or 0) * 3600 + int(mm) * 60 + int(ss)


def caption_lines(
    cues: Sequence[tuple[float, str]], line_seconds: int = LINE_SECONDS
) -> list[tuple[int, str]]:
    """Cues grouped into lines of about ``line_seconds``: ``(start_second, text)``."""
    lines: list[tuple[int, str]] = []
    start: int | None = None
    parts: list[str] = []
    for t, text in sorted(cues, key=lambda c: c[0]):
        text = " ".join((text or "").split())
        if not text:
            continue
        if start is None:
            start = int(t)
        elif t - start >= line_seconds:
            lines.append((start, " ".join(parts)))
            start, parts = int(t), []
        parts.append(text)
    if start is not None and parts:
        lines.append((start, " ".join(parts)))
    return lines


def render_captions(lines: Sequence[tuple[int, str]]) -> str:
    return "\n".join(f"[{clock(t)}] {text}" for t, text in lines)


_NON_WORD = re.compile(r"[^a-z0-9']+")


def normalize(text: str) -> str:
    text = (text or "").lower().replace("’", "'").replace("‘", "'")
    return " ".join(
        _NON_WORD.sub(" ", text).replace(" '", " ").replace("' ", " ").split()
    )


class CaptionIndex:
    """The captions as one normalized text with the line each word offset falls in, to place a quote."""

    def __init__(self, lines: Sequence[tuple[int, str]]) -> None:
        self.times = [t for t, _ in lines]
        parts, self.offsets, pos = [], [], 0
        for _, text in lines:
            norm = normalize(text)
            self.offsets.append(pos)
            parts.append(norm)
            pos += len(norm) + 1
        self.text = " " + " ".join(parts) + " "
        self.offsets = [o + 1 for o in self.offsets]

    def find(self, quote: str) -> int | None:
        """Start second of the line where ``quote`` begins, or ``None`` when it is not in the captions."""
        q = normalize(quote)
        if len(q.split()) < QUOTE_MIN_WORDS:
            return None
        i = self.text.find(f" {q} ")
        if i < 0:
            return None
        k = bisect.bisect_right(self.offsets, i + 1) - 1
        return self.times[max(k, 0)]


# --- Prompt ------------------------------------------------------------------------------------------------------


def topic_ids() -> list[str]:
    from llm.gemini.audio_extract import TIER1_TOPICS

    return list(TIER1_TOPICS)


def build_system() -> str:
    """The fixed instructions: the same bytes for every meeting, so the API can cache them."""
    from llm.gemini.audio_extract import tier1_subquestions

    verbs: dict[str, list[str]] = {}
    for topic, _slug, verb in tier1_subquestions():
        verbs.setdefault(topic, []).append(verb)
    topics = "\n".join(
        f"- {t}: {TOPIC_GLOSS.get(t, t)}"
        + (
            f". Questions people decide on it: {'; '.join(verbs[t])}"
            if t in verbs
            else ""
        )
        for t in topic_ids()
    )
    return f"""You screen the auto-captions of a public local government meeting. Each line starts with the time it
begins, as [m:ss] or [h:mm:ss]. Captions are noisy: names and terms are misspelled.

Topics:
{topics}

For each topic, answer two questions from the captions alone.
- public_side: does a member of the public (a resident, a local business owner, an advocate speaking in public comment
  or a public hearing) ask for or against something on this topic? Officials, staff, consultants and an applicant
  presenting its own item are not the public. Concerns, questions or facts with no ask are not a side. Staff or an
  official reporting what residents said is not a side.
- vote: do the elected officials take a yes/no vote (a motion and a vote, a roll call, a consent agenda item named as
  on this topic) on something on this topic? A vote only to table, continue or refer counts. Discussion with no vote
  does not.
A passing mention, a topic named in a list of unrelated items, or a word used in another sense is neither.
When you are unsure, answer yes: a missed meeting costs more than a wasted read.

For each yes, give: topic_id (exactly as listed), kind (public_side or vote), t (the [..] time of the line you quote,
written as in the captions), and quote (4 to 25 consecutive words copied exactly from that one line, no changes): the
words where the speaker asks for or against it, or where the vote is taken. A topic can have one public_side row and
one vote row. List nothing for a topic with neither. Use only what the captions say.

Return ONLY one JSON object, no markdown fences: {{"topics": [{{"topic_id": str, "kind": str, "t": str, "quote": str}}]}}
An empty list means no topic has a public side or a vote."""


def build_system_blocks() -> list[dict[str, Any]]:
    """:func:`build_system` as one block marked ``cache_control`` (the cached prefix). Keep anything that varies out."""
    return [
        {"type": "text", "text": build_system(), "cache_control": {"type": "ephemeral"}}
    ]


def build_user(captions: str) -> str:
    return f"Captions:\n{captions}"


def parse_reply(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in the reply")
    data = json.loads(cleaned[start : end + 1])
    if not isinstance(data, dict) or not isinstance(data.get("topics"), list):
        raise ValueError("the reply has no topics list")  # noqa: TRY004 - callers catch ValueError
    return data


def check_topics(
    data: dict[str, Any], index: CaptionIndex, valid: Sequence[str]
) -> tuple[list[dict], list[dict]]:
    """Split the model's yes answers into ``(kept, unverified)``. Kept: a known topic, a kind v2 asks for
    (:data:`ASKED_KINDS`), and a quote that is in the captions (``t_sec`` is the line the quote begins in, found by
    code, not the model's time). One per topic and kind. Any other row the model listed (a quote not found, a topic id
    it misspelled, a kind it wasn't asked for, a malformed entry) is unverified, so the meeting is still read: a yes is
    never dropped into a skip."""
    kept: list[dict] = []
    unverified: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for row in data.get("topics") or []:
        if not isinstance(row, dict):
            unverified.append(
                {"topic_id": None, "kind": None, "quote": str(row), "t_sec": None}
            )
            continue
        kind = row.get("kind") if isinstance(row.get("kind"), str) else None
        if not isinstance(row.get("topic_id"), str):
            row = {**row, "topic_id": None}
        if (row.get("topic_id"), kind) in seen:
            continue
        quote = str(row.get("quote") or "").strip()
        known = row.get("topic_id") in valid and kind in ASKED_KINDS
        t_sec = index.find(quote) if known else None
        if t_sec is None:
            unverified.append(
                {
                    "topic_id": row.get("topic_id"),
                    "kind": kind,
                    "quote": quote,
                    "t_sec": parse_stamp(row.get("t")),
                }
            )
            continue
        seen.add((row["topic_id"], kind))
        kept.append(
            {"topic_id": row["topic_id"], "kind": kind, "quote": quote, "t_sec": t_sec}
        )
    return kept, unverified


def decide(kept: Sequence[dict], unverified: Sequence[dict]) -> str:
    """``read`` when any topic is yes, and also when the model said yes but no quote could be verified."""
    return "read" if kept or unverified else "skip"


# --- Cost --------------------------------------------------------------------------------------------------------


def worst_case_usd(model: str, tokens: int, prefix_tokens: int, retries: int) -> float:
    from llm.claude import meeting_pass2 as p2

    one = p2.estimate_usd(
        model, tokens, output_tokens=MAX_OUTPUT_TOKENS, cache_write_tokens=prefix_tokens
    )
    return round((1 + retries) * one, 5)


RETRIES = 1


# --- The paid call -----------------------------------------------------------------------------------------------


def call_screen(
    client: Any,
    model: str,
    system: list[dict[str, Any]],
    user_text: str,
    video_id: str,
    prompt_tokens: int,
    prefix_tokens: int,
    pending: Any,
    effort: str = "low",
) -> dict[str, Any]:
    """One screen call with the retry rules of the Pass 2 call: a request refused with a retryable status (not billed)
    is retried; a dropped connection or an empty or unparseable reply is retried once. Every attempt that may have been
    billed is counted (actual usage, else its worst case). Returns ``text``, ``cost_usd``, ``error``."""
    import anthropic

    from llm.claude import meeting_pass2 as p2
    from llm.claude.text_client import call_claude_analysis
    from llm.gemini.audio_extract import (
        CLAUDE_RETRIES,
        CLAUDE_RETRY_STATUSES,
        CLAUDE_RETRY_WAIT_S,
        _refused_before_output,
    )
    from llm.usage.calls import record_llm_call

    total = 0.0
    text, error = "", None
    same_model_retries = 0
    refusals = 0
    while True:
        usage, error, refused = None, None, False
        text = ""
        pending.sent()
        try:
            result = call_claude_analysis(
                model=model,
                system=system,
                user_text=user_text,
                max_tokens=MAX_OUTPUT_TOKENS,
                effort=effort,
                cache=False,
                max_prompt_tokens=0,  # the caller counted the prompt already
                client=client,
            )
            text, usage = result.text, result.usage
        except anthropic.APIError as err:
            error = f"{type(err).__name__}: {getattr(err, 'message', err)}"
            refused = _refused_before_output(err)
            if refused:
                pending.settled()
                if (
                    getattr(err, "status_code", None) in CLAUDE_RETRY_STATUSES
                    and refusals < CLAUDE_RETRIES
                ):
                    refusals += 1
                    logger.warning("{} refused ({}); retrying", model, error)
                    time.sleep(CLAUDE_RETRY_WAIT_S * refusals)
                    continue
        except Exception as err:  # noqa: BLE001 - refusal, truncation or empty answer: keep what it cost
            error = f"{type(err).__name__}: {err}"
            usage = getattr(err, "usage", None)
            text = getattr(err, "text", "") or ""
        cost = p2.cost_usd(model, usage)
        if (
            cost is None and not refused
        ):  # no usable usage: count the attempt at its worst case, never at $0
            cost = p2.estimate_usd(
                model,
                prompt_tokens,
                output_tokens=MAX_OUTPUT_TOKENS,
                cache_write_tokens=prefix_tokens,
            )
        if not refused:
            total += cost or 0.0
            pending.settled(cost if cost is not None else pending.worst_usd)
        try:
            record_llm_call(
                provider="anthropic",
                model=model,
                usage=usage,
                is_ok=error is None,
                error_type=error.split(":")[0] if error else None,
                api_mode="interactive",
                stage="topic_screen",
                video_id=video_id,
            )
        except Exception as exc:  # noqa: BLE001 - usage logging must never lose the paid reply
            logger.warning("Usage row not written: {}", exc)
        if refused:
            break
        bad = error is not None
        if not bad:
            try:
                parse_reply(text)
            except ValueError:
                bad = True
                error = "unparseable reply"
        if (
            bad
            and same_model_retries < RETRIES
            and (error == "unparseable reply" or _is_retryable(error))
        ):
            same_model_retries += 1
            logger.warning("{} attempt failed ({}); retrying once", model, error)
            continue
        break
    return {"text": text, "cost_usd": round(total, 5), "error": error}


def _is_retryable(error: str | None) -> bool:
    return bool(error) and any(
        k in error
        for k in (
            "APIConnectionError",
            "APITimeoutError",
            "RemoteProtocolError",
            "Empty response",
            "Transport",
        )
    )


# --- The warehouse -----------------------------------------------------------------------------------------------


def load_cues(
    video_ids: Sequence[str], database_url: str | None = None
) -> dict[str, list[tuple[float, str]]]:
    """Timed caption cues from ``bronze.bronze_event_youtube_transcript.segments`` (read-only)."""
    import psycopg2

    from llm.typesafe.screen_transcripts import _database_url

    out: dict[str, list[tuple[float, str]]] = {}
    conn = psycopg2.connect(_database_url(database_url or ""))
    try:
        with conn.cursor() as cur:
            cur.execute(
                "select video_id, segments from bronze.bronze_event_youtube_transcript "
                "where video_id = any(%s) and segments is not null",
                (list(video_ids),),
            )
            for vid, segs in cur.fetchall():
                cues = [
                    (float(c["start"]), c.get("text") or "")
                    for c in segs or []
                    if c.get("start") is not None
                ]
                if cues:
                    out[vid] = cues
    finally:
        conn.close()
    return out


# --- The run -----------------------------------------------------------------------------------------------------


def _cache_dir(video_id: str) -> Path:
    from llm.gemini.audio_extract import _cache_dir as cache_dir

    return cache_dir(video_id)


def screen_meeting(
    video_id: str,
    cues: Sequence[tuple[float, str]],
    *,
    client: Any,
    count_client: Any,
    model: str,
    cap_usd: float,
    spent_usd: float,
    effort: str = "low",
) -> dict[str, Any]:
    """One meeting's output row. Raises ``CapReached`` before any call that could pass the cap."""
    from llm.claude.text_client import (
        ClaudeCountTokensError,
        ClaudePromptTooLongError,
        guard_prompt_length,
    )
    from llm.gemini.audio_extract import PendingRequests

    base = {"video_id": video_id, "model": model, "prompt_version": PROMPT_VERSION}
    lines = caption_lines(cues)
    if not lines:
        return {
            **base,
            "decision": "read",
            "topics": [],
            "cost_usd": 0.0,
            "note": "no captions",
        }
    out_dir = _cache_dir(video_id)
    saved = out_dir / f"{PROMPT_VERSION}-{model}-row.json"
    if saved.exists():
        row = json.loads(saved.read_text())
        row["cost_usd"] = (
            0.0  # paid in an earlier run; counted from its pending/row record then
        )
        row["note"] = "reused saved screen"
        return row

    import anthropic

    system = build_system_blocks()
    user_text = build_user(render_captions(lines))
    try:
        tokens = (
            guard_prompt_length(
                count_client,
                model=model,
                system=system,
                user_text=user_text,
                max_prompt_tokens=MAX_PROMPT_TOKENS,
            )
            or 0
        )
    except ClaudePromptTooLongError as err:
        return {
            **base,
            "decision": "read",
            "topics": [],
            "cost_usd": 0.0,
            "note": f"captions too long to screen: {err}",
        }
    except (ClaudeCountTokensError, anthropic.APIError) as err:
        return {
            **base,
            "decision": "read",
            "topics": [],
            "cost_usd": 0.0,
            "note": f"not screened: {err}",
        }
    prefix = min(tokens, len(system[0]["text"]) // 2)
    worst = worst_case_usd(model, tokens, prefix, RETRIES)
    if spent_usd + worst > cap_usd:
        raise CapReached(
            f"worst case ${worst:.4f} plus ${spent_usd:.4f} spent is over the cap ${cap_usd:.2f}"
        )
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    from llm.claude import meeting_pass2 as p2

    pending = PendingRequests(
        out_dir / f"{PROMPT_VERSION}-{stamp}-pending.json",
        p2.estimate_usd(
            model, tokens, output_tokens=MAX_OUTPUT_TOKENS, cache_write_tokens=prefix
        ),
    )
    res = call_screen(
        client, model, system, user_text, video_id, tokens, prefix, pending, effort
    )
    if res["text"]:
        (out_dir / f"{PROMPT_VERSION}-{stamp}-reply.txt").write_text(res["text"])
    index = CaptionIndex(lines)
    kept: list[dict] = []
    unverified: list[dict] = []
    note = None
    try:
        kept, unverified = check_topics(parse_reply(res["text"]), index, topic_ids())
    except ValueError:
        note = res["error"] or "unusable reply; read to be safe"
        decision = "read"
    else:
        decision = decide(kept, unverified)
        if res["error"]:  # a failed call is never a skip, even if its text parses
            decision = "read"
            note = res["error"]
        elif unverified and not kept:
            note = "yes with no quote found in the captions; read to be safe"
    row = {
        **base,
        "decision": decision,
        "topics": kept,
        "cost_usd": res["cost_usd"],
        "prompt_tokens": tokens,
    }
    if unverified:
        row["unverified"] = unverified
    if note:
        row["note"] = note
    if res["error"] and not res["cost_usd"] and not res["text"]:
        # every attempt was refused (not billed): nothing to keep, so a rerun screens it instead of reusing a `read`
        pending.clear()
        return row
    saved.write_text(json.dumps(row, indent=1, ensure_ascii=False))
    pending.clear()  # the row now records the cost
    return row


def spent_on_disk(video_ids: Sequence[str], model: str) -> float:
    """Dollars already paid, or possibly paid, for screening these meetings under this prompt version, from disk.

    Each saved row counts its ``cost_usd`` once; each leftover ``*-pending.json`` of this screen (a crash between the
    call and the saved row) counts its unsettled requests at their worst case plus what settled calls cost, as
    :func:`llm.gemini.audio_extract.pending_on_disk` does. An unreadable reservation stops the run: a cap never guesses
    low."""
    total = 0.0
    for vid in video_ids:
        out_dir = _cache_dir(vid)
        saved = out_dir / f"{PROMPT_VERSION}-{model}-row.json"
        if saved.exists():
            try:
                total += float(json.loads(saved.read_text()).get("cost_usd") or 0)
            except (OSError, ValueError, TypeError, AttributeError) as err:
                raise RuntimeError(
                    f"unreadable saved screen row {saved}: {err}"
                ) from err
        for f in out_dir.glob(f"{PROMPT_VERSION}-*-pending.json"):
            try:
                rec = json.loads(f.read_text())
                total += int(rec.get("requests") or 0) * float(
                    rec.get("worst_usd_per_request") or 0
                )
                total += float(rec.get("paid_usd") or 0)
            except (OSError, ValueError, TypeError, AttributeError) as err:
                raise RuntimeError(
                    f"unreadable pending request file {f}: {err}"
                ) from err
    return round(total, 6)


class CapReached(RuntimeError):
    """The next call's worst case would pass ``--cap-usd``; nothing was sent."""


def run(
    ns: argparse.Namespace,
    *,
    client: Any = None,
    count_client: Any = None,
    cues_by_video: dict | None = None,
) -> int:
    """Screen each meeting in ``ns.meetings``; write rows to ``ns.out`` after every meeting.

    The cap covers these meetings in total, like ``audio_extract``: what earlier runs paid or may have paid for them
    (saved rows, leftover reservations) counts first, so a rerun never pays for them again out of the same cap.

    Exit codes: 0 every meeting screened; 2 stopped at the cap with meetings left (they are not in the output)."""
    meetings = json.loads(Path(ns.meetings).read_text())
    ids = list(
        dict.fromkeys(m if isinstance(m, str) else m["video_id"] for m in meetings)
    )
    if cues_by_video is None:
        cues_by_video = load_cues(ids, getattr(ns, "database_url", None))
    if client is None:
        import anthropic

        client = anthropic.Anthropic(
            max_retries=0
        )  # no SDK retries on the paid call: they would go uncounted
        count_client = anthropic.Anthropic(max_retries=2)  # counting tokens is free
    count_client = count_client or client
    rows: list[dict[str, Any]] = []
    spent = spent_on_disk(ids, ns.model)
    if spent:
        logger.info(
            "${:.4f} already spent or reserved on these meetings counts against the cap",
            spent,
        )
    out = Path(ns.out)
    for n, vid in enumerate(ids, 1):
        try:
            row = screen_meeting(
                vid,
                cues_by_video.get(vid, []),
                client=client,
                count_client=count_client,
                model=ns.model,
                cap_usd=ns.cap_usd,
                spent_usd=spent,
                effort=ns.effort,
            )
        except CapReached as err:
            logger.error("Stopped at {} of {}: {}", n - 1, len(ids), err)
            out.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
            return 2
        spent += row.get("cost_usd") or 0.0
        rows.append(row)
        out.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
        logger.info(
            "{}/{} {} -> {} (${:.4f})",
            n,
            len(ids),
            vid,
            row["decision"],
            row.get("cost_usd") or 0.0,
        )
    skipped = sum(1 for r in rows if r["decision"] == "skip")
    logger.success(
        "Screen: {} read, {} skip of {}; ${:.4f} spent on these meetings in total",
        len(rows) - skipped,
        skipped,
        len(rows),
        spent,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m llm.claude.topic_screen",
        description="Screen each meeting's captions on Haiku 5.5 for a public side or a yes/no vote on a Tier 1 topic: "
        "read or skip.",
    )
    ap.add_argument(
        "--meetings",
        required=True,
        help="JSON list of video ids or objects with video_id",
    )
    ap.add_argument("--out", required=True, help="JSON file for the rows")
    ap.add_argument(
        "--cap-usd",
        type=float,
        required=True,
        help="most these meetings may cost in total (earlier runs' saved rows and reservations count), worst case "
        "reserved per call",
    )
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--effort", default="low")
    ap.add_argument("--database-url", default=None)
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
