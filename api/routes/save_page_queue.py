"""The guided "Save a page" queue on /admin/website-lookup (#2767).

Some public directory pages refuse our crawler (a bot check, a 403, dropped connections). AGENTS.md forbids getting
past a bot check by any automated means; the allowed path is the owner opening the public page in their own browser
and pasting it here. The queue logic and its table live in ``scrapers.state_directories.save_page_queue`` (#3953);
these routes only walk a person through it. Nothing here fetches a page.

    GET  /api/admin/website-lookup/save-page/next?after=<task_id>
    GET  /api/admin/website-lookup/save-page/tasks/{task_id}
    GET  /api/admin/website-lookup/save-page/tasks/{task_id}/previous
    POST /api/admin/website-lookup/save-page/tasks/{task_id}/submit   {"html": "..."}
    POST /api/admin/website-lookup/save-page/tasks/{task_id}/address  {"url": "..."}
    POST /api/admin/website-lookup/save-page/tasks/{task_id}/skip
    POST /api/admin/website-lookup/save-page/tasks/{task_id}/reopen

Asking for the next task first queues any government website that has newly refused us (#5754). ``address`` records the
right address of a government whose website has moved.

The pasted page goes to the cache file (data/cache/state_directories/<ST>/), never to the table or the log.

After a save, ``matched_places`` lists the cities, towns and counties of the task's state that the page's links name
without doubt (``ingestion.state_directories.saved_page_matches``, the Python mirror of the dbt match), so the person
sees what the page will fill. It is computed for that answer only and not stored; null when it couldn't be worked out.
"""

from __future__ import annotations

from contextlib import closing, suppress
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.auth import require_admin
from api.routes.stats_neon import DATABASE_URL

router = APIRouter(
    prefix="/admin/website-lookup/save-page",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)

tracer = trace.get_tracer(__name__)

#: What the person should check the saved page holds, by task kind.
LOOK_FOR = {
    "state_directory": "The directory's list of member places (towns, cities, counties), with a link to each "
    "place's own website. Wait until the list shows, not a \"One moment, please\" or bot-check page.",
    "government_site": "The government's home page. Its links to meetings, agendas and video are what we need.",
    "league": "The league's member directory: each member government's name and its website link. Wait until the "
    "list shows, not a bot-check page.",
}
#: The longest paste the API accepts; the queue itself refuses anything over its own MAX_PASTE_CHARS (5 million).
MAX_PASTE = 5_000_000


def _queue():
    """The queue module. Imported here so the API starts even where the scrapers package isn't installed."""
    from scrapers.state_directories import save_page_queue

    return save_page_queue


class SavePageTask(BaseModel):
    task_id: int
    url: str
    state_code: str | None = None
    kind: str
    reason: str | None = None
    status: str
    look_for: str
    saved_path: str | None = None
    links_found: int | None = None
    submitted_at: datetime | None = None
    correct_url: str | None = Field(None, description="The government's right address, when this one is old.")
    other_url: str | None = Field(None, description="Another address we hold for the same government, not checked.")


class SavePageProgress(BaseModel):
    done: int = 0
    skipped: int = 0
    todo: int = 0
    total: int = 0


class MatchedPlaceOut(BaseModel):
    jurisdiction_id: str
    name: str
    link_url: str


class SavePageView(BaseModel):
    task: SavePageTask | None = None
    progress: SavePageProgress
    matched_places: list[MatchedPlaceOut] | None = Field(
        None,
        description="After a save only: the places in the task's state that the page's links name. Null otherwise, or "
        "when the match couldn't run.",
    )


class AddressIn(BaseModel):
    url: str = Field(..., max_length=500)


class SubmitPageIn(BaseModel):
    html: str = Field(..., max_length=MAX_PASTE)


def _task_out(t: Any) -> SavePageTask:
    return SavePageTask(
        task_id=t.task_id,
        url=t.url,
        state_code=t.state_code,
        kind=t.kind,
        reason=t.reason,
        status=t.status,
        look_for=LOOK_FOR.get(t.kind, LOOK_FOR["state_directory"]),
        saved_path=t.saved_path,
        links_found=t.links_found,
        submitted_at=t.submitted_at,
        correct_url=t.correct_url,
        other_url=t.other_url,
    )


def _with_store(fn):
    """Run ``fn(queue_module, store)`` on the API's database, in a worker thread."""
    if not DATABASE_URL:
        raise HTTPException(status_code=503, detail="Database not configured")

    def run():
        import psycopg2

        q = _queue()
        with closing(psycopg2.connect(DATABASE_URL)) as conn:
            store = q.TaskStore(conn)
            store.ensure()
            return fn(q, store)

    return run_in_threadpool(run)


def _view(store, task) -> SavePageView:
    return SavePageView(task=_task_out(task) if task else None, progress=SavePageProgress(**store.progress()))


_PLACES_SQL = (
    "SELECT jurisdiction_id, name, jurisdiction_type FROM jurisdictions "
    "WHERE state_code = %s AND jurisdiction_type IN ('city', 'town', 'county') AND name IS NOT NULL"
)


def matched_places(conn, task, html: str) -> list[MatchedPlaceOut] | None:
    """The places the saved page's links name (#2767), or None when there is no state or the match can't run."""
    if conn is None or not task.state_code or task.kind == "government_site":
        return None
    try:
        from ingestion.state_directories.saved_page_matches import Place, match_places

        with conn.cursor() as cur:
            cur.execute(_PLACES_SQL, (task.state_code,))
            places = [Place(str(r[0]), str(r[1]), str(r[2])) for r in cur.fetchall()]
        return [
            MatchedPlaceOut(jurisdiction_id=m.jurisdiction_id, name=m.name, link_url=m.link_url)
            for m in match_places(html, task.url, task.state_code, places)
        ]
    except Exception as e:  # noqa: BLE001 - the save stands; only the summary is missing
        logger.warning("save-a-page task {}: place match unavailable ({})", task.task_id, type(e).__name__)
        with suppress(Exception):
            conn.rollback()
        return None


def _get_or_404(store, task_id: int):
    t = store.get(task_id)
    if t is None:
        raise HTTPException(status_code=404, detail=f"No task {task_id}")
    return t


@router.get("/next", response_model=SavePageView)
async def save_page_next(after: int = Query(0, ge=0)):
    """The next page to save after ``after`` (wrapping round), or no task when the queue is empty."""
    with tracer.start_as_current_span("admin.save_page.next"):

        def go(q, s):
            try:
                s.add_government_sites()
            except Exception as e:  # noqa: BLE001 - the queue still works; only the newest blocked sites are missing
                logger.warning("save-a-page: blocked websites not queued ({})", type(e).__name__)
                s.conn.rollback()
            return _view(s, s.next_todo(after))

        return await _with_store(go)


@router.get("/tasks/{task_id}", response_model=SavePageView)
async def save_page_task(task_id: int):
    with tracer.start_as_current_span("admin.save_page.task"):
        return await _with_store(lambda q, s: _view(s, _get_or_404(s, task_id)))


@router.get("/tasks/{task_id}/previous", response_model=SavePageView)
async def save_page_previous(task_id: int):
    """The task just before this one, whatever its status; no task when this is the first."""
    with tracer.start_as_current_span("admin.save_page.previous"):
        return await _with_store(lambda q, s: _view(s, s.previous(task_id)))


@router.post("/tasks/{task_id}/submit", response_model=SavePageView)
async def save_page_submit(task_id: int, body: SubmitPageIn):
    """File the pasted page as the cached copy of the task's URL. A bot-check page or an empty paste is refused."""
    with tracer.start_as_current_span("admin.save_page.submit") as span:
        span.set_attribute("save_page.task_id", task_id)

        def go(q, s):
            t = _get_or_404(s, task_id)
            try:
                done = q.submit(t, body.html)
            except q.TaskStateError as e:
                raise HTTPException(status_code=409, detail=str(e)) from e
            except ValueError as e:  # BotCheckPage is a ValueError too: empty, too long, or a bot-check page
                raise HTTPException(status_code=422, detail=str(e)) from e
            s.save(done)
            matches = matched_places(getattr(s, "conn", None), done, body.html)
            logger.info(
                "save-a-page task {} saved ({} links, {} places)",
                task_id,
                done.links_found,
                "?" if matches is None else len(matches),
            )
            span.set_attribute("save_page.places_matched", -1 if matches is None else len(matches))
            return _view(s, done).model_copy(update={"matched_places": matches})

        return await _with_store(go)


@router.post("/tasks/{task_id}/address", response_model=SavePageView)
async def save_page_address(task_id: int, body: AddressIn):
    """The government's website is at another address: keep it and mark the task done."""
    with tracer.start_as_current_span("admin.save_page.address") as span:
        span.set_attribute("save_page.task_id", task_id)

        def go(q, s):
            t = _get_or_404(s, task_id)
            try:
                done = q.set_address(t, body.url)
            except q.TaskStateError as e:
                raise HTTPException(status_code=409, detail=str(e)) from e
            except ValueError as e:
                raise HTTPException(status_code=422, detail=str(e)) from e
            s.save(done)
            return _view(s, done)

        return await _with_store(go)


def _move(task_id: int, action: str):
    def go(q, s):
        t = _get_or_404(s, task_id)
        try:
            moved = getattr(q, action)(t)
        except q.TaskStateError as e:
            raise HTTPException(status_code=409, detail=str(e)) from e
        s.save(moved)
        return _view(s, moved)

    return go


@router.post("/tasks/{task_id}/skip", response_model=SavePageView)
async def save_page_skip(task_id: int):
    with tracer.start_as_current_span("admin.save_page.skip"):
        return await _with_store(_move(task_id, "skip"))


@router.post("/tasks/{task_id}/reopen", response_model=SavePageView)
async def save_page_reopen(task_id: int):
    """Put a skipped task back in the queue."""
    with tracer.start_as_current_span("admin.save_page.reopen"):
        return await _with_store(_move(task_id, "reopen"))
