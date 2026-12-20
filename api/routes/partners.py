"""Partner data-access API keys (#4768) and triaged partner feedback (#4770).

    POST /api/partners/api-key                (signed in) -> 201 {partner_api_key_id, api_key}
    POST /api/partners/feedback               (signed in) -> 201 partner feedback (stored privately, status 'received')
    GET  /api/partners/feedback               (signed in) -> the signed-in user's own feedback and status

Moderator (admin only; the triage UI lives in agile-navigator, AGENTS.md "Admin pages live in agile-navigator"):

    GET  /api/admin/partner-feedback?status=received&limit=50 -> queue, oldest first (no email, name or user_id)
    POST /api/admin/partner-feedback                          -> accept (opens GitHub issue), reject, or mark fixed

Reuses the hashed API-key pattern of ``api/routes/obituary_partners.py``: the key is created here, returned once in
the response, and never stored or logged. Only its SHA-256 hash goes into ``partner_api_key.api_key_hash``
(``api.models.PartnerApiKey``).

Feedback is never published automatically. A moderator reads it and accepts it before any public GitHub issue is
created; the issue carries a ``Story:`` line, the ``partner-feedback`` label, and the feedback text only — never the
partner's email, name, or ``user_id``.
"""

from __future__ import annotations

import os
import re
import secrets
from datetime import datetime
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from api.auth import require_admin, require_auth
from api.database import get_admin_db, get_db
from api.models import PartnerApiKey, PartnerFeedback, User
from api.routes.obituary_partners import hash_api_key

router = APIRouter(prefix="/partners", tags=["partners"])
admin_router = APIRouter(
    prefix="/admin/partner-feedback",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)
tracer = trace.get_tracer(__name__)

#: Distinct prefix on every partner data-access key, so a leaked key is easy to recognise and revoke.
KEY_PREFIX = "c1p_"

PartnerKind = Literal["researcher", "official", "legislature"]
FeedbackStatus = Literal["received", "logged", "fixed", "rejected"]
TriageDecision = Literal["accept", "reject", "fix"]

MAX_OPEN_FEEDBACK_PER_USER = 20
MAX_ADMIN_FEEDBACK_PAGE = 200
_CONTROL_CHARS_RE = re.compile(r"[\r\n\t\x00-\x1f\x7f]+")
_STORY_KEY_RE = re.compile(r"^[A-Z]+-\d+(?:\.\d+)?$")

CurrentUser = Annotated[User, Depends(require_auth)]
AdminUser = Annotated[User, Depends(require_admin)]
DbSession = Annotated[Session, Depends(get_db)]
AdminDbSession = Annotated[Session, Depends(get_admin_db)]


def new_partner_api_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)


def _sanitize_single_line(value: str) -> str:
    return _CONTROL_CHARS_RE.sub(" ", value or "").strip()


class PartnerApiKeyCreate(BaseModel):
    partner_kind: PartnerKind


class PartnerApiKeyCreated(BaseModel):
    partner_api_key_id: int
    api_key: str = Field(description="Shown once. Only its SHA-256 hash is stored.")


@router.post("/api-key", response_model=PartnerApiKeyCreated, status_code=201)
def create_partner_api_key(
    body: PartnerApiKeyCreate,
    user: CurrentUser,
    db: DbSession,
) -> PartnerApiKeyCreated:
    with tracer.start_as_current_span("partners.create_api_key") as span:
        span.set_attribute("partner.kind", body.partner_kind)
        key = new_partner_api_key()
        row = PartnerApiKey(
            user_id=user.user_id,
            partner_kind=body.partner_kind,
            api_key_hash=hash_api_key(key),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        logger.info(
            "Partner API key {} created for user {} ({})",
            row.partner_api_key_id,
            user.user_id,
            row.partner_kind,
        )
        return PartnerApiKeyCreated(partner_api_key_id=row.partner_api_key_id, api_key=key)


class PartnerFeedbackCreate(BaseModel):
    partner_kind: PartnerKind
    about_path: str = Field(min_length=1, max_length=500)
    body: str = Field(min_length=10, max_length=5000)

    @field_validator("about_path")
    @classmethod
    def _clean_path(cls, v: str) -> str:
        clean = _sanitize_single_line(v)
        if not clean.startswith("/") or clean.startswith("//"):
            raise ValueError("about_path must be a relative site path starting with '/'")
        return clean

    @field_validator("body")
    @classmethod
    def _clean_body(cls, v: str) -> str:
        clean = (v or "").replace("\x00", "").strip()
        if len(clean) < 10:
            raise ValueError("body must be at least 10 characters")
        return clean


class PartnerFeedbackOut(BaseModel):
    """Public-safe feedback view (no user_id, email or name)."""

    partner_feedback_id: int
    partner_kind: PartnerKind
    about_path: str
    body: str
    status: FeedbackStatus
    github_issue_number: int | None
    created_at: datetime


class PartnerFeedbackTriageIn(BaseModel):
    partner_feedback_id: int
    decision: TriageDecision
    story: str = Field(default="CIV-3.2", max_length=40)
    title: str | None = Field(default=None, max_length=120)

    @field_validator("story")
    @classmethod
    def _clean_story(cls, v: str) -> str:
        clean = _sanitize_single_line(v).upper()
        if not _STORY_KEY_RE.match(clean):
            raise ValueError("story must match a Jira story key like CIV-3.2")
        return clean

    @field_validator("title")
    @classmethod
    def _clean_title(cls, v: str | None) -> str | None:
        if v is None:
            return None
        clean = _sanitize_single_line(v)
        return clean or None


def _feedback_out(row: PartnerFeedback) -> PartnerFeedbackOut:
    return PartnerFeedbackOut(
        partner_feedback_id=row.partner_feedback_id,
        partner_kind=row.partner_kind,
        about_path=row.about_path,
        body=row.body,
        status=row.status,
        github_issue_number=row.github_issue_number,
        created_at=row.created_at,
    )


async def _create_github_issue(
    *,
    title: str,
    body: str,
    labels: list[str],
) -> int:
    """Open a public GitHub issue using ``GITHUB_TOKEN`` / ``GITHUB_REPO`` (matching ``api/routes/contact.py``)."""
    github_token = (os.getenv("GITHUB_TOKEN") or "").strip()
    github_repo = (os.getenv("GITHUB_REPO") or "getcommunityone/open-navigator").strip()
    if not github_token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GitHub token is not configured for logging partner feedback.",
        )

    url = f"https://api.github.com/repos/{github_repo}/issues"
    headers = {
        "Authorization": f"Bearer {github_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                url,
                json={"title": title, "body": body, "labels": labels},
                headers=headers,
            )
    except httpx.HTTPError as exc:
        logger.warning("GitHub issue creation failed for partner feedback ({})", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not open GitHub issue right now.",
        ) from None

    if resp.status_code not in (200, 201):
        logger.warning("GitHub API returned {} while logging partner feedback", resp.status_code)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not open GitHub issue right now.",
        )
    data = resp.json()
    issue_number = data.get("number")
    if not isinstance(issue_number, int):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="GitHub response did not include an issue number.",
        )
    return issue_number


@router.post("/feedback", response_model=PartnerFeedbackOut, status_code=201)
def submit_partner_feedback(
    payload: PartnerFeedbackCreate,
    user: CurrentUser,
    db: DbSession,
) -> PartnerFeedbackOut:
    """Store partner feedback privately with status ``received`` (never published directly)."""
    with tracer.start_as_current_span("partners.submit_feedback") as span:
        span.set_attribute("partner.kind", payload.partner_kind)
        open_count = (
            db.query(PartnerFeedback)
            .filter(PartnerFeedback.user_id == user.user_id, PartnerFeedback.status == "received")
            .count()
        )
        if open_count >= MAX_OPEN_FEEDBACK_PER_USER:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="You have many open feedback items; we'll review them first.",
            )
        row = PartnerFeedback(
            user_id=user.user_id,
            partner_kind=payload.partner_kind,
            about_path=payload.about_path,
            body=payload.body,
            status="received",
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        # Never log feedback body or user email.
        logger.info(
            "Partner feedback {} received for user {} ({})",
            row.partner_feedback_id,
            user.user_id,
            row.partner_kind,
        )
        return _feedback_out(row)


@router.get("/feedback", response_model=list[PartnerFeedbackOut])
def list_my_partner_feedback(
    user: CurrentUser,
    db: DbSession,
) -> list[PartnerFeedbackOut]:
    """The signed-in partner's own feedback and status, newest first (never anyone else's)."""
    with tracer.start_as_current_span("partners.list_my_feedback"):
        rows = (
            db.query(PartnerFeedback)
            .filter(PartnerFeedback.user_id == user.user_id)
            .order_by(PartnerFeedback.created_at.desc(), PartnerFeedback.partner_feedback_id.desc())
            .all()
        )
        return [_feedback_out(r) for r in rows]


@admin_router.get("", response_model=list[PartnerFeedbackOut])
def list_partner_feedback_queue(
    admin: AdminUser,
    db: AdminDbSession,
    status_filter: Annotated[FeedbackStatus, Query(alias="status", description="Which feedback status to list")] = "received",
    limit: Annotated[int, Query(ge=1, le=MAX_ADMIN_FEEDBACK_PAGE)] = 50,
) -> list[PartnerFeedbackOut]:
    """List partner feedback awaiting triage (or in another status), oldest first; no email, name or user_id."""
    with tracer.start_as_current_span("partners.admin_list_feedback") as span:
        span.set_attribute("status", status_filter)
        rows = (
            db.query(PartnerFeedback)
            .filter(PartnerFeedback.status == status_filter)
            .order_by(PartnerFeedback.created_at.asc(), PartnerFeedback.partner_feedback_id.asc())
            .limit(limit)
            .all()
        )
        span.set_attribute("partner_feedback.count", len(rows))
        return [_feedback_out(r) for r in rows]


@admin_router.post("", response_model=PartnerFeedbackOut)
async def triage_partner_feedback(
    payload: PartnerFeedbackTriageIn,
    admin: AdminUser,
    db: AdminDbSession,
) -> PartnerFeedbackOut:
    """Triage one feedback item: accept (opens GitHub issue with no PII), reject, or mark fixed."""
    with tracer.start_as_current_span("partners.admin_triage_feedback") as span:
        span.set_attribute("partner_feedback.id", payload.partner_feedback_id)
        span.set_attribute("partner_feedback.decision", payload.decision)
        row = db.get(PartnerFeedback, payload.partner_feedback_id)
        if row is None:
            raise HTTPException(status_code=404, detail="No partner feedback with that id")

        if payload.decision == "reject":
            row.status = "rejected"
            db.commit()
            db.refresh(row)
            logger.info("Partner feedback {} rejected by admin {}", row.partner_feedback_id, admin.user_id)
            return _feedback_out(row)

        if payload.decision == "fix":
            row.status = "fixed"
            db.commit()
            db.refresh(row)
            logger.info("Partner feedback {} marked fixed by admin {}", row.partner_feedback_id, admin.user_id)
            return _feedback_out(row)

        # Idempotent: accepting an already-logged item never opens a duplicate issue.
        if row.status in ("logged", "fixed") and row.github_issue_number is not None:
            return _feedback_out(row)

        issue_title = payload.title or f"{row.partner_kind} feedback on {row.about_path}"
        issue_body = (
            f"Story: {payload.story}\n\n"
            f"**Partner group:** {row.partner_kind}\n"
            f"**Page:** `{row.about_path}`\n\n"
            "---\n\n"
            f"{row.body}\n\n"
            "---\n"
            "*Triaged from partner feedback. No partner name or email is included.*"
        )
        issue_number = await _create_github_issue(
            title=f"[Partner feedback] {issue_title}",
            body=issue_body,
            labels=["partner-feedback"],
        )
        row.status = "logged"
        row.github_issue_number = issue_number
        db.commit()
        db.refresh(row)
        logger.info(
            "Partner feedback {} logged as #{} by admin {}",
            row.partner_feedback_id,
            issue_number,
            admin.user_id,
        )
        return _feedback_out(row)
