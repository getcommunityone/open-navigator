"""Family obituary submissions and their moderation queue (#3243, epic #3238).

Public:
    POST /api/obituaries/submit   ObituarySubmit -> 201 {id, status: "pending_review"}
    POST /api/obituaries/{id}/removal-request   {email, reason} -> 202 {status: "received"}

Admin (``require_admin``):
    GET  /api/admin/obituaries?status=pending_review|published|archived
    POST /api/admin/obituaries/{id}/approve   {obituary_text?} -> published
    POST /api/admin/obituaries/{id}/reject    {obituary_text?} -> archived, never published
    POST /api/admin/obituaries/{id}/archive   {obituary_text?} -> archived, taken down
    GET  /api/admin/obituaries/removal-requests?status=open|archived|dismissed
    POST /api/admin/obituaries/removal-requests/{request_id}/archive   -> the notice archived, the request closed
    POST /api/admin/obituaries/removal-requests/{request_id}/dismiss   -> the request closed, the notice unchanged

A family notice is never live on arrival: it is saved as ``pending_review`` after the automatic privacy check
(``core_lib.privacy.obituary.redact``) writes the served copy. The submitted text and the submitter's email stay private
(never in a public response or a log). Nothing is saved unless ``rights_confirmed`` is the JSON value ``true``: anything
else is a 422, and the table's CHECK is the second guard. The ``website`` field is a honeypot: a form a person fills in
leaves it empty, so a filled one is answered like a success and nothing is saved. The per-IP limit is the
``/api/obituaries/submit`` rule in ``api/main.py``. Rules: ``web_docs/docs/development/obituary-privacy.md`` and
``web_docs/docs/development/obituary-module.md``.
"""

from __future__ import annotations

import datetime as _dt
import re
import secrets
import unicodedata
import uuid
from datetime import date, datetime, timezone
from typing import Literal

from core_lib.privacy.obituary import redact
from fastapi import APIRouter, Depends, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field, StrictBool, field_validator, model_validator
from sqlalchemy.orm import Session, undefer

from api.auth import require_admin
from api.database import get_admin_db, get_db
from api.models import Obituary, ObituaryRemovalRequest, User
from api.seo import STATE_NAMES

router = APIRouter(prefix="/obituaries", tags=["obituaries"])
admin_router = APIRouter(
    prefix="/admin/obituaries",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)

tracer = trace.get_tracer(__name__)

STATUSES = ("pending_review", "published", "archived")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MAX_TEXT = 20_000


def _clean_line(v: str | None) -> str | None:
    v = " ".join(v.split()) if v else None
    return v or None


class ServiceDetails(BaseModel):
    date: _dt.date | None = None  # the field name shadows the type, so the module path
    time: str | None = Field(default=None, max_length=40)
    location_name: str | None = Field(default=None, max_length=200)
    address: str | None = Field(default=None, max_length=300)
    livestream_url: str | None = Field(default=None, max_length=500)

    @field_validator("livestream_url")
    @classmethod
    def _https(cls, v: str | None) -> str | None:
        if v and not v.lower().startswith("https://"):
            raise ValueError("livestream_url must start with https://")
        return v


class ObituarySubmit(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    birth_date: date | None = None
    death_date: date
    age: int | None = Field(default=None, ge=0, le=150)
    city: str | None = Field(default=None, max_length=120)
    state_code: str | None = None
    obituary_text: str = Field(min_length=1, max_length=_MAX_TEXT)
    service_details: ServiceDetails | None = None
    license_type: Literal["CC-BY-4.0", "CC0"] = "CC-BY-4.0"
    #: Strict: only the JSON value true counts. "yes", 1 or a missing field is a 422.
    rights_confirmed: StrictBool
    submitter_email: str = Field(min_length=3, max_length=254)
    #: Honeypot. Hidden on the form; a person leaves it empty.
    website: str | None = Field(default=None, max_length=500)

    @field_validator("full_name", "city")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        return _clean_line(v)

    @field_validator("obituary_text")
    @classmethod
    def _text(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("obituary_text is required")
        return v

    @field_validator("state_code")
    @classmethod
    def _state(cls, v: str | None) -> str | None:
        if not v:
            return None
        code = v.strip().upper()
        if code not in STATE_NAMES:
            raise ValueError(f"unknown state_code {v!r}")
        return code

    @field_validator("submitter_email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip()
        if not _EMAIL_RE.match(v):
            raise ValueError("submitter_email is not an email address")
        return v.lower()

    @field_validator("rights_confirmed")
    @classmethod
    def _rights(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError(
                "rights_confirmed must be true: confirm you have the rights to this text"
            )
        return v

    @model_validator(mode="after")
    def _dates(self) -> ObituarySubmit:
        if not self.full_name:
            raise ValueError("full_name is required")
        if self.death_date > datetime.now(timezone.utc).date():
            raise ValueError("death_date is in the future")
        if self.birth_date and self.birth_date > self.death_date:
            raise ValueError("birth_date is after death_date")
        return self


class ObituarySubmitted(BaseModel):
    id: uuid.UUID
    status: Literal["pending_review"] = "pending_review"


class ModerationBody(BaseModel):
    obituary_text: str | None = Field(default=None, max_length=_MAX_TEXT)


class QueueItem(BaseModel):
    """What a moderator sees: the submitted and served text side by side, with the privacy flags. No email."""

    id: uuid.UUID
    slug: str
    full_name: str
    birth_date: date | None
    death_date: date
    age: int | None
    city: str | None
    state_code: str | None
    status: str
    license_type: str
    source_partner_id: uuid.UUID | None
    submitted_text: str
    obituary_text: str
    privacy_flags: list[dict] | None
    created_at: datetime | None
    reviewed_at: datetime | None
    published_at: datetime | None
    removed_at: datetime | None


class ModerationResult(BaseModel):
    id: uuid.UUID
    status: str


def make_slug(full_name: str, death_date: date) -> str:
    """``first-last-<death year>-<6 hex>``: readable, and unique without a lookup."""
    ascii_name = (
        unicodedata.normalize("NFKD", full_name)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    base = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")[:60] or "notice"
    return f"{base}-{death_date.year}-{secrets.token_hex(3)}"


def _now() -> datetime:
    return datetime.now(timezone.utc)


@router.post("/submit", response_model=ObituarySubmitted, status_code=201)
def submit_obituary(
    body: ObituarySubmit, db: Session = Depends(get_db)
) -> ObituarySubmitted:
    with tracer.start_as_current_span("obituaries.submit"):
        if body.website:
            # Honeypot filled: answer like a success so a bot learns nothing, and save nothing.
            logger.info("obituary submission dropped by the honeypot")
            return ObituarySubmitted(id=uuid.uuid4())
        checked = redact(body.obituary_text, body.full_name)
        notice = Obituary(
            slug=make_slug(body.full_name, body.death_date),
            full_name=body.full_name,
            birth_date=body.birth_date,
            death_date=body.death_date,
            age=body.age,
            city=body.city,
            state_code=body.state_code,
            state=STATE_NAMES.get(body.state_code) if body.state_code else None,
            submitted_text=body.obituary_text,
            obituary_text=checked.text,
            service_details=(
                body.service_details.model_dump(mode="json", exclude_none=True)
                if body.service_details
                else None
            ),
            source_partner_id=None,
            license_type=body.license_type,
            rights_confirmed=True,
            status="pending_review",
            privacy_flags=[
                {"kind": f.kind, "excerpt": f.excerpt} for f in checked.flags
            ],
            submitter_email=body.submitter_email,
        )
        db.add(notice)
        db.commit()
        db.refresh(notice)
        logger.info(
            "obituary {} submitted for review ({} privacy flags)",
            notice.id,
            len(checked.flags),
        )
        return ObituarySubmitted(id=notice.id)


@admin_router.get("", response_model=list[QueueItem])
def list_obituaries(
    status: Literal["pending_review", "published", "archived"] = Query(
        "pending_review"
    ),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[QueueItem]:
    with tracer.start_as_current_span("obituaries.admin_list"):
        rows = (
            db.query(Obituary)
            .options(undefer(Obituary.submitted_text))
            .filter(Obituary.status == status)
            .order_by(
                Obituary.created_at.asc()
                if status == "pending_review"
                else Obituary.created_at.desc()
            )
            .limit(limit)
            .all()
        )
        return [QueueItem.model_validate(r, from_attributes=True) for r in rows]


def _moderate(
    obituary_id: uuid.UUID,
    action: str,
    body: ModerationBody | None,
    db: Session,
    user: User,
) -> ModerationResult:
    # Row lock, so two moderators can't both pass the status check (no-op on SQLite).
    notice = db.get(Obituary, obituary_id, with_for_update=True)
    if notice is None:
        raise HTTPException(status_code=404, detail="notice not found")
    if action in ("approve", "reject") and notice.status != "pending_review":
        raise HTTPException(
            status_code=409, detail=f"notice is {notice.status}, not pending_review"
        )
    if action == "archive" and notice.status == "archived":
        raise HTTPException(status_code=409, detail="notice is already archived")
    edited = (body.obituary_text or "").strip() if body else ""
    if edited and action == "approve":
        # A moderator's edit goes through the same privacy check as the form, so approve never publishes text that
        # skipped it; the flags are refreshed from the edited copy.
        checked = redact(edited, notice.full_name)
        notice.obituary_text = checked.text
        notice.privacy_flags = [
            {"kind": f.kind, "excerpt": f.excerpt} for f in checked.flags
        ]
    now = _now()
    notice.reviewed_at = now
    notice.reviewed_by = f"user:{user.user_id}"
    if action == "approve":
        notice.status = "published"
        notice.published_at = now
    elif action == "reject":
        notice.status = "archived"
    else:
        notice.status = "archived"
        notice.removed_at = now
    db.commit()
    logger.info("obituary {} {} by admin {}", notice.id, action, user.user_id)
    return ModerationResult(id=notice.id, status=notice.status)


@admin_router.post("/{obituary_id}/approve", response_model=ModerationResult)
def approve_obituary(
    obituary_id: uuid.UUID,
    body: ModerationBody | None = None,
    db: Session = Depends(get_admin_db),
    user: User = Depends(require_admin),
) -> ModerationResult:
    with tracer.start_as_current_span("obituaries.approve"):
        return _moderate(obituary_id, "approve", body, db, user)


@admin_router.post("/{obituary_id}/reject", response_model=ModerationResult)
def reject_obituary(
    obituary_id: uuid.UUID,
    body: ModerationBody | None = None,
    db: Session = Depends(get_admin_db),
    user: User = Depends(require_admin),
) -> ModerationResult:
    with tracer.start_as_current_span("obituaries.reject"):
        return _moderate(obituary_id, "reject", body, db, user)


@admin_router.post("/{obituary_id}/archive", response_model=ModerationResult)
def archive_obituary(
    obituary_id: uuid.UUID,
    body: ModerationBody | None = None,
    db: Session = Depends(get_admin_db),
    user: User = Depends(require_admin),
) -> ModerationResult:
    with tracer.start_as_current_span("obituaries.archive"):
        return _moderate(obituary_id, "archive", body, db, user)


# --- Removal requests (#3243) -------------------------------------------------------------------------------------

REMOVAL_STATUSES = ("open", "archived", "dismissed")


class RemovalRequestBody(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    reason: str = Field(min_length=1, max_length=2_000)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip()
        if not _EMAIL_RE.match(v):
            raise ValueError("email is not an email address")
        return v.lower()

    @field_validator("reason")
    @classmethod
    def _reason(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("reason is required")
        return v


class RemovalRequestReceived(BaseModel):
    status: Literal["received"] = "received"


class RemovalQueueItem(BaseModel):
    """What an admin sees for a removal request: the request, the notice it names, and whether the email matched."""

    request_id: uuid.UUID
    obituary_id: uuid.UUID
    notice_slug: str | None = None
    notice_full_name: str | None = None
    notice_status: str | None = None
    requester_email: str | None
    reason: str
    email_matches_submitter: bool
    status: str
    created_at: datetime | None
    resolved_at: datetime | None


@router.post(
    "/{obituary_id}/removal-request",
    response_model=RemovalRequestReceived,
    status_code=202,
)
def request_removal(
    obituary_id: uuid.UUID, body: RemovalRequestBody, db: Session = Depends(get_db)
) -> RemovalRequestReceived:
    """Save a family's request to take a notice down, for an admin to act on in one click.

    The answer is the same whatever the notice's status and whether the email matched, so the route can't be used to
    learn a submitter's email. An unknown id is a 404 (ids are random UUIDs). The email and reason are never logged.
    """
    with tracer.start_as_current_span("obituaries.removal_request"):
        notice = db.get(Obituary, obituary_id)
        if notice is None:
            raise HTTPException(status_code=404, detail="notice not found")
        duplicate = (
            db.query(ObituaryRemovalRequest.request_id)
            .filter(
                ObituaryRemovalRequest.obituary_id == notice.id,
                ObituaryRemovalRequest.requester_email == body.email,
                ObituaryRemovalRequest.status == "open",
            )
            .first()
        )
        if duplicate is not None:
            # One open request per notice and email is enough for the admin; a repeat gets the same answer.
            return RemovalRequestReceived()
        submitter = (notice.submitter_email or "").strip().lower()
        req = ObituaryRemovalRequest(
            obituary_id=notice.id,
            requester_email=body.email,
            reason=body.reason,
            email_matches_submitter=bool(submitter) and secrets.compare_digest(submitter, body.email),
            status="open",
        )
        db.add(req)
        db.commit()
        logger.info("removal request {} saved for obituary {}", req.request_id, notice.id)
        return RemovalRequestReceived()


@admin_router.get("/removal-requests", response_model=list[RemovalQueueItem])
def list_removal_requests(
    status: Literal["open", "archived", "dismissed"] = Query("open"),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_admin_db),
) -> list[RemovalQueueItem]:
    with tracer.start_as_current_span("obituaries.admin_removal_list"):
        rows = (
            db.query(ObituaryRemovalRequest, Obituary)
            .outerjoin(Obituary, Obituary.id == ObituaryRemovalRequest.obituary_id)
            .filter(ObituaryRemovalRequest.status == status)
            .order_by(
                ObituaryRemovalRequest.created_at.asc()
                if status == "open"
                else ObituaryRemovalRequest.created_at.desc()
            )
            .limit(limit)
            .all()
        )
        return [
            RemovalQueueItem(
                request_id=r.request_id,
                obituary_id=r.obituary_id,
                notice_slug=n.slug if n else None,
                notice_full_name=n.full_name if n else None,
                notice_status=n.status if n else None,
                requester_email=r.requester_email,
                reason=r.reason,
                email_matches_submitter=bool(r.email_matches_submitter),
                status=r.status,
                created_at=r.created_at,
                resolved_at=r.resolved_at,
            )
            for r, n in rows
        ]


def _resolve_removal(request_id: uuid.UUID, action: str, db: Session, user: User) -> ModerationResult:
    req = db.get(ObituaryRemovalRequest, request_id, with_for_update=True)
    if req is None:
        raise HTTPException(status_code=404, detail="removal request not found")
    if req.status != "open":
        raise HTTPException(status_code=409, detail=f"removal request is {req.status}, not open")
    notice = db.get(Obituary, req.obituary_id, with_for_update=True)
    now = _now()
    if action == "archive" and notice is not None and notice.status != "archived":
        notice.status = "archived"
        notice.removed_at = now
        notice.reviewed_at = now
        notice.reviewed_by = f"user:{user.user_id}"
    req.status = "archived" if action == "archive" else "dismissed"
    req.resolved_at = now
    req.resolved_by = f"user:{user.user_id}"
    db.commit()
    logger.info("removal request {} {} by admin {}", req.request_id, req.status, user.user_id)
    return ModerationResult(id=req.obituary_id, status=notice.status if notice is not None else "archived")


@admin_router.post("/removal-requests/{request_id}/archive", response_model=ModerationResult)
def archive_from_removal_request(
    request_id: uuid.UUID,
    db: Session = Depends(get_admin_db),
    user: User = Depends(require_admin),
) -> ModerationResult:
    """One click: take the notice down and close the request."""
    with tracer.start_as_current_span("obituaries.removal_archive"):
        return _resolve_removal(request_id, "archive", db, user)


@admin_router.post("/removal-requests/{request_id}/dismiss", response_model=ModerationResult)
def dismiss_removal_request(
    request_id: uuid.UUID,
    db: Session = Depends(get_admin_db),
    user: User = Depends(require_admin),
) -> ModerationResult:
    """Close the request and leave the notice as it is."""
    with tracer.start_as_current_span("obituaries.removal_dismiss"):
        return _resolve_removal(request_id, "dismiss", db, user)
