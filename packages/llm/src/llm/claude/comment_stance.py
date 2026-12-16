"""Who spoke in a public comment, which side they took on the topic question, and what they asked (#2990).

The keyword rules behind ``meeting_comment.is_public_comment`` flag officials, staff and applicants as the public (36%
right on the 184 hand labels of #2967), and give a clear side for 15% of real public comments. A Haiku pilot (owner-
approved, 2026-12-09) reached 92% on who spoke and a clear side for 64%. This module is that classifier as a package
CLI: one text-only call per comment segment, with the topic question and up to 30 seconds of context before it.

Code checks every answer before it is kept (:func:`check_answer`):

- ``is_public_member`` must be ``yes``, ``no`` or ``unsure``, and ``side`` one of :data:`SIDES`; anything else is
  rejected and the segment is retried on the next run;
- ``side_evidence`` is kept only when its words are found, in order, in the segment's own text (never the context);
  the stored quote is the segment's text for that span. A quote that isn't there is dropped and logged;
- ``question_text`` is the speaker's own question, paraphrased. One holding a bracket (a ``[name]`` redaction), an
  email address or a phone number is dropped, and so is the question when ``asks_own_question`` is false;
- a speaker who isn't a member of the public keeps the answer, but ``side`` is forced to ``no_position``: only the
  public's side is counted.

Input is a JSON Lines file of segments (``comment_segment_id``, ``text``, ``context_before``, ``topic_question``), as
the docs page's SQL exports them from ``public.meeting_comment``. Each checked answer is one JSON line in
``--out-dir`` (default ``data/cache/comment_stance/``), shaped like ``bronze.bronze_meeting_comment_stance_llm``. A
segment already classified under this :data:`PROMPT_VERSION` is never sent again.

Cost: ``--dry-run`` sends nothing and prints the expected and worst-case cost (characters / 3.5 per token). A real run
needs ``--cap-usd``: each call's worst case is checked against the cap together with what this run already paid. The
full run waits for the owner's explicit yes (AGENTS.md, paid compute).

Usage::

    python -m llm.claude.comment_stance classify --segments segments.jsonl --dry-run
    python -m llm.claude.comment_stance classify --segments segments.jsonl --cap-usd 0.05 --limit 20
    python -m llm.claude.comment_stance score --labels labels.jsonl          # the 184-label eval, on saved answers
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

#: Changes whenever the prompt, the answer schema or the checks change; the eval is re-run for each (docs page).
PROMPT_VERSION = "comment-stance-v1"
DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_OUT_DIR = Path("data/cache/comment_stance")
MAX_OUTPUT_TOKENS = 400
#: Typical output of one answer (the pilot: 13,556 output tokens for 190 calls), for the expected cost.
TYPICAL_OUTPUT_TOKENS = 75
CONTEXT_CHARS = 600  # about 30 s of speech before the segment
SEGMENT_CHARS = 4_000

PUBLIC = ("yes", "no", "unsure")
SIDES = ("for", "against", "conditional", "concerns_only", "no_position")
QUOTE_MIN_WORDS = 3
QUOTE_MAX_WORDS = 40

_PRIVATE = re.compile(r"\[|\]|@|\b\d{3}[-. ]\d{3}[-. ]\d{4}\b")

SYSTEM = f"""You read one public-comment segment from a local government meeting transcript.

Answer three things about the speaker of the SEGMENT (the CONTEXT before it is only there to help you understand it):
1. is_public_member: "yes" if they speak as a member of the public (a resident, a business owner, an advocate speaking
   at public comment); "no" if they are an official, staff, an applicant or their agent presenting, or the chair running
   the meeting; "unsure" if you can't tell.
2. side: their position on the TOPIC QUESTION, one of {", ".join(SIDES)}. "conditional" means for it only with
   conditions; "concerns_only" means they raise concerns without taking a side. side_evidence: the shortest exact
   quote from the SEGMENT (3 to 40 words) that shows it, or null.
3. asks_own_question: true if the speaker asks a question of their own. question_text: that question paraphrased in
   one short plain sentence with no names of people, or null.

Never guess a person's health, religion, ethnicity, immigration status or other sensitive trait, and never name anyone.
Reply with JSON only: {{"is_public_member": ..., "topic_text": "<the topic in 2-5 words>", "side": ...,
"side_evidence": ..., "asks_own_question": ..., "question_text": ...}}"""


@dataclass(frozen=True)
class Segment:
    comment_segment_id: str
    text: str
    context_before: str
    topic_question: str


def load_segments(path: Path) -> list[Segment]:
    """Segments from a JSON Lines file; a line missing its id, text or question is skipped and logged."""
    out: list[Segment] = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        sid, text, question = (
            row.get("comment_segment_id"),
            row.get("text"),
            row.get("topic_question"),
        )
        if not sid or not (text or "").strip() or not (question or "").strip():
            logger.warning(
                "line {}: needs comment_segment_id, text and topic_question; skipped", n
            )
            continue
        out.append(
            Segment(
                str(sid), str(text), str(row.get("context_before") or ""), str(question)
            )
        )
    return out


def build_user(seg: Segment) -> str:
    context = seg.context_before[-CONTEXT_CHARS:]
    return (
        f"TOPIC QUESTION: {seg.topic_question.strip()}\n\n"
        f"CONTEXT (before the segment):\n{context.strip() or '(none)'}\n\n"
        f"SEGMENT:\n{seg.text[:SEGMENT_CHARS].strip()}"
    )


def parse_reply(text: str) -> dict[str, Any]:
    """The JSON object in a reply (a ```json fence is allowed); raises ``ValueError`` when there is none."""
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not m:
        raise ValueError("no JSON object in the reply")
    data = json.loads(m.group(0))
    if not isinstance(data, dict):
        raise ValueError("the reply is not a JSON object")  # noqa: TRY004 - classify() retries any ValueError
    return data


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower())


def find_verbatim(quote: str, text: str) -> str | None:
    """The span of ``text`` whose words are ``quote``'s words in order (case and punctuation aside), else None."""
    want = _words(quote)
    if not (QUOTE_MIN_WORDS <= len(want) <= QUOTE_MAX_WORDS):
        return None
    spans = [
        (m.group(0).lower(), m.start(), m.end())
        for m in re.finditer(r"[A-Za-z0-9']+", text)
    ]
    for i in range(len(spans) - len(want) + 1):
        if all(spans[i + k][0] == w for k, w in enumerate(want)):
            return text[spans[i][1] : spans[i + len(want) - 1][2]]
    return None


def check_answer(
    data: dict[str, Any], seg: Segment
) -> tuple[dict[str, Any], list[str]]:
    """The answer as stored, and what was dropped. Raises ``ValueError`` for an answer that can't be kept at all."""
    dropped: list[str] = []
    public = str(data.get("is_public_member") or "").strip().lower()
    side = str(data.get("side") or "").strip().lower()
    if public not in PUBLIC:
        raise ValueError(f"is_public_member {public!r} is not one of {PUBLIC}")
    if side not in SIDES:
        raise ValueError(f"side {side!r} is not one of {SIDES}")
    if public != "yes" and side != "no_position":
        dropped.append(f"side {side} (speaker is_public_member={public})")
        side = "no_position"
    evidence = data.get("side_evidence")
    kept_evidence = None
    if side != "no_position" and isinstance(evidence, str) and evidence.strip():
        kept_evidence = find_verbatim(evidence, seg.text)
        if kept_evidence is None:
            dropped.append("side_evidence not found in the segment")
    asks = data.get("asks_own_question") is True
    question = data.get("question_text")
    question = (
        question.strip() if isinstance(question, str) and question.strip() else None
    )
    if question and not asks:
        dropped.append("question_text without asks_own_question")
        question = None
    if question and _PRIVATE.search(question):
        dropped.append("question_text holds a redaction, email or phone number")
        question = None
    topic = data.get("topic_text")
    return (
        {
            "is_public_member": public,
            "topic_text": topic.strip()[:120]
            if isinstance(topic, str) and topic.strip()
            else None,
            "side": side,
            "side_evidence": kept_evidence,
            "asks_own_question": asks,
            "question_text": question,
        },
        dropped,
    )


def classified_ids(out_dir: Path) -> set[str]:
    """Segments already classified under :data:`PROMPT_VERSION`, from the JSON lines on disk."""
    done: set[str] = set()
    for f in sorted(Path(out_dir).glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if row.get("prompt_version") == PROMPT_VERSION:
                    done.add(str(row["comment_segment_id"]))
    return done


def estimate_tokens(seg: Segment) -> int:
    return int((len(SYSTEM) + len(build_user(seg))) / 3.5) + 20


def usd(model: str, input_tokens: int, output_tokens: int) -> float:
    from llm.claude import meeting_pass2 as p2

    return p2.estimate_usd(model, input_tokens, output_tokens=output_tokens)


class CapReached(RuntimeError):
    """The next call's worst case would pass ``--cap-usd``; nothing was sent."""


def _default_call(model: str, system: str, user_text: str) -> Any:
    from llm.claude.text_client import call_claude_text

    return call_claude_text(
        model=model,
        system=system,
        user_text=user_text,
        max_tokens=MAX_OUTPUT_TOKENS,
        effort="low",
    )


def classify(
    segments: Sequence[Segment],
    out_dir: Path,
    *,
    model: str = DEFAULT_MODEL,
    cap_usd: float,
    limit: int | None = None,
    call: Callable[[str, str, str], Any] = _default_call,
) -> dict[str, Any]:
    """Classify the segments not yet done, one call each, stopping before a call whose worst case passes ``cap_usd``.

    ``call(model, system, user_text)`` returns an object with ``text``, ``input_tokens`` and ``output_tokens`` (a
    :class:`llm.claude.text_client.ClaudeTextResult`). Each kept answer is appended to today's JSON Lines file.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    done = classified_ids(out_dir)
    todo = [s for s in segments if s.comment_segment_id not in done][: limit or None]
    out_path = out_dir / f"{PROMPT_VERSION}-{datetime.now(UTC):%Y%m%d}.jsonl"
    spent = 0.0
    kept = rejected = 0
    tokens_in = tokens_out = 0
    for seg in todo:
        worst = usd(model, estimate_tokens(seg), MAX_OUTPUT_TOKENS)
        if spent + worst > cap_usd:
            logger.warning(
                "Stopping before {}: ${:.4f} spent, next worst case ${:.4f}, cap ${:.2f}",
                seg.comment_segment_id,
                spent,
                worst,
                cap_usd,
            )
            break
        res = call(model, SYSTEM, build_user(seg))
        t_in, t_out = int(res.input_tokens or 0), int(res.output_tokens or 0)
        cost = usd(model, t_in, t_out)
        spent += cost
        tokens_in += t_in
        tokens_out += t_out
        try:
            answer, dropped = check_answer(parse_reply(res.text), seg)
        except ValueError as err:
            rejected += 1
            logger.warning(
                "{}: answer rejected ({}); it is asked again next run",
                seg.comment_segment_id,
                err,
            )
            continue
        if dropped:
            logger.info("{}: dropped {}", seg.comment_segment_id, "; ".join(dropped))
        row = {
            "comment_segment_id": seg.comment_segment_id,
            "prompt_version": PROMPT_VERSION,
            "model": model,
            **answer,
            "input_tokens": t_in,
            "output_tokens": t_out,
            "cost_usd": round(cost, 6),
            "classified_at": datetime.now(UTC).isoformat(),
        }
        with out_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        kept += 1
    summary = {
        "prompt_version": PROMPT_VERSION,
        "already_done": len(done),
        "sent": kept + rejected,
        "kept": kept,
        "rejected": rejected,
        "input_tokens": tokens_in,
        "output_tokens": tokens_out,
        "spent_usd": round(spent, 6),
        "out_file": str(out_path),
    }
    logger.success(
        "Classified {kept} segment(s), {rejected} rejected, ${spent_usd:.4f}", **summary
    )
    return summary


def dry_run(
    segments: Sequence[Segment], out_dir: Path, model: str = DEFAULT_MODEL
) -> dict[str, Any]:
    """What a run would send and cost; nothing is sent."""
    done = classified_ids(out_dir) if out_dir.exists() else set()
    todo = [s for s in segments if s.comment_segment_id not in done]
    tokens = sum(estimate_tokens(s) for s in todo)
    return {
        "prompt_version": PROMPT_VERSION,
        "segments": len(todo),
        "already_done": len(segments) - len(todo),
        "input_tokens_estimate": tokens,
        "expected_usd": round(usd(model, tokens, TYPICAL_OUTPUT_TOKENS * len(todo)), 4),
        "worst_case_usd": round(usd(model, tokens, MAX_OUTPUT_TOKENS * len(todo)), 4),
    }


def _rate(hits: int, total: int) -> float | None:
    return round(hits / total, 3) if total else None


def score(
    labels: Iterable[dict[str, Any]], answers: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Compare saved answers with hand labels (``comment_segment_id``, ``is_public_member`` yes/no, ``side``).

    Public member: accuracy, precision and recall of "yes" ("unsure" counts as not yes). Side: agreement on the labels'
    real public comments, and the share of them with a clear side (for, against or conditional)."""
    tp = fp = fn = tn = 0
    side_total = side_agree = clear = 0
    missing = 0
    for lab in labels:
        ans = answers.get(str(lab["comment_segment_id"]))
        if ans is None:
            missing += 1
            continue
        truth = str(lab.get("is_public_member")).lower() == "yes"
        said = ans.get("is_public_member") == "yes"
        tp += truth and said
        fp += (not truth) and said
        fn += truth and not said
        tn += (not truth) and not said
        if truth and lab.get("side"):
            side_total += 1
            side_agree += ans.get("side") == lab["side"]
            clear += ans.get("side") in ("for", "against", "conditional")
    n = tp + fp + fn + tn
    return {
        "prompt_version": PROMPT_VERSION,
        "labelled": n,
        "missing_answers": missing,
        "public_accuracy": _rate(tp + tn, n),
        "public_precision": _rate(tp, tp + fp),
        "public_recall": _rate(tp, tp + fn),
        "side_agreement": _rate(side_agree, side_total),
        "clear_side_share": _rate(clear, side_total),
    }


def load_answers(out_dir: Path) -> dict[str, dict[str, Any]]:
    """The latest answer per segment under :data:`PROMPT_VERSION`."""
    out: dict[str, dict[str, Any]] = {}
    for f in sorted(Path(out_dir).glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if row.get("prompt_version") == PROMPT_VERSION:
                    out[str(row["comment_segment_id"])] = row
    return out


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="python -m llm.claude.comment_stance", description=__doc__.split("\n\n")[0]
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser(
        "classify", help="classify comment segments (one Haiku call each)"
    )
    c.add_argument(
        "--segments",
        type=Path,
        required=True,
        help="JSON Lines of segments (see the docs page)",
    )
    c.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    c.add_argument("--model", default=DEFAULT_MODEL)
    c.add_argument("--limit", type=int)
    c.add_argument(
        "--cap-usd",
        type=float,
        help="stop before a call whose worst case would pass this",
    )
    c.add_argument(
        "--dry-run",
        action="store_true",
        help="print the expected and worst-case cost; send nothing",
    )
    s = sub.add_parser("score", help="score saved answers against hand labels")
    s.add_argument("--labels", type=Path, required=True)
    s.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    ns = ap.parse_args(argv)
    if ns.cmd == "score":
        labels = [
            json.loads(x)
            for x in ns.labels.read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]
        print(json.dumps(score(labels, load_answers(ns.out_dir)), indent=1))
        return 0
    segments = load_segments(ns.segments)
    if ns.dry_run:
        print(json.dumps(dry_run(segments, ns.out_dir, ns.model), indent=1))
        return 0
    if ns.cap_usd is None:
        ap.error("a real run needs --cap-usd (or use --dry-run)")
    summary = classify(
        segments, ns.out_dir, model=ns.model, cap_usd=ns.cap_usd, limit=ns.limit
    )
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
