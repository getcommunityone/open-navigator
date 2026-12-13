"""Admin screen for saving public Facebook meetings, one video at a time (#3473, the downloader is #3465).

The page lists the lookup meetings we hold no recording of. A person finds the meeting's video on the
government's Facebook page, pastes its link and clicks Download. Saving a full meeting takes minutes, longer
than the site's request timeout, so the POST starts the download in a thread and the page asks for its result.
Only one download runs at a time (AGENTS.md, the Facebook bullet: one video at a time, no loop over a list).

    GET  /api/admin/facebook-meetings?state_code=AL
    POST /api/admin/facebook-meetings/download
    GET  /api/admin/facebook-meetings/download/{job_id}
"""

from __future__ import annotations

import threading
import uuid
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from ingestion.manual_recording import facebook
from ingestion.manual_recording import store as rec
from ingestion.meeting_lookup import store as lookup_store
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.auth import require_admin
from api.routes.stats_neon import DATABASE_URL

admin_router = APIRouter(
    prefix="/admin/facebook-meetings",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)

tracer = trace.get_tracer(__name__)


class UnheldMeeting(BaseModel):
    meeting_lookup_id: int
    place_text: str | None = None
    body_text: str | None = None
    meeting_date: str | None = None
    link: str | None = None
    jurisdiction_id: str | None = None
    place: str | None = None
    proposition_slug: str | None = None


class UnheldList(BaseModel):
    state_code: str
    count: int
    meetings: list[UnheldMeeting]


class DownloadRequest(BaseModel):
    url: str = Field(min_length=10, max_length=2000)
    jurisdiction_id: str = Field(min_length=1, max_length=200)
    meeting_date: date
    meeting_lookup_id: int | None = None


class DownloadJob(BaseModel):
    job_id: str
    state: Literal["running", "saved", "stopped"]
    url: str
    meeting_lookup_id: int | None = None
    reason: str | None = None
    recording_id: str | None = None
    file_path: str | None = None
    duration_seconds: float | None = None
    place: str | None = None
    meeting_date: str | None = None


_jobs: dict[str, DownloadJob] = {}
_lock = threading.Lock()


def _running() -> DownloadJob | None:
    return next((j for j in _jobs.values() if j.state == "running"), None)


def _unheld(state_code: str) -> list[dict[str, Any]]:
    with lookup_store.connect(DATABASE_URL) as conn:
        rec.ensure_table(conn)
        return rec.unheld_meetings(conn, state_code)


def _download(job_id: str, req: DownloadRequest) -> None:
    """Runs in its own thread: save the one video, then record how it ended on the job."""
    try:
        with lookup_store.connect(DATABASE_URL) as conn:
            out = facebook.download(
                conn,
                req.url,
                req.jurisdiction_id,
                req.meeting_date,
                req.meeting_lookup_id,
            )
        update: dict[str, Any] = {
            "state": "saved",
            "recording_id": out.get("recording_id"),
            "file_path": out.get("file_path"),
            "duration_seconds": out.get("duration_seconds"),
            "place": out.get("place"),
            "meeting_date": out.get("meeting_date"),
        }
    except (facebook.NotOneVideo, facebook.StopFetch, ValueError) as exc:
        update = {"state": "stopped", "reason": str(exc)}
    except Exception as exc:  # noqa: BLE001 - any failure must end the job, not leave it running
        logger.exception("Facebook download {} failed", job_id)
        update = {"state": "stopped", "reason": f"download failed: {exc}"}
    with _lock:
        _jobs[job_id] = _jobs[job_id].model_copy(update=update)


@admin_router.get("", response_model=UnheldList)
async def facebook_meetings(state_code: str = Query("AL", min_length=2, max_length=2)):
    """The state's lookup meetings we hold no recording of, newest first."""
    with tracer.start_as_current_span("admin.facebook_meetings.list") as span:
        span.set_attribute("state_code", state_code.upper())
        rows = await run_in_threadpool(_unheld, state_code)
    return UnheldList(
        state_code=state_code.upper(),
        count=len(rows),
        meetings=[UnheldMeeting(**r) for r in rows],
    )


@admin_router.post("/download", response_model=DownloadJob)
async def facebook_download(req: DownloadRequest):
    """Start saving one video. The link is checked first, so a page, post or profile is refused at once."""
    try:
        facebook.check_video_url(req.url)
    except facebook.NotOneVideo as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    with _lock:
        busy = _running()
        if busy is not None:
            raise HTTPException(
                status_code=409,
                detail="One video at a time: wait for the download in progress to finish.",
            )
        job = DownloadJob(
            job_id=uuid.uuid4().hex,
            state="running",
            url=req.url,
            meeting_lookup_id=req.meeting_lookup_id,
        )
        _jobs[job.job_id] = job
    threading.Thread(target=_download, args=(job.job_id, req), daemon=True).start()
    return job


@admin_router.get("/download/{job_id}", response_model=DownloadJob)
async def facebook_download_status(job_id: str):
    job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(
            status_code=404, detail="No such download (the API may have restarted)."
        )
    return job
