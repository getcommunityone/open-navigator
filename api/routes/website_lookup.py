"""Admin screen backing the Google website lookup (#2766).

The owner pastes Google AI Mode answers batch by batch; this stores the paste, parses it and checks each
website in a background task. Nothing here fetches Google.

    GET  /api/admin/website-lookup/summary
    GET  /api/admin/website-lookup/batches/{n}
    POST /api/admin/website-lookup/batches/{n}/submit
    POST /api/admin/website-lookup/batches/{n}/skip
    POST /api/admin/website-lookup/batches/{n}/recheck
    POST /api/admin/website-lookup/answers/{answer_id}/review
"""

from __future__ import annotations

import threading
import time
from datetime import datetime
from typing import Any, Literal

import psycopg2
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from ingestion.website_lookup import checking, store
from ingestion.website_lookup.batches import build_prompt, google_url, place_line
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.auth import require_admin
from api.models import User
from api.routes.stats_neon import DATABASE_URL

admin_router = APIRouter(
    prefix="/admin/website-lookup",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)

tracer = trace.get_tracer(__name__)


class LookupSummary(BaseModel):
    total_batches: int
    done: int
    skipped: int
    todo: int
    covered: int = 0
    next_batch_no: int | None = None
    status_counts: dict[str, int] = Field(default_factory=dict)
    verified: int = 0
    rejected: int = 0


class LookupAnswer(BaseModel):
    jurisdiction_id: str
    name: str | None = None
    state_code: str | None = None
    website_url: str | None = None
    check_status: str
    check_detail: str | None = None
    http_status: int | None = None
    answer_id: int | None = None
    review_verdict: str | None = None
    review_reason: str | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None


class LookupBatch(BaseModel):
    batch_no: int
    total_batches: int
    status: str
    submitted_at: datetime | None = None
    google_url: str
    place_lines: list[str]
    covered_ids: list[str] = Field(default_factory=list)
    answers: list[LookupAnswer]
    checking: bool
    status_counts: dict[str, int] = Field(default_factory=dict)


class SubmitIn(BaseModel):
    text: str = Field(..., max_length=500_000)


class SubmitOut(BaseModel):
    batch_no: int
    answers_stored: int


class ReviewIn(BaseModel):
    verdict: Literal["official", "not_official"]


class ReviewOut(BaseModel):
    answer_id: int
    review_verdict: str
    reviewed_by: str


class ActionOut(BaseModel):
    batch_no: int
    status: str


def _sync(fn, *args: Any):
    """Run a psycopg2 call on the API's configured database."""
    if not DATABASE_URL:
        raise HTTPException(status_code=503, detail="Database not configured")

    def run():
        with store.connect(DATABASE_URL) as conn:
            store.ensure_tables(conn)
            return fn(conn, *args)

    return run_in_threadpool(run)


# #2806: repack in the background, at most once a minute, so the summary never waits for it.
REPACK_EVERY_SECONDS = 60.0
_last_repack = 0.0
_repack_lock = threading.Lock()


def _repack_now() -> None:
    global _last_repack
    if not _repack_lock.acquire(blocking=False):
        return
    try:
        if time.monotonic() - _last_repack < REPACK_EVERY_SECONDS:
            return
        _last_repack = time.monotonic()
        with store.connect(DATABASE_URL) as conn:
            store.ensure_tables(conn)
            store.repack(conn)
    except (psycopg2.Error, OSError) as exc:  # a failed repack must not break the page
        logger.warning("website lookup repack failed: {}", exc)
    finally:
        _repack_lock.release()


def _summary(conn) -> LookupSummary:
    counts = store.batch_counts(conn)
    sc = store.status_counts(conn)
    return LookupSummary(
        total_batches=counts["total"],
        done=counts.get("done", 0),
        skipped=counts.get("skipped", 0),
        todo=counts.get("todo", 0),
        covered=counts.get("covered", 0),
        next_batch_no=store.next_todo(conn),
        status_counts=sc,
        verified=sc.get("verified", 0),
        rejected=sum(v for k, v in sc.items() if k.startswith("rejected:")),
    )


def _batch(conn, n: int) -> LookupBatch:
    b = store.get_batch(conn, n)
    if b is None:
        raise HTTPException(status_code=404, detail=f"No batch {n}")
    _, ids, _stored_url, status, submitted = b
    # #2794: leave out places another source has covered since the batch was cut.
    covered = store.covered_ids(conn, list(ids))
    remaining = store.remaining_places(store.batch_places(conn, list(ids)), covered)
    url = google_url(build_prompt(remaining)) if remaining else ""
    answers = [
        LookupAnswer(
            jurisdiction_id=a[0],
            name=a[1],
            state_code=a[2],
            website_url=a[3],
            check_status=a[4],
            check_detail=a[5],
            http_status=a[6],
            answer_id=a[7],
            review_verdict=a[8],
            review_reason=a[9],
            reviewed_by=a[10],
            reviewed_at=a[11],
        )
        for a in store.batch_answers(conn, n)
    ]
    return LookupBatch(
        batch_no=n,
        total_batches=store.batch_counts(conn)["total"],
        status=status,
        submitted_at=submitted,
        google_url=url,
        place_lines=[place_line(p) for p in remaining],
        covered_ids=sorted(covered),
        answers=answers,
        checking=checking.is_running(n) or any(a.check_status == "pending" for a in answers),
        status_counts=store.status_counts_for_answers(answers),
    )


@admin_router.get("/summary", response_model=LookupSummary)
async def website_lookup_summary(background: BackgroundTasks):
    with tracer.start_as_current_span("admin.website_lookup.summary"):
        if DATABASE_URL:
            background.add_task(_repack_now)
        return await _sync(_summary)


@admin_router.get("/batches/{n}", response_model=LookupBatch)
async def website_lookup_batch(n: int):
    with tracer.start_as_current_span("admin.website_lookup.batch"):
        return await _sync(_batch, n)


@admin_router.post("/batches/{n}/submit", response_model=SubmitOut)
async def website_lookup_submit(
    n: int,
    body: SubmitIn,
    background: BackgroundTasks,
    user: User = Depends(require_admin),
):
    """Store the paste as-is, parse its ``id,website`` lines, and check them in the background."""
    with tracer.start_as_current_span("admin.website_lookup.submit"):
        try:
            stored = await _sync(store.submit, n, body.text)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
        logger.info("website lookup batch {} submitted by {} ({} answers)", n, user.email, stored)
        background.add_task(checking.run_checks_guarded, n, ("pending",), DATABASE_URL)
        return SubmitOut(batch_no=n, answers_stored=stored)


@admin_router.post("/batches/{n}/skip", response_model=ActionOut)
async def website_lookup_skip(n: int):
    with tracer.start_as_current_span("admin.website_lookup.skip"):
        if await _sync(store.get_batch, n) is None:
            raise HTTPException(status_code=404, detail=f"No batch {n}")
        await _sync(store.set_status, n, "skipped")
        return ActionOut(batch_no=n, status="skipped")


@admin_router.post("/batches/{n}/recheck", response_model=ActionOut)
async def website_lookup_recheck(n: int, background: BackgroundTasks):
    """Re-check the batch's unreachable answers."""
    with tracer.start_as_current_span("admin.website_lookup.recheck"):
        if await _sync(store.get_batch, n) is None:
            raise HTTPException(status_code=404, detail=f"No batch {n}")
        background.add_task(checking.run_checks_guarded, n, ("unreachable",), DATABASE_URL)
        return ActionOut(batch_no=n, status="rechecking")


@admin_router.post("/answers/{answer_id}/review", response_model=ReviewOut)
async def website_lookup_review(
    answer_id: int, body: ReviewIn, user: User = Depends(require_admin)
):
    """The owner's verdict on one answer; it wins over Claude's."""
    with tracer.start_as_current_span("admin.website_lookup.review"):
        if not await _sync(store.owner_review, answer_id, body.verdict):
            raise HTTPException(status_code=404, detail=f"No answer {answer_id}")
        logger.info("website lookup answer {} reviewed {} by {}", answer_id, body.verdict, user.email)
        return ReviewOut(answer_id=answer_id, review_verdict=body.verdict, reviewed_by="owner")
