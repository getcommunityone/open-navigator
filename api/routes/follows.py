"""Follows: a signed-in reader follows a place, a local leader or a topic (#3569).

One subscription model for the launch products (My Places, Data Stories), stored in ``public.social_follows`` (see
``api/models.py`` ``SocialFollow``). All three targets are text keys in ``target_uid``:

* ``place``  -> ``jurisdictions.jurisdiction_id``
* ``leader`` -> ``person_government.person_id``, the official's stable id (the one ``/person/:id`` and the leader search
  results use), never a position in a list
* ``topic``  -> a curated topic slug (``curated_topics.csv`` ``query_id``), e.g. ``data-centers``

Routes (prefix ``/api/follows``):

* ``POST /api/follows`` and ``DELETE /api/follows`` follow and unfollow, ``GET /api/follows`` lists the reader's
  follows. Sign-in required (401 without it).
* ``GET /api/follows/count`` is public: the real number of follows of one target, and nothing about who.
* ``PUT /api/follows/notify`` turns one followed place's weekly email, or one followed topic's alerts, on or off
  (#3577). Sign-in required; 404 when the reader doesn't follow that target.

Weekly email (#3577, design: ``web_docs/docs/development/weekly-email-and-alerts-design.md``): a new place follow
turns that place's weekly email on (``notify = true``) and says so (``weekly_email: true``); the follow button told the
reader before the click. Topic alerts (#3578): a new topic follow turns that topic's alerts on the same way and says so
(``topic_alerts: true``); the alerts go in the Monday email unless the reader chose daily (``/api/me/email-prefs``).
Follows made before migration 120 (places) or before #3578 (topics) stay off: they are never backfilled. Turning it off from
Settings records an ``email_unsubscribe_event`` with ``via='settings'``. These routes need migration 120 on the API
database (``social_follows.notify``).

None of these answers may be cached: every one changes the moment someone follows. They send
``Cache-Control: no-store`` (nginx stores an /api answer only when the API asks it to), and none is on the response
cache allowlist in ``api/main.py`` (``tests/test_response_cache_allowlist_3540.py`` lists them as never/short).

Privacy (AGENTS.md "Our users' data"): a follow row holds the user id, the target and the time, nothing more. Logs
name the target type only, never the user or an email. Deleting the account deletes its follows (FK ON DELETE
CASCADE). Design: ``web_docs/docs/development/follows-and-subscriptions.md``.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, undefer

from api.auth import require_auth
from api.database import get_db
from api.models import EmailUnsubscribeEvent, SocialFollow, User
from api.routes.social import _commit_follow_idempotent, _commit_unfollow
from api.topic_registry import CURATED_NAMES

router = APIRouter(prefix="/follows", tags=["follows"])
tracer = trace.get_tracer(__name__)

TargetType = Literal["place", "leader", "topic"]
TARGET_TYPES: tuple[str, ...] = ("place", "leader", "topic")
# Follows that can send email: a place's weekly email, a topic's alerts (CHECK ck_social_follows_notify_target).
NotifyTargetType = Literal["place", "topic"]
NO_STORE = "no-store"
MAX_ID_LENGTH = 200


# ============================================================================
# MODELS
# ============================================================================


class FollowRequest(BaseModel):
    target_type: TargetType
    target_id: str = Field(min_length=1, max_length=MAX_ID_LENGTH)


class FollowState(BaseModel):
    """The reader's follow of one target after a follow or unfollow."""

    target_type: TargetType
    target_id: str
    following: bool
    follower_count: int
    # True only when this call stored a new follow: the page fires GA `subscribe` on it, so a repeat click or a
    # follow that was already there is never counted twice.
    created: bool = False
    # True when the reader gets this place's weekly email (#3577): a new place follow turns it on. Always false for a
    # leader or a topic, and for a place followed before the weekly email existed until the reader turns it on.
    weekly_email: bool = False
    # True when the reader gets alerts for this topic (#3578): a new topic follow turns them on. Always false for a
    # place or a leader, and for a topic followed before alerts existed until the reader turns them on.
    topic_alerts: bool = False


class FollowItem(BaseModel):
    target_type: TargetType
    target_id: str
    # The target's name and page; None when the place, leader or topic is no longer served.
    label: str | None = None
    url: str | None = None
    created_at: datetime | None = None
    # A place: its weekly email is on. A topic: its alerts are on. Always false for a leader (#3577).
    notify: bool = False
    # A place: city, town, county, school_district or state (#5524), so a list of towns can leave the last two out. The id
    # can't say: a third of the school districts' ids look like a town's. None for a leader or a topic.
    place_type: str | None = None


class FollowList(BaseModel):
    follows: list[FollowItem]


class NotifyRequest(BaseModel):
    target_type: NotifyTargetType
    target_uid: str = Field(min_length=1, max_length=MAX_ID_LENGTH)
    on: bool


class NotifyState(BaseModel):
    """One followed place's weekly email (or one topic's alerts) after ``PUT /api/follows/notify``."""

    target_type: NotifyTargetType
    target_uid: str
    on: bool
    # True only when this call turned it on or off: the page fires GA `subscribe` / `unsubscribe` on it, so a repeat
    # click is never counted twice.
    changed: bool


class FollowCount(BaseModel):
    target_type: TargetType
    target_id: str
    follower_count: int


# ============================================================================
# TARGETS
# ============================================================================


def _clean_id(value: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise HTTPException(status_code=422, detail="target_id must not be blank")
    if len(cleaned) > MAX_ID_LENGTH:
        raise HTTPException(status_code=422, detail="target_id is too long")
    return cleaned


def _place_url(jurisdiction_id: str) -> str:
    return f"/jurisdiction/{quote(jurisdiction_id, safe='')}"


def _leader_url(person_id: str) -> str:
    return f"/person/{quote(person_id, safe='')}"


def _topic_url(slug: str) -> str:
    return f"/stories/{quote(slug, safe='')}"


def _place_types(db: Session, ids: list[str]) -> dict[str, str]:
    """Kind of each served place among ``ids`` (missing ones are left out)."""
    if not ids:
        return {}
    sql = text(
        "SELECT jurisdiction_id AS id, jurisdiction_type FROM jurisdictions WHERE jurisdiction_id = ANY(:ids)"
    )
    with tracer.start_as_current_span("follows.place-types") as span:
        span.set_attribute("follows.id_count", len(ids))
        rows = db.execute(sql, {"ids": ids}).mappings().all()
    return {r["id"]: r["jurisdiction_type"] for r in rows}


def _labels(db: Session, target_type: str, ids: list[str]) -> dict[str, str]:
    """Name of each served target among ``ids`` (missing ones are left out)."""
    if not ids:
        return {}
    if target_type == "topic":
        return {i: (CURATED_NAMES.get(i) or i) for i in ids if i in CURATED_NAMES}
    if target_type == "place":
        sql = text(
            "SELECT jurisdiction_id AS id, COALESCE(display_name, name, jurisdiction_id) AS label "
            "FROM jurisdictions WHERE jurisdiction_id = ANY(:ids)"
        )
    else:
        sql = text(
            "SELECT DISTINCT ON (person_id) person_id AS id, full_name AS label "
            "FROM person_government WHERE person_id = ANY(:ids)"
        )
    with tracer.start_as_current_span("follows.lookup-targets") as span:
        span.set_attribute("follows.target_type", target_type)
        span.set_attribute("follows.id_count", len(ids))
        rows = db.execute(sql, {"ids": ids}).mappings().all()
    return {r["id"]: (r["label"] or r["id"]) for r in rows}


def _require_target(db: Session, target_type: str, target_id: str) -> None:
    """404 unless the place, leader or topic is one the site serves."""
    if not _labels(db, target_type, [target_id]):
        raise HTTPException(
            status_code=404, detail=f"No {target_type} found for that id"
        )


def _url(target_type: str, target_id: str) -> str:
    if target_type == "place":
        return _place_url(target_id)
    if target_type == "leader":
        return _leader_url(target_id)
    return _topic_url(target_id)


def _count(db: Session, target_type: str, target_id: str) -> int:
    with tracer.start_as_current_span("follows.count") as span:
        span.set_attribute("follows.target_type", target_type)
        # Count ids only: Query.count() over the entity would name every column, the deferred notify ones included.
        return (
            db.query(SocialFollow.id)
            .filter(
                SocialFollow.target_type == target_type,
                SocialFollow.target_uid == target_id,
            )
            .count()
        )


def _notify_on(db: Session, user_id: int, target_type: str, target_id: str) -> bool:
    """Whether the reader's follow of this place or topic has email on (False when there is no such follow)."""
    on = (
        db.query(SocialFollow.notify)
        .filter(
            SocialFollow.follower_id == user_id,
            SocialFollow.target_type == target_type,
            SocialFollow.target_uid == target_id,
        )
        .scalar()
    )
    return bool(on)


def _get(
    db: Session, user_id: int, target_type: str, target_id: str
) -> SocialFollow | None:
    return (
        db.query(SocialFollow)
        .filter(
            SocialFollow.follower_id == user_id,
            SocialFollow.target_type == target_type,
            SocialFollow.target_uid == target_id,
        )
        .first()
    )


# ============================================================================
# ROUTES
# ============================================================================


@router.post("", response_model=FollowState)
async def follow(
    body: FollowRequest,
    response: Response,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db),
) -> FollowState:
    """Follow a place, leader or topic. Following it again keeps the one row and answers ``created: false``."""
    response.headers["Cache-Control"] = NO_STORE
    target_id = _clean_id(body.target_id)
    _require_target(db, body.target_type, target_id)

    is_place = body.target_type == "place"
    # Places (weekly email, #3577) and topics (alerts, #3578) are on by default, said out loud: the button told the
    # reader before the click.
    emails = body.target_type in ("place", "topic")
    created = False
    if _get(db, current_user.user_id, body.target_type, target_id) is None:
        row = SocialFollow(
            follower_id=current_user.user_id,
            target_type=body.target_type,
            target_uid=target_id,
        )
        if emails:
            row.notify = True
            row.notify_changed_at = datetime.now(UTC)
        created = _commit_follow_idempotent(db, row)
    if created:
        logger.info("follow stored: {}", body.target_type)
    return FollowState(
        target_type=body.target_type,
        target_id=target_id,
        following=True,
        follower_count=_count(db, body.target_type, target_id),
        created=created,
        # The stored value, not an assumption: a place followed before the weekly email existed stays off.
        weekly_email=is_place
        and _notify_on(db, current_user.user_id, "place", target_id),
        topic_alerts=body.target_type == "topic"
        and _notify_on(db, current_user.user_id, "topic", target_id),
    )


@router.delete("", response_model=FollowState)
async def unfollow(
    response: Response,
    target_type: TargetType = Query(...),
    target_id: str = Query(..., min_length=1, max_length=MAX_ID_LENGTH),
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db),
) -> FollowState:
    """Stop following. Unfollowing something not followed answers ``following: false`` and changes nothing.

    No target lookup here: a reader can always drop a follow, even of a place or leader the site no longer serves.
    """
    response.headers["Cache-Control"] = NO_STORE
    target_id = _clean_id(target_id)
    existing = _get(db, current_user.user_id, target_type, target_id)
    if existing is not None:
        _commit_unfollow(db, existing)
        logger.info("follow removed: {}", target_type)
    return FollowState(
        target_type=target_type,
        target_id=target_id,
        following=False,
        follower_count=_count(db, target_type, target_id),
    )


@router.get("", response_model=FollowList)
async def list_follows(
    response: Response,
    target_type: TargetType | None = Query(None),
    target_id: str | None = Query(None, min_length=1, max_length=MAX_ID_LENGTH),
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db),
) -> FollowList:
    """The signed-in reader's follows, newest first. ``target_type`` (and ``target_id``) narrow it, so a page can ask
    whether the reader follows one target."""
    response.headers["Cache-Control"] = NO_STORE
    q = db.query(SocialFollow).filter(
        SocialFollow.follower_id == current_user.user_id,
        SocialFollow.target_type.in_(
            [target_type] if target_type else list(TARGET_TYPES)
        ),
        SocialFollow.target_uid.isnot(None),
    )
    if target_id is not None:
        q = q.filter(SocialFollow.target_uid == _clean_id(target_id))
    rows = (
        q.options(undefer(SocialFollow.notify))
        .order_by(SocialFollow.created_at.desc(), SocialFollow.id.desc())
        .all()
    )

    labels: dict[str, dict[str, str]] = {}
    for t in TARGET_TYPES:
        ids = sorted({r.target_uid for r in rows if r.target_type == t})
        labels[t] = _labels(db, t, ids)
    place_types = _place_types(db, list(labels["place"]))
    return FollowList(
        follows=[
            FollowItem(
                target_type=r.target_type,
                target_id=r.target_uid,
                label=labels[r.target_type].get(r.target_uid),
                url=_url(r.target_type, r.target_uid)
                if r.target_uid in labels[r.target_type]
                else None,
                created_at=r.created_at,
                notify=bool(r.notify),
                place_type=place_types.get(r.target_uid)
                if r.target_type == "place"
                else None,
            )
            for r in rows
        ]
    )


@router.get("/count", response_model=FollowCount)
async def follow_count(
    response: Response,
    target_type: TargetType = Query(...),
    target_id: str = Query(..., min_length=1, max_length=MAX_ID_LENGTH),
    db: Session = Depends(get_db),
) -> FollowCount:
    """How many readers follow one place, leader or topic: the real row count (0 when none), nothing about who.

    404 for a target the site doesn't serve, so a page never shows a count for something that isn't there.
    """
    response.headers["Cache-Control"] = NO_STORE
    target_id = _clean_id(target_id)
    _require_target(db, target_type, target_id)
    return FollowCount(
        target_type=target_type,
        target_id=target_id,
        follower_count=_count(db, target_type, target_id),
    )


@router.put("/notify", response_model=NotifyState)
async def set_notify(
    body: NotifyRequest,
    response: Response,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db),
):
    """Turn one followed place's weekly email, or one followed topic's alerts, on or off (#3577).

    404 when the reader doesn't follow that target (follow it first). Turning it off records an
    ``email_unsubscribe_event`` with ``via='settings'``, only when that changed something. No target lookup: a reader
    can always turn email off, even for a place the site no longer serves.
    """
    response.headers["Cache-Control"] = NO_STORE
    target_uid = _clean_id(body.target_uid)
    user_id = current_user.user_id
    now = datetime.now(UTC)
    # The span names the target type and the setting only, never the user or the target.
    with tracer.start_as_current_span("follows.set-notify") as span:
        span.set_attribute("follows.target_type", body.target_type)
        span.set_attribute("follows.notify_on", body.on)
        try:
            changed = (
                db.query(SocialFollow)
                .filter(
                    SocialFollow.follower_id == user_id,
                    SocialFollow.target_type == body.target_type,
                    SocialFollow.target_uid == target_uid,
                    SocialFollow.notify.is_(not body.on),
                )
                .update(
                    {SocialFollow.notify: body.on, SocialFollow.notify_changed_at: now},
                    synchronize_session=False,
                )
                > 0
            )
            if not changed and _get(db, user_id, body.target_type, target_uid) is None:
                db.rollback()
                # Built here rather than raised: the app's HTTPException handler drops the no-store header.
                return JSONResponse(
                    status_code=404,
                    content={"detail": f"You don't follow that {body.target_type}"},
                    headers={"Cache-Control": NO_STORE},
                )
            if changed and not body.on:
                db.add(
                    EmailUnsubscribeEvent(
                        user_id=user_id,
                        scope=body.target_type,
                        target_uid=target_uid,
                        via="settings",
                        created_at=now,
                    )
                )
            db.commit()
        except (
            SQLAlchemyError
        ) as exc:  # caught inside the span, so its text is not recorded there
            db.rollback()
            # The class name only: the error's text quotes the bound user id and target.
            logger.error("follows notify: database error {}", type(exc).__name__)
            raise HTTPException(
                status_code=500, detail="Failed to change your email setting"
            ) from None
        span.set_attribute("follows.notify_changed", changed)
    if changed:
        logger.info(
            "follows notify: {} turned {}", body.target_type, "on" if body.on else "off"
        )
    return NotifyState(
        target_type=body.target_type, target_uid=target_uid, on=body.on, changed=changed
    )
