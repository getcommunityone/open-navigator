"""Admin review of the Claude meeting reads: sides, votes and roles (#3106).

The owner checks a fixed sample of the reads one item at a time. The labels feed the
accuracy gates G5 (role), G7 (sides with quotes) and G8 (votes), which read
``bronze.bronze_read_label_review``.

    GET /api/admin/read-review/sets
    GET /api/admin/read-review/next?item_kind=
    PUT /api/admin/read-review/{item_kind}/{item_id}
    GET /api/admin/read-review/progress?item_kind=

Reads gold/bronze (admin only, nothing new is served publicly); the only write is the
review table, created on first use. Sampling is deterministic (md5), so the sets never
shift between visits. The blind fifth of each set hides the AI value.
"""

from __future__ import annotations

from datetime import UTC, datetime
from statistics import median
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.auth import require_admin
from api.routes.stats_neon import get_db_pool

admin_router = APIRouter(
    prefix="/admin/read-review",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)

tracer = trace.get_tracer(__name__)

REVIEW_TABLE = "bronze.bronze_read_label_review"
ItemKind = Literal["side", "vote", "role"]
Verdict = Literal["right", "wrong", "unsure"]
SAMPLE_SIZE = 100
# The lowest fifth of the 32-bit md5 prefix space is blind (2**32 / 5, rounded down).
BLIND_BELOW = 858993459

CREATE_REVIEW_SQL = f"""
CREATE TABLE IF NOT EXISTS {REVIEW_TABLE} (
    item_kind        text NOT NULL,
    item_id          text NOT NULL,
    field            text NOT NULL,
    ai_value         text,
    owner_value      text,
    verdict          text NOT NULL,
    was_blind        boolean NOT NULL,
    seconds_on_item  numeric,
    prompt_version   text,
    reviewed_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (item_kind, item_id, field)
)
"""

YES_NO = ["yes", "no"]
SIDE_CHOICES = ["for", "against", "asked_question", "no_side", "unclear"]
GROUP_CHOICES = ["public", "official", "staff", "unknown"]
RESULT_CHOICES = [
    "passed",
    "failed",
    "continued",
    "tabled",
    "withdrawn",
    "no_vote",
    "unclear",
]
ROLE_CHOICES = ["official", "public", "staff", "unknown"]

# field -> choices, per kind. An empty list means free text (the owner types the right value).
FIELD_CHOICES: dict[str, dict[str, list[str]]] = {
    "side": {
        "side": SIDE_CHOICES,
        "speaker_group": GROUP_CHOICES,
        "quote_supports_side": YES_NO,
    },
    "vote": {"result": RESULT_CHOICES, "motion_by": [], "ayes_nays_correct": YES_NO},
    "role": {"role": ROLE_CHOICES},
}

# Every set query returns the same columns:
# item_id, video_id, prompt_version, h, start_seconds, video_url, jurisdiction_id, state_code,
# turn_id, text, ai1, ai2, ai3 (the AI's values, in FIELD_CHOICES order), extra (text shown only when not blind).
_SIDE_SET = """
SELECT s.meeting_reading_side_id::text AS item_id, s.video_id, s.prompt_version,
       md5(s.video_id || s.meeting_reading_side_id::text) AS h,
       s.start_seconds::int AS start_seconds, s.video_url, s.jurisdiction_id, s.state_code,
       s.turn_id::text AS turn_id,
       s.quote AS text, s.side::text AS ai1, s.speaker_group::text AS ai2, 'yes'::text AS ai3,
       ('Speaker: ' || coalesce(s.speaker_display, s.speaker_label, '?')) AS extra
  FROM gold.meeting_reading_side s
"""

# Sample of SAMPLE_SIZE rows, equal share per stratum, topped up by md5 order when a stratum is small.
_STRATIFIED = """
WITH base AS (
  {base}
), ranked AS (
  SELECT b.*, row_number() OVER (PARTITION BY b.strat ORDER BY md5(b.h || 'pick')) AS rn,
         (SELECT {n} / greatest(count(DISTINCT strat), 1) FROM base) AS per
    FROM base b
), picked AS (SELECT * FROM ranked WHERE rn <= per),
fill AS (
  SELECT * FROM ranked WHERE rn > per ORDER BY md5(h || 'pick')
   LIMIT greatest({n} - (SELECT count(*) FROM picked), 0)
)
SELECT item_id, video_id, prompt_version, h, start_seconds, video_url, jurisdiction_id, state_code,
       turn_id, text, ai1, ai2, ai3, extra
  FROM (SELECT * FROM picked UNION ALL SELECT * FROM fill) x
"""

_VOTE_BASE = """
SELECT v.video_id || ':' || v.item_id::text AS item_id, v.video_id, v.prompt_version,
       md5(v.video_id || v.item_id::text) AS h,
       v.start_seconds::int AS start_seconds, v.video_url, v.jurisdiction_id, v.state_code,
       NULL::text AS turn_id,
       concat_ws(E'\\n', v.item_title, nullif(v.citation::text, ''), nullif('Type: ' || coalesce(v.legislation_type::text, ''), 'Type: ')) AS text,
       v.result::text AS ai1, v.motion_by::text AS ai2, 'yes'::text AS ai3,
       concat_ws(E'\\n', 'Seconded by: ' || nullif(v.second_by::text, ''),
                 'Ayes: ' || coalesce(v.ayes::text, '-') || '   Nays: ' || coalesce(v.nays::text, '-')
                 || '   Abstain: ' || coalesce(v.abstain::text, '-')) AS extra,
       coalesce(v.result::text, '') AS strat
  FROM gold.meeting_reading_vote v
"""

_ROLE_BASE = """
SELECT t.video_id || ':' || t.turn_id AS item_id, t.video_id, NULL::text AS prompt_version,
       md5(t.video_id || t.turn_id) AS h,
       t.start_seconds::int AS start_seconds,
       -- #2943: only a YouTube-shaped id becomes a watch link (an 'openpublica:<id>' key gets null, not a broken link).
       CASE WHEN t.video_id ~ '^[A-Za-z0-9_-]+$' THEN 'https://www.youtube.com/watch?v=' || t.video_id END AS video_url,
       mr.jurisdiction_id, mr.state_code, t.turn_id::text AS turn_id,
       t.turn_text AS text, t.role::text AS ai1, NULL::text AS ai2, NULL::text AS ai3,
       ('Speaker: ' || coalesce(t.speaker_name, t.speaker_label, '?')) AS extra,
       coalesce(t.role::text, '') AS strat
  FROM bronze.bronze_meeting_pass2_turn t
  LEFT JOIN (SELECT DISTINCT ON (video_id) video_id, jurisdiction_id, state_code
               FROM gold.meeting_reading ORDER BY video_id, read_at DESC) mr USING (video_id)
 WHERE t.turn_text IS NOT NULL AND t.role IN ('official', 'public', 'staff', 'unknown')
"""


def _set_sql(kind: str) -> str:
    """The fixed item set for a kind, as one query (no params)."""
    if kind == "side":
        return _SIDE_SET
    base = _VOTE_BASE if kind == "vote" else _ROLE_BASE
    return _STRATIFIED.format(base=base, n=SAMPLE_SIZE)


def _blind_sql(alias: str = "s") -> str:
    return f"(('x' || left({alias}.h, 8))::bit(32)::bigint < {BLIND_BELOW})"


# ---------------------------------------------------------------- models


class ReadReviewSetOut(BaseModel):
    item_kind: ItemKind
    total: int
    reviewed: int
    blind_total: int


class ReadReviewFieldOut(BaseModel):
    field: str
    ai_value: str | None = None
    choices: list[str]


class ReadReviewNextOut(BaseModel):
    item_kind: ItemKind
    item_id: str
    is_blind: bool
    video_url: str | None = None
    start_seconds: int | None = None
    jurisdiction_name: str | None = None
    state_code: str | None = None
    meeting_date: str | None = None
    text: str
    context_before: list[str]
    fields: list[ReadReviewFieldOut]


class ReadReviewFieldIn(BaseModel):
    field: str
    verdict: Verdict
    owner_value: str | None = Field(None, max_length=500)


class ReadReviewIn(BaseModel):
    fields: list[ReadReviewFieldIn] = Field(..., min_length=1)
    seconds_on_item: float | None = Field(None, ge=0, le=86400)


class ReadReviewProgressOut(BaseModel):
    reviewed: int
    total: int
    median_seconds: float | None = None
    agreement_by_field: dict[str, float]
    blind_agreement_by_field: dict[str, float]


# ---------------------------------------------------------------- helpers


async def _pool_conn_ctx() -> Any:
    try:
        return await get_db_pool()
    except ValueError as e:
        raise HTTPException(status_code=503, detail="Database not configured") from e


def _ai_values(kind: str, row: Any) -> dict[str, str | None]:
    names = list(FIELD_CHOICES[kind])
    return {name: row[f"ai{i + 1}"] for i, name in enumerate(names)}


def _video_link(url: str | None, start: int | None) -> str | None:
    """Open the video at ``start_seconds`` (YouTube ``&t=<int>s``)."""
    if not url:
        return None
    if start is None:
        return url
    return f"{url}{'&' if '?' in url else '?'}t={int(start)}s"


async def _context_before(conn: Any, kind: str, row: Any) -> list[str]:
    """The two turns before the item, oldest first."""
    if row["turn_id"] is not None:
        rows = await conn.fetch(
            """
            SELECT p.speaker_label, p.role, p.turn_text
              FROM bronze.bronze_meeting_pass2_turn p
              JOIN bronze.bronze_meeting_pass2_turn cur
                ON cur.video_id = p.video_id AND cur.turn_id = $2
             WHERE p.video_id = $1 AND p.turn_no < cur.turn_no
             ORDER BY p.turn_no DESC LIMIT 2
            """,
            row["video_id"],
            row["turn_id"],
        )
    else:
        rows = await conn.fetch(
            """
            SELECT speaker_label, role, turn_text
              FROM bronze.bronze_meeting_pass2_turn
             WHERE video_id = $1 AND start_seconds <= $2
             ORDER BY turn_no DESC LIMIT 2
            """,
            row["video_id"],
            row["start_seconds"] or 0,
        )
    return [
        f"{r['speaker_label'] or '?'} ({r['role'] or '?'}): {r['turn_text']}"
        for r in reversed(rows)
    ]


async def _meeting_info(
    conn: Any, row: Any
) -> tuple[str | None, str | None, str | None]:
    """Jurisdiction name, state code and the video's publish date (the closest date the warehouse has).

    Falls back to the meeting read's jurisdiction when the item row has none.
    """
    r = await conn.fetchrow(
        """
        WITH j AS (
          SELECT coalesce($2::text, (SELECT jurisdiction_id FROM gold.meeting_reading
                                      WHERE video_id = $1 AND jurisdiction_id IS NOT NULL LIMIT 1)) AS jid
        )
        SELECT (SELECT name FROM gold.jurisdictions, j WHERE jurisdiction_id = j.jid) AS jname,
               (SELECT state_code FROM gold.jurisdictions, j WHERE jurisdiction_id = j.jid) AS jstate,
               (SELECT published_at::date::text FROM gold.event_youtube_with_jurisdiction
                 WHERE video_id = $1 LIMIT 1) AS mdate
        """,
        row["video_id"],
        row["jurisdiction_id"],
    )
    return (r["jname"], r["jstate"], r["mdate"]) if r else (None, None, None)


async def _load_item(conn: Any, kind: str, item_id: str) -> Any:
    return await conn.fetchrow(
        f"SELECT s.*, {_blind_sql('s')} AS is_blind FROM ({_set_sql(kind)}) s WHERE s.item_id = $1",
        item_id,
    )


def _share(right: int, wrong: int) -> float | None:
    return round(right / (right + wrong), 4) if right + wrong else None


# ---------------------------------------------------------------- routes


@admin_router.get("/sets", response_model=list[ReadReviewSetOut])
async def list_sets() -> list[ReadReviewSetOut]:
    """One row per item kind: size of the set, items reviewed, blind items."""
    with tracer.start_as_current_span("admin.read_review.sets"):
        pool = await _pool_conn_ctx()
        out: list[ReadReviewSetOut] = []
        async with pool.acquire() as conn:
            await conn.execute(CREATE_REVIEW_SQL)
            for kind in ("side", "vote", "role"):
                r = await conn.fetchrow(
                    f"""
                    SELECT count(*) AS total,
                           count(*) FILTER (WHERE {_blind_sql("s")}) AS blind_total,
                           count(*) FILTER (WHERE EXISTS (
                               SELECT 1 FROM {REVIEW_TABLE} r
                                WHERE r.item_kind = $1 AND r.item_id = s.item_id)) AS reviewed
                      FROM ({_set_sql(kind)}) s
                    """,
                    kind,
                )
                out.append(
                    ReadReviewSetOut(
                        item_kind=kind,
                        total=r["total"],
                        reviewed=r["reviewed"],
                        blind_total=r["blind_total"],
                    )
                )
        return out


@admin_router.get(
    "/next",
    response_model=ReadReviewNextOut,
    responses={204: {"description": "Every item in the set is reviewed"}},
)
async def next_item(item_kind: Annotated[ItemKind, Query()]):
    """The next unreviewed item (md5 order, so blind items are scattered). 204 when done."""
    with tracer.start_as_current_span("admin.read_review.next") as span:
        span.set_attribute("item_kind", item_kind)
        pool = await _pool_conn_ctx()
        async with pool.acquire() as conn:
            await conn.execute(CREATE_REVIEW_SQL)
            row = await conn.fetchrow(
                f"""
                SELECT s.*, {_blind_sql("s")} AS is_blind
                  FROM ({_set_sql(item_kind)}) s
                 WHERE NOT EXISTS (SELECT 1 FROM {REVIEW_TABLE} r
                                    WHERE r.item_kind = $1 AND r.item_id = s.item_id)
                 ORDER BY s.h LIMIT 1
                """,
                item_kind,
            )
            if row is None:
                return Response(status_code=204)
            context = await _context_before(conn, item_kind, row)
            jname, jstate, mdate = await _meeting_info(conn, row)

        blind = bool(row["is_blind"])
        ai = _ai_values(item_kind, row)
        text = row["text"] or ""
        # A vote's tally and seconder are part of what the AI claims, so a blind vote hides them.
        if row["extra"] and (item_kind != "vote" or not blind):
            text = f"{text}\n\n{row['extra']}" if text else row["extra"]
        fields = [
            ReadReviewFieldOut(
                field=f, ai_value=None if blind else ai[f], choices=choices
            )
            for f, choices in FIELD_CHOICES[item_kind].items()
        ]
        return ReadReviewNextOut(
            item_kind=item_kind,
            item_id=row["item_id"],
            is_blind=blind,
            video_url=_video_link(row["video_url"], row["start_seconds"]),
            start_seconds=row["start_seconds"],
            jurisdiction_name=jname,
            state_code=row["state_code"] or jstate,
            meeting_date=mdate,
            text=text,
            context_before=context,
            fields=fields,
        )


@admin_router.put("/{item_kind}/{item_id:path}", status_code=204)
async def put_review(item_kind: ItemKind, item_id: str, body: ReadReviewIn) -> Response:
    """Save the verdicts for one item (upsert per field).

    The AI value and blind flag are read from the warehouse, never from the client.
    Not blind: ``right`` keeps the AI value; ``wrong`` needs ``owner_value`` (yes/no fields default to ``no``).
    Blind: send the owner's fresh ``owner_value``; the server compares it to the hidden AI value and sets
    right or wrong. ``unsure`` is kept as ``unsure`` in both cases.
    """
    with tracer.start_as_current_span("admin.read_review.put") as span:
        span.set_attribute("item_kind", item_kind)
        allowed = FIELD_CHOICES[item_kind]
        seen: set[str] = set()
        for f in body.fields:
            if f.field not in allowed or f.field in seen:
                raise HTTPException(
                    status_code=400, detail=f"Unknown or repeated field: {f.field}"
                )
            seen.add(f.field)
        pool = await _pool_conn_ctx()
        async with pool.acquire() as conn:
            await conn.execute(CREATE_REVIEW_SQL)
            row = await _load_item(conn, item_kind, item_id)
            if row is None:
                raise HTTPException(
                    status_code=404, detail="Item is not in the review set"
                )
            blind = bool(row["is_blind"])
            ai = _ai_values(item_kind, row)
            rows: list[tuple[Any, ...]] = []
            for f in body.fields:
                ai_val = ai[f.field]
                owner = (f.owner_value or "").strip() or None
                verdict: str = f.verdict
                if verdict == "unsure":
                    owner = None
                elif blind:
                    if owner is None:
                        raise HTTPException(
                            status_code=400,
                            detail=f"Blind item needs owner_value for {f.field}",
                        )
                    verdict = "right" if owner == ai_val else "wrong"
                elif verdict == "right":
                    owner = ai_val
                else:  # wrong, not blind
                    if owner is None and allowed[f.field] == YES_NO:
                        owner = "no"
                    if owner is None:
                        raise HTTPException(
                            status_code=400,
                            detail=f"owner_value needed for wrong {f.field}",
                        )
                rows.append(
                    (
                        item_kind,
                        item_id,
                        f.field,
                        ai_val,
                        owner,
                        verdict,
                        blind,
                        body.seconds_on_item,
                        row["prompt_version"],
                        datetime.now(UTC),
                    )
                )
            async with conn.transaction():
                await conn.executemany(
                    f"""
                    INSERT INTO {REVIEW_TABLE}
                        (item_kind, item_id, field, ai_value, owner_value, verdict, was_blind,
                         seconds_on_item, prompt_version, reviewed_at)
                    VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
                    ON CONFLICT (item_kind, item_id, field) DO UPDATE SET
                        ai_value = EXCLUDED.ai_value, owner_value = EXCLUDED.owner_value,
                        verdict = EXCLUDED.verdict, was_blind = EXCLUDED.was_blind,
                        seconds_on_item = EXCLUDED.seconds_on_item,
                        prompt_version = EXCLUDED.prompt_version, reviewed_at = EXCLUDED.reviewed_at
                    """,
                    rows,
                )
        logger.info(
            "read-review saved {} {} ({} fields, blind={})",
            item_kind,
            item_id,
            len(rows),
            blind,
        )
        return Response(status_code=204)


@admin_router.get("/progress", response_model=ReadReviewProgressOut)
async def progress(item_kind: Annotated[ItemKind, Query()]) -> ReadReviewProgressOut:
    """Items reviewed, median seconds per item, and agreement per field (blind apart).

    Agreement = right / (right + wrong); ``unsure`` is left out. Blind rows already carry
    right/wrong from comparing the owner's fresh value to the hidden AI value.
    """
    with tracer.start_as_current_span("admin.read_review.progress") as span:
        span.set_attribute("item_kind", item_kind)
        pool = await _pool_conn_ctx()
        async with pool.acquire() as conn:
            await conn.execute(CREATE_REVIEW_SQL)
            total = await conn.fetchval(
                f"SELECT count(*) FROM ({_set_sql(item_kind)}) s"
            )
            items = await conn.fetch(
                f"""
                SELECT item_id, max(seconds_on_item) AS seconds
                  FROM {REVIEW_TABLE} WHERE item_kind = $1 GROUP BY item_id
                """,
                item_kind,
            )
            agg = await conn.fetch(
                f"""
                SELECT field, was_blind,
                       count(*) FILTER (WHERE verdict = 'right') AS right_n,
                       count(*) FILTER (WHERE verdict = 'wrong') AS wrong_n
                  FROM {REVIEW_TABLE} WHERE item_kind = $1 GROUP BY field, was_blind
                """,
                item_kind,
            )
        secs = [float(r["seconds"]) for r in items if r["seconds"] is not None]
        plain: dict[str, float] = {}
        blind: dict[str, float] = {}
        for r in agg:
            share = _share(r["right_n"], r["wrong_n"])
            if share is not None:
                (blind if r["was_blind"] else plain)[r["field"]] = share
        return ReadReviewProgressOut(
            reviewed=len(items),
            total=total,
            median_seconds=round(float(median(secs)), 1) if secs else None,
            agreement_by_field=plain,
            blind_agreement_by_field=blind,
        )
