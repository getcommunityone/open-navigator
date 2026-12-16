"""A resident claims, corrects, hides or removes a quoted public comment they made (#1064).

    POST   /api/people/comments/{public_comment_id}/claim   body {requested_action, confirms_meeting, gist?, display_name?, note?}
    GET    /api/people/comments/{public_comment_id}/claim   -> the signed-in user's requests on that comment
    DELETE /api/people/comments/claims/{speaker_claim_id}  -> deletes the user's own request (their data)

All three need a signed-in user. We never look a resident up or email them: the quote itself is the way in, and the
person tells us only what they choose to (AGENTS.md, "Privacy and data ethics";
web_docs/docs/development/people-claim-and-privacy.md).

Verification is manual during the pilot. A claim or a correction needs ``confirms_meeting: true`` and the gist of what
they said, so a moderator can check it against the recording. Hide and remove need neither: a removal is honoured even
without full verification when the risk to the person is plausible, and a moderator decides. Every request is stored
``pending``. A hide or remove on a self-introduction (``comment_source`` ``passage_speaker``) clears that name at once
(#1281). A hide or remove on a quoted comment still waits until it is approved. ``display_name``, ``gist`` and ``note``
are never logged.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Path
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from api.auth import require_auth
from api.database import get_db
from api.models import SpeakerClaim, User
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/people/comments", tags=["speaker-claims"])

CurrentUser = Annotated[User, Depends(require_auth)]
DbSession = Annotated[Session, Depends(get_db)]
CommentId = Annotated[str, Path(min_length=1, max_length=200)]
tracer = trace.get_tracer(__name__)

MAX_GIST_CHARS = 2000
MAX_NOTE_CHARS = 4000
MAX_NAME_CHARS = 200
#: Open requests one user may hold on one comment, so the queue can't be flooded.
MAX_OPEN_PER_COMMENT = 5
#: Open requests one user may hold across all comments.
MAX_OPEN_PER_USER = 20

RequestedAction = Literal["claim", "correct", "hide", "remove", "feedback"]
NEEDS_VERIFICATION = {"claim", "correct"}

# Which served relation a quote's id is from. The data center quotes carry meeting_comment ids as
# data_center_comment_id; the stance quotes carry public_comment ids.
_COMMENT_SQL = """
    SELECT 'public_comment' AS source FROM public_comment WHERE public_comment_id = $1
    UNION ALL
    SELECT 'meeting_comment' AS source FROM meeting_comment WHERE meeting_comment_id = $1
    LIMIT 1
"""

# A self-introduction name is keyed by meeting_passage_speaker_id or meeting_speaker_intro_id (#1281). Looked up
# only after the comment tables miss, so a missing speaker mart does not block a comment claim.
_PASSAGE_SPEAKER_SQL = """
    SELECT 'passage_speaker' AS source FROM meeting_passage_speaker
     WHERE meeting_passage_speaker_id = $1 OR meeting_speaker_intro_id = $1
    LIMIT 1
"""


def _clean(v: str | None) -> str | None:
    v = " ".join(v.split()) if v else None
    return v or None


class SpeakerClaimIn(BaseModel):
    requested_action: RequestedAction
    confirms_meeting: bool = False
    gist: str | None = Field(default=None, max_length=MAX_GIST_CHARS)
    display_name: str | None = Field(default=None, max_length=MAX_NAME_CHARS)
    note: str | None = Field(default=None, max_length=MAX_NOTE_CHARS)

    @field_validator("gist", "display_name", "note")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        return _clean(v)

    @model_validator(mode="after")
    def _rules(self) -> SpeakerClaimIn:
        if self.requested_action in NEEDS_VERIFICATION:
            if not self.confirms_meeting:
                raise ValueError("confirm that you spoke at this meeting")
            if not self.gist:
                raise ValueError("tell us the gist of what you said, so we can check it against the recording")
        if self.requested_action == "claim" and not self.display_name:
            raise ValueError("a claim needs the full name or organization to show")
        if self.requested_action == "correct" and not (self.display_name or self.note):
            raise ValueError("a correction needs the right name or a note saying what is wrong")
        if self.requested_action == "feedback" and not self.note:
            raise ValueError("feedback needs a note")
        if self.requested_action in ("hide", "remove") and self.display_name:
            raise ValueError("hide and remove don't take a name")
        return self


class SpeakerClaimOut(BaseModel):
    speaker_claim_id: int
    public_comment_id: str
    requested_action: RequestedAction
    status: Literal["pending", "approved", "rejected"]
    created_at: datetime


def _out(c: SpeakerClaim) -> SpeakerClaimOut:
    return SpeakerClaimOut(
        speaker_claim_id=c.speaker_claim_id,
        public_comment_id=c.public_comment_id,
        requested_action=c.requested_action,
        status=c.status,
        created_at=c.created_at,
    )


async def comment_source(public_comment_id: str) -> str | None:
    """``public_comment``, ``meeting_comment`` or ``passage_speaker`` when the id is served, else None."""
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(_COMMENT_SQL, public_comment_id)
        if rows:
            return rows[0]["source"]
        try:
            rows = await conn.fetch(_PASSAGE_SPEAKER_SQL, public_comment_id)
        except asyncpg.exceptions.PostgresError as exc:
            logger.warning("passage-speaker claim lookup unavailable ({})", exc)
            return None
    return rows[0]["source"] if rows else None


@router.post("/{public_comment_id}/claim", response_model=SpeakerClaimOut, status_code=201)
async def claim_comment(
    public_comment_id: CommentId,
    body: SpeakerClaimIn,
    user: CurrentUser,
    db: DbSession,
) -> SpeakerClaimOut:
    """Ask to claim, correct, hide or remove a quoted comment, or send feedback. Stored ``pending``."""
    with tracer.start_as_current_span("speaker_claims.claim") as span:
        comment_id = public_comment_id.strip()
        span.set_attribute("requested_action", body.requested_action)
        source = await comment_source(comment_id)
        if source is None:
            raise HTTPException(status_code=404, detail="No quoted comment with that id")
        pending = db.query(SpeakerClaim).filter(
            SpeakerClaim.user_id == user.user_id, SpeakerClaim.status == "pending"
        )
        if pending.count() >= MAX_OPEN_PER_USER:
            raise HTTPException(status_code=429, detail="You have many open requests; we'll review them first")
        if pending.filter(SpeakerClaim.public_comment_id == comment_id).count() >= MAX_OPEN_PER_COMMENT:
            raise HTTPException(status_code=429, detail="You already have several open requests on this comment")
        claim = SpeakerClaim(
            public_comment_id=comment_id,
            comment_source=source,
            user_id=user.user_id,
            requested_action=body.requested_action,
            status="pending",
            confirms_meeting=body.confirms_meeting,
            gist=body.gist,
            display_name=body.display_name,
            note=body.note,
        )
        db.add(claim)
        db.commit()
        db.refresh(claim)
        logger.info(
            "Speaker claim {} on comment {} by user {}: {} (pending)",
            claim.speaker_claim_id, comment_id, user.user_id, body.requested_action,
        )
        return _out(claim)


@router.get("/{public_comment_id}/claim", response_model=list[SpeakerClaimOut])
def my_comment_claims(public_comment_id: CommentId, user: CurrentUser, db: DbSession) -> list[SpeakerClaimOut]:
    """The signed-in user's own requests on this comment, newest first (never anyone else's)."""
    with tracer.start_as_current_span("speaker_claims.list"):
        rows = (
            db.query(SpeakerClaim)
            .filter(SpeakerClaim.public_comment_id == public_comment_id.strip(), SpeakerClaim.user_id == user.user_id)
            .order_by(SpeakerClaim.created_at.desc(), SpeakerClaim.speaker_claim_id.desc())
            .all()
        )
        return [_out(c) for c in rows]


@router.delete("/claims/{speaker_claim_id}", status_code=204)
def delete_comment_claim(speaker_claim_id: int, user: CurrentUser, db: DbSession) -> None:
    """Delete one of the user's own requests and everything they typed in it. Anyone else's id answers 404."""
    with tracer.start_as_current_span("speaker_claims.delete"):
        claim = db.get(SpeakerClaim, speaker_claim_id)
        if claim is None or claim.user_id != user.user_id:
            raise HTTPException(status_code=404, detail="No such request")
        db.delete(claim)
        db.commit()
        logger.info("Speaker claim {} deleted by its user {}", speaker_claim_id, user.user_id)
