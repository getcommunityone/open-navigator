"""Zero-cost local-embedding matcher mapping sitting official turns onto Boydstun
``topic_question_reason`` definitions (#5940).

Reads ``bronze.bronze_meeting_pass2_turn`` (``role = 'official'``, excluding any ``candidate`` roles)
and matches substantive spoken turns onto ``public.topic_question_reason`` using the existing local
embedding encoder (``llm.policy_questions.encoder``, ``all-MiniLM-L6-v2`` via ``transformers`` +
``torch``, $0 API cost).

Content safety & privacy:
- Excludes unsafe speech via ``api.content_safety.is_unsafe_speech`` (#4997).
- Excludes ``candidate`` roles and non-official speakers.
- Excludes short procedural chair boilerplate ("motion carries", "roll call", etc.).
- Scrubs email addresses and phone numbers from stored excerpts.
- Requires both cosine similarity >= ``min_score`` and side-margin >= ``min_margin`` over the
  strongest opposite-side reason on the same question so neutral or ambiguous turns are dropped.

Usage::

    python -m llm.policy_questions.match_official_frames --eval-check-set
    python -m llm.policy_questions.match_official_frames --dry-run --limit 200
    python -m llm.policy_questions.match_official_frames --min-score 0.35 --min-margin 0.08
"""

from __future__ import annotations

import argparse
import csv
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from loguru import logger

from llm.policy_questions import db, encoder

MATCHER_VERSION = "official-frames-v1"
BRONZE_TABLE = "bronze.bronze_official_turn_reason_match"
DEFAULT_SEED = Path("dbt_project/seeds/question_reason.csv")
DEFAULT_FAMILIES = Path("dbt_project/seeds/reason_family.csv")
DEFAULT_FRAMES = Path("dbt_project/seeds/policy_frame.csv")
DEFAULT_CHECK_SET = Path("packages/llm/src/llm/claude/side_reasons_check_set.tsv")
DEFAULT_MIN_SCORE = 0.35
DEFAULT_MIN_MARGIN = 0.08
DEFAULT_MIN_WORDS = 15
EXCERPT_MAX_CHARS = 400

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {BRONZE_TABLE} (
    video_id        text             NOT NULL,
    transcript_id   text             NOT NULL,
    turn_id         text             NOT NULL,
    speaker_label   text,
    speaker_name    text,
    start_seconds   integer,
    proposition_slug text            NOT NULL,
    side            text             NOT NULL,
    reason_id       text             NOT NULL,
    policy_frame_id text             NOT NULL,
    everyday_frame  text,
    match_score     double precision NOT NULL,
    margin_score    double precision NOT NULL,
    excerpt         text,
    model_name      text             NOT NULL,
    matcher_version text             NOT NULL,
    matched_at      timestamptz      NOT NULL DEFAULT now(),
    loaded_at       timestamptz      NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, transcript_id, turn_id, reason_id)
)
"""

COLS = (
    "video_id",
    "transcript_id",
    "turn_id",
    "speaker_label",
    "speaker_name",
    "start_seconds",
    "proposition_slug",
    "side",
    "reason_id",
    "policy_frame_id",
    "everyday_frame",
    "match_score",
    "margin_score",
    "excerpt",
    "model_name",
    "matcher_version",
    "matched_at",
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]\d{3}[-.\s]\d{4}\b")
_WORD_RE = re.compile(r"[A-Za-z0-9']+")

_PROCEDURAL_PATTERNS = (
    re.compile(r"\bmotion\s+(?:carries|passes|fails|is\s+seconded|to\s+adjourn|to\s+approve)\b", re.IGNORECASE),
    re.compile(r"\ball\s+(?:those\s+)?in\s+favor\b", re.IGNORECASE),
    re.compile(r"\b(?:call|calling)\s+the\s+roll\b|\broll\s+call\b", re.IGNORECASE),
    re.compile(r"\bpublic\s+hearing\s+is\s+(?:now\s+)?(?:open|closed)\b", re.IGNORECASE),
    re.compile(r"\bnext\s+item\s+on\s+(?:the\s+|our\s+)?agenda\b", re.IGNORECASE),
    re.compile(r"\bmeeting\s+(?:will\s+)?come\s+to\s+order\b|\bmeeting\s+(?:is\s+)?adjourned\b", re.IGNORECASE),
    re.compile(r"\bdo\s+i\s+hear\s+a\s+(?:motion|second)\b", re.IGNORECASE),
    re.compile(r"\bplease\s+state\s+your\s+name\s+(?:and\s+address\s+)?for\s+the\s+record\b", re.IGNORECASE),
    re.compile(r"\bthank\s+you[,.]?\s+(?:next\s+speaker|we\s+will\s+move\s+on)\b", re.IGNORECASE),
)


@dataclass(frozen=True)
class ReasonDef:
    reason_id: str
    proposition_slug: str
    side: str
    label: str
    include_rule: str
    policy_frame_id: str
    everyday_frame: str
    example_quote: str = ""


@dataclass(frozen=True)
class OfficialTurn:
    video_id: str
    transcript_id: str
    turn_id: str
    speaker_label: str | None
    speaker_name: str | None
    role: str | None
    start_seconds: int | None
    text: str
    allowed_propositions: frozenset[str] | None = None


def _is_unsafe(text: str) -> bool:
    """Exclude unsafe/explicit third-party text (#4997). Fails closed if safety module is unavailable."""
    try:
        from api.content_safety import is_unsafe_speech

        return bool(is_unsafe_speech(text))
    except ImportError:
        return True


def scrub_contact_details(text: str, max_chars: int = EXCERPT_MAX_CHARS) -> str:
    """Remove email addresses and phone numbers and clip cleanly to ``max_chars``."""
    cleaned = _EMAIL_RE.sub("[email]", text or "")
    cleaned = _PHONE_RE.sub("[phone]", cleaned)
    cleaned = " ".join(cleaned.split())
    if len(cleaned) <= max_chars:
        return cleaned
    clipped = cleaned[:max_chars].rsplit(" ", 1)[0].rstrip(" ,;:")
    return (clipped or cleaned[:max_chars]) + "..."


def is_eligible_official_turn(
    role: str | None,
    speaker_name: str | None,
    text: str | None,
    *,
    min_words: int = DEFAULT_MIN_WORDS,
) -> bool:
    """True only for safe, substantive sitting-official turns (excluding candidates and boilerplate)."""
    role_norm = (role or "").strip().lower()
    if role_norm != "official":
        return False
    if "candidate" in role_norm or "candidate" in (speaker_name or "").lower():
        return False
    if not text or not text.strip():
        return False
    if _is_unsafe(text):
        return False
    words = _WORD_RE.findall(text)
    if len(words) < min_words:
        return False
    # Skip turns that are predominantly chair/clerk procedure with few extra words.
    return not (len(words) <= 35 and any(rx.search(text) for rx in _PROCEDURAL_PATTERNS))


def reason_definition_text(r: ReasonDef) -> str:
    parts = [f"{r.proposition_slug} {r.side}: {r.label}.", r.include_rule]
    if r.example_quote:
        parts.append(r.example_quote)
    return " ".join(p.strip() for p in parts if p and p.strip())


def load_reasons_from_seeds(
    seed_path: Path = DEFAULT_SEED,
    families_path: Path = DEFAULT_FAMILIES,
    frames_path: Path = DEFAULT_FRAMES,
) -> list[ReasonDef]:
    """Load active Boydstun-framed ``topic_question_reason`` definitions directly from dbt seeds."""
    frame_label: dict[str, str] = {}
    with Path(frames_path).open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            frame_label[row["frame_id"]] = row["everyday_label"]
    fam_frame: dict[str, str] = {}
    with Path(families_path).open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            fam_frame[row["family_slug"]] = row["policy_frame_id"]
    out: list[ReasonDef] = []
    with Path(seed_path).open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if (row.get("retired_on") or "").strip():
                continue
            pid = fam_frame.get(row["family_slug"], "other")
            out.append(
                ReasonDef(
                    reason_id=row["reason_id"],
                    proposition_slug=row["proposition_slug"],
                    side=row["side"],
                    label=row["label"],
                    include_rule=row["include_rule"],
                    policy_frame_id=pid,
                    everyday_frame=frame_label.get(pid, pid),
                    example_quote=(row.get("example_quote") or "").strip(),
                )
            )
    return out


def _normalize_rows(mat: np.ndarray) -> np.ndarray:
    arr = np.asarray(mat, dtype=np.float32)
    if arr.size == 0:
        return arr
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    return arr / norms


def match_turns_to_reasons(
    turns: Sequence[OfficialTurn],
    reasons: Sequence[ReasonDef],
    *,
    encode_fn: Callable[[list[str]], np.ndarray] = encoder.encode,
    min_score: float = DEFAULT_MIN_SCORE,
    min_margin: float = DEFAULT_MIN_MARGIN,
    min_words: int = DEFAULT_MIN_WORDS,
    top_k: int = 1,
    model_tag: str | None = None,
) -> list[dict[str, Any]]:
    """Embed reason definitions and eligible official turns locally, returning high-margin matches."""
    if not turns or not reasons:
        return []
    eligible = [
        t
        for t in turns
        if is_eligible_official_turn(t.role, t.speaker_name, t.text, min_words=min_words)
    ]
    if not eligible:
        return []

    reason_texts = [reason_definition_text(r) for r in reasons]
    turn_texts = [t.text for t in eligible]
    # Encode together so fallback TF-IDF/SVD shares one vector space (transformer ignores cross-item context).
    all_vecs = _normalize_rows(encode_fn(reason_texts + turn_texts))
    reason_vecs = all_vecs[: len(reasons)]
    turn_vecs = all_vecs[len(reasons) :]
    sims = turn_vecs @ reason_vecs.T

    by_prop: dict[str, list[int]] = {}
    for idx, r in enumerate(reasons):
        by_prop.setdefault(r.proposition_slug, []).append(idx)

    tag = model_tag or encoder.model_name()
    now_iso = datetime.now(UTC).isoformat()
    matches: list[dict[str, Any]] = []

    for i, t in enumerate(eligible):
        if t.allowed_propositions is not None:
            cand_idx = [
                idx
                for prop in t.allowed_propositions
                for idx in by_prop.get(prop, ())
            ]
        else:
            cand_idx = list(range(len(reasons)))
        if not cand_idx:
            continue

        row_scores = sims[i]
        ranked = sorted(cand_idx, key=lambda idx: float(row_scores[idx]), reverse=True)
        picked = 0
        for idx in ranked:
            if picked >= top_k:
                break
            score = float(row_scores[idx])
            if score < min_score:
                break
            r = reasons[idx]
            opp_scores = [
                float(row_scores[j])
                for j in by_prop.get(r.proposition_slug, ())
                if reasons[j].side != r.side
            ]
            best_opp = max(opp_scores) if opp_scores else 0.0
            margin = score - best_opp
            if margin < min_margin:
                continue
            matches.append(
                {
                    "video_id": t.video_id,
                    "transcript_id": t.transcript_id,
                    "turn_id": t.turn_id,
                    "speaker_label": t.speaker_label,
                    "speaker_name": t.speaker_name,
                    "start_seconds": t.start_seconds,
                    "proposition_slug": r.proposition_slug,
                    "side": r.side,
                    "reason_id": r.reason_id,
                    "policy_frame_id": r.policy_frame_id,
                    "everyday_frame": r.everyday_frame,
                    "match_score": round(score, 5),
                    "margin_score": round(margin, 5),
                    "excerpt": scrub_contact_details(t.text),
                    "model_name": tag,
                    "matcher_version": MATCHER_VERSION,
                    "matched_at": now_iso,
                }
            )
            picked += 1
    return matches


def evaluate_against_check_set(
    check_set_path: Path = DEFAULT_CHECK_SET,
    seed_path: Path = DEFAULT_SEED,
    families_path: Path = DEFAULT_FAMILIES,
    frames_path: Path = DEFAULT_FRAMES,
    *,
    encode_fn: Callable[[list[str]], np.ndarray] = encoder.encode,
    min_score: float = DEFAULT_MIN_SCORE,
    min_margin: float = DEFAULT_MIN_MARGIN,
) -> dict[str, Any]:
    """Offline blind precision check on ``side_reasons_check_set.tsv`` (zero API calls)."""
    reasons = load_reasons_from_seeds(seed_path, families_path, frames_path)
    gold_by_id: dict[str, tuple[str, set[str]]] = {}
    turns: list[OfficialTurn] = []
    with Path(check_set_path).open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            quote = (row.get("quote_served") or "").strip()
            prop = (row.get("proposition_slug") or "").strip()
            if row.get("gold_kind") != "reason" or not quote or not prop:
                continue
            sid = row["meeting_reading_side_id"]
            golds = {
                f"{prop}:{row['side']}:{g.strip()}"
                for g in (row.get("gold_reason_1") or "", row.get("gold_reason_2") or "")
                if g.strip()
            }
            if not golds:
                continue
            gold_by_id[sid] = (prop, golds)
            turns.append(
                OfficialTurn(
                    video_id=row.get("video_id") or "eval",
                    transcript_id="eval",
                    turn_id=sid,
                    speaker_label="S1",
                    speaker_name=None,
                    role="official",
                    start_seconds=0,
                    text=quote,
                    allowed_propositions=frozenset({prop}),
                )
            )
    preds = match_turns_to_reasons(
        turns,
        reasons,
        encode_fn=encode_fn,
        min_score=min_score,
        min_margin=min_margin,
        min_words=5,
        top_k=1,
    )
    hits = sum(1 for p in preds if p["reason_id"] in gold_by_id[p["turn_id"]][1])
    side_hits = sum(
        1
        for p in preds
        if any(g.split(":")[1] == p["side"] for g in gold_by_id[p["turn_id"]][1])
    )
    total_eval = len(turns)
    matched = len(preds)
    precision = (hits / matched) if matched else 0.0
    side_precision = (side_hits / matched) if matched else 0.0
    coverage = (matched / total_eval) if total_eval else 0.0
    return {
        "total_eval": total_eval,
        "matched": matched,
        "hits": hits,
        "precision": round(precision, 4),
        "side_precision": round(side_precision, 4),
        "coverage": round(coverage, 4),
        "min_score": min_score,
        "min_margin": min_margin,
        "model_name": encoder.model_name(),
    }


_LOAD_TURNS_SQL = """
    WITH latest AS (
        SELECT DISTINCT ON (video_id) video_id, transcript_id
        FROM bronze.bronze_meeting_pass2
        WHERE passed AND transcript_id IS NOT NULL
        ORDER BY video_id, run_at DESC, loaded_at DESC
    ),
    video_props AS (
        SELECT l.video_id, array_agg(DISTINCT q.proposition_slug) AS props
        FROM gold.topic_transcript_link l
        JOIN public.topic_question q ON q.topic_id = l.topic_id
        GROUP BY l.video_id
    )
    SELECT t.video_id, t.transcript_id, t.turn_id, t.speaker_label, t.speaker_name,
           t.role, t.start_seconds, t.turn_text, vp.props
    FROM bronze.bronze_meeting_pass2_turn t
    JOIN latest la ON la.video_id = t.video_id AND la.transcript_id = t.transcript_id
    JOIN video_props vp ON vp.video_id = t.video_id
    WHERE lower(coalesce(t.role, '')) = 'official'
      AND strpos(lower(coalesce(t.speaker_name, '')), 'candidate') = 0
      AND t.turn_text IS NOT NULL
"""

_LOAD_REASONS_SQL = """
    SELECT r.reason_id, r.proposition_slug, r.side, r.label, r.include_rule,
           r.policy_frame_id, r.everyday_frame, coalesce(r.example_quote, '')
    FROM public.topic_question_reason r
    WHERE r.is_active
    ORDER BY r.proposition_slug, r.side, r.display_order
"""


def build_load_turns_sql(
    *,
    limit: int = 0,
    min_words: int = DEFAULT_MIN_WORDS,
    skip_matched_videos: bool = False,
) -> tuple[str, tuple[Any, ...]]:
    """Build the SQL query and params for loading eligible official turns."""
    sql = _LOAD_TURNS_SQL
    params: list[Any] = []
    if min_words > 0:
        # Fast SQL pre-filter; Python is_eligible_official_turn applies the exact regex word check.
        sql += " AND array_length(regexp_split_to_array(btrim(t.turn_text), '[^A-Za-z0-9'']+'), 1) >= %s\n"
        params.append(int(min_words))
    if skip_matched_videos:
        sql += (
            f" AND NOT EXISTS (SELECT 1 FROM {BRONZE_TABLE} bm"
            " WHERE bm.video_id = t.video_id AND bm.transcript_id = t.transcript_id)\n"
        )
    sql += " ORDER BY t.video_id, t.turn_no\n"
    if limit > 0:
        sql += f" LIMIT {int(limit)}"
    return sql, tuple(params)


def _table_exists(conn, qualified_name: str) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", (qualified_name,))
        row = cur.fetchone()
    return bool(row and row[0])


def load_from_db(
    conn,
    *,
    limit: int = 0,
    min_words: int = DEFAULT_MIN_WORDS,
    skip_matched_videos: bool = False,
) -> tuple[list[OfficialTurn], list[ReasonDef]]:
    skip = skip_matched_videos and _table_exists(conn, BRONZE_TABLE)
    with conn.cursor() as cur:
        cur.execute(_LOAD_REASONS_SQL)
        reasons = [ReasonDef(*row) for row in cur.fetchall()]
        sql, params = build_load_turns_sql(
            limit=limit,
            min_words=min_words,
            skip_matched_videos=skip,
        )
        cur.execute(sql, params or None)
        turns = [
            OfficialTurn(
                video_id=r[0],
                transcript_id=r[1],
                turn_id=r[2],
                speaker_label=r[3],
                speaker_name=r[4],
                role=r[5],
                start_seconds=r[6],
                text=r[7],
                allowed_propositions=frozenset(r[8] or ()),
            )
            for r in cur.fetchall()
        ]
    return turns, reasons


def write_matches(conn, matches: Iterable[dict[str, Any]]) -> int:
    rows = [tuple(m[c] for c in COLS) for m in matches]
    with conn.cursor() as cur:
        cur.execute(CREATE_SQL)
    conn.commit()
    if not rows:
        return 0
    return db.upsert(
        conn,
        BRONZE_TABLE,
        COLS,
        rows,
        conflict_key="video_id,transcript_id,turn_id,reason_id",
    )


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m llm.policy_questions.match_official_frames",
        description="Zero-cost local-embedding matcher mapping sitting official turns onto topic_question_reason (#5940).",
    )
    ap.add_argument("--dry-run", action="store_true", help="Compute matches without writing to bronze.")
    ap.add_argument(
        "--eval-check-set",
        action="store_true",
        help="Run blind precision check on side_reasons_check_set.tsv ($0 API cost).",
    )
    ap.add_argument("--min-score", type=float, default=DEFAULT_MIN_SCORE)
    ap.add_argument("--min-margin", type=float, default=DEFAULT_MIN_MARGIN)
    ap.add_argument("--min-words", type=int, default=DEFAULT_MIN_WORDS)
    ap.add_argument("--top-k", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0, help="Cap official turns loaded (0 = all).")
    ap.add_argument(
        "--incremental",
        action="store_true",
        help="Skip video_ids that already have rows in bronze.bronze_official_turn_reason_match.",
    )
    ap.add_argument(
        "--chunk-videos",
        type=int,
        default=0,
        help="Embed and upsert in chunks of N videos (0 = all loaded turns at once).",
    )
    ap.add_argument("--database-url", default=None)
    args = ap.parse_args(argv)
    if args.chunk_videos < 0:
        ap.error("--chunk-videos must be >= 0")

    if args.eval_check_set:
        report = evaluate_against_check_set(
            min_score=args.min_score,
            min_margin=args.min_margin,
        )
        logger.info("Check-set evaluation: {}", report)
        return 0

    read_conn = db.connect(args.database_url)
    try:
        turns, reasons = load_from_db(
            read_conn,
            limit=args.limit,
            min_words=args.min_words,
            skip_matched_videos=args.incremental,
        )
    finally:
        read_conn.close()
    logger.info(
        "Loaded {:,} official turns and {:,} active reasons (min_words={}, incremental={})",
        len(turns),
        len(reasons),
        args.min_words,
        args.incremental,
    )
    if not turns or not reasons:
        logger.info("Nothing to match.")
        return 0

    def _chunk_turns_by_video(all_turns: Sequence[OfficialTurn], chunk_size: int) -> list[list[OfficialTurn]]:
        if chunk_size <= 0:
            return [list(all_turns)]
        by_video: dict[str, list[OfficialTurn]] = {}
        for t in all_turns:
            by_video.setdefault(t.video_id, []).append(t)
        vids = list(by_video.keys())
        return [
            [t for vid in vids[i : i + chunk_size] for t in by_video[vid]]
            for i in range(0, len(vids), chunk_size)
        ]

    chunks = _chunk_turns_by_video(turns, args.chunk_videos)
    total_matches = 0
    total_written = 0
    for idx, chunk in enumerate(chunks, 1):
        matches = match_turns_to_reasons(
            chunk,
            reasons,
            min_score=args.min_score,
            min_margin=args.min_margin,
            min_words=args.min_words,
            top_k=args.top_k,
        )
        total_matches += len(matches)
        chunk_vids = len({t.video_id for t in chunk})
        logger.info(
            "Chunk {}/{}: matched {:,} links across {:,} videos / {:,} turns (score>={}, margin>={}, model={})",
            idx,
            len(chunks),
            len(matches),
            chunk_vids,
            len(chunk),
            args.min_score,
            args.min_margin,
            encoder.model_name(),
        )
        if args.dry_run or not matches:
            continue
        write_conn = db.connect(args.database_url)
        try:
            written = write_matches(write_conn, matches)
            total_written += written
            logger.success("Chunk {}/{}: upserted {:,} rows into {}", idx, len(chunks), written, BRONZE_TABLE)
        finally:
            write_conn.close()
    if args.dry_run:
        logger.info("Dry run: {:,} matches found; nothing written.", total_matches)
    else:
        logger.success(
            "Finished {:,} chunk(s): matched {:,} links, upserted {:,} rows into {}",
            len(chunks),
            total_matches,
            total_written,
            BRONZE_TABLE,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
