"""A government claims its hosted community page (#3912).

    POST /api/community-sites/{jurisdiction_id}/claim     (signed in)
    GET  /api/community-sites/{jurisdiction_id}/claim     (signed in) -> my claim, or null

The check is the person-claim check (``people-claim-and-privacy.md``, ``api/routes/person_claims.py``): the signed-in
user's sign-in email is hashed (sha256 of ``lower(btrim(email))``) and compared with ``person_government.email_sha256``
of the government's **current** officials. A match makes the claim 'verified' (``verified_via='official_email'``,
``person_id`` the matching official); anything else is 'pending' for review by hand. A rejected claim stays rejected.
Neither the email nor any hash is returned, stored on the claim or logged.

Only a government's page can be claimed: a community's page has no owner (design, "Who can claim or edit it"), so it
answers 409. A page that was taken down answers 410, as its detail route does.

    PUT  /api/community-sites/{jurisdiction_id}/statement (signed in, verified claim) -> "From [government]"

A verified claimant writes the government's own short description and links. The page shows them apart from the
record, labelled "From [government]"; nothing in the record can be typed over. An empty description with no links
removes the statement. The page reads it as ``from_government`` on ``GET /api/community-sites/{id}``, only while
the claim it was written under is still verified. Anyone else gets 403 (a pending or rejected claim, or no claim).
"""

from __future__ import annotations

import hmac
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.auth import require_auth
from api.database import get_db
from api.models import CommunitySiteClaim, CommunitySiteStatement, User
from api.routes.community_sites import (
    _TAKEDOWN_HIDDEN_SQL,
    STATEMENT_DESCRIPTION_MAX,
    STATEMENT_LINKS_MAX,
    GovernmentStatement,
    StatementLink,
    _ensure_takedown_table,
    hidden_page_error,
    statement_from_row,
)
from api.routes.person_claims import email_sha256
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/community-sites", tags=["community sites"])
tracer = trace.get_tracer(__name__)

CurrentUser = Annotated[User, Depends(require_auth)]
DbSession = Annotated[Session, Depends(get_db)]

_PLACE_SQL = """
    SELECT j.jurisdiction_id, j.is_government FROM public.jurisdictions j
    WHERE j.jurisdiction_id = $1 OR j.geoid = $1
    ORDER BY (j.jurisdiction_id = $1) DESC, j.jurisdiction_type
    LIMIT 1
"""

# email_sha256 through to_jsonb, as person_claims reads it, so an older serving copy without the column reads NULL
# (pending) instead of failing. Only current officials can claim for the government.
_OFFICIALS_SQL = """
    SELECT o.person_id, to_jsonb(o) ->> 'email_sha256' AS email_sha256
    FROM person_government o
    WHERE o.jurisdiction_id = $1 AND coalesce((to_jsonb(o) ->> 'is_current')::boolean, true)
"""


class SiteClaimOut(BaseModel):
    community_site_claim_id: int
    jurisdiction_id: str
    status: Literal["pending", "verified", "rejected"]
    verified_via: str | None = None
    created_at: datetime
    updated_at: datetime


def _out(c: CommunitySiteClaim) -> SiteClaimOut:
    return SiteClaimOut(
        community_site_claim_id=c.community_site_claim_id,
        jurisdiction_id=c.jurisdiction_id,
        status=c.status,
        verified_via=c.verified_via,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


def matching_official(officials: list[dict], user_hash: str | None) -> str | None:
    """The person_id of the first official whose email hash equals the user's, compared in constant time."""
    if not user_hash:
        return None
    for o in officials:
        h = o.get("email_sha256")
        if h and hmac.compare_digest(str(h), user_hash):
            return str(o["person_id"])
    return None


async def _place_and_officials(jurisdiction_id: str) -> tuple[str, list[dict]]:
    """(jurisdiction_id, current officials' hashes) for a claimable page; 404, 409 or 410 otherwise."""
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        place = await conn.fetchrow(_PLACE_SQL, jurisdiction_id)
        if place is None:
            raise HTTPException(status_code=404, detail="Unknown jurisdiction")
        jid = place["jurisdiction_id"]
        await _ensure_takedown_table(conn)
        if await conn.fetchrow(_TAKEDOWN_HIDDEN_SQL, jid):
            raise hidden_page_error()
        if not place["is_government"]:
            raise HTTPException(
                status_code=409,
                detail="A community's page has no owner. A civic group can suggest a link instead.",
            )
        rows = await conn.fetch(_OFFICIALS_SQL, jid)
    return jid, [dict(r) for r in rows]


def _find(db: Session, jid: str, user_id: int) -> CommunitySiteClaim | None:
    return (
        db.query(CommunitySiteClaim)
        .filter(CommunitySiteClaim.jurisdiction_id == jid, CommunitySiteClaim.user_id == user_id)
        .first()
    )


def _apply_check(claim: CommunitySiteClaim, person_id: str | None) -> None:
    """Verified on a match; pending otherwise unless already verified. A rejected claim is left as it is."""
    if claim.status == "rejected":
        return
    if person_id:
        claim.status, claim.verified_via, claim.person_id = "verified", "official_email", person_id
    elif claim.status != "verified":
        claim.status, claim.verified_via, claim.person_id = "pending", None, None


@router.post("/{jurisdiction_id}/claim", response_model=SiteClaimOut)
async def claim_community_site(jurisdiction_id: str, user: CurrentUser, db: DbSession) -> SiteClaimOut:
    """Claim a government's page as the signed-in user: verified through an official's address, else pending."""
    with tracer.start_as_current_span("community_site_claim") as span:
        span.set_attribute("jurisdiction_id", jurisdiction_id)
        jid, officials = await _place_and_officials(jurisdiction_id)
        person_id = matching_official(officials, email_sha256(user.email))
        claim = _find(db, jid, user.user_id)
        if claim is None:
            claim = CommunitySiteClaim(jurisdiction_id=jid, user_id=user.user_id, status="pending")
            db.add(claim)
        _apply_check(claim, person_id)
        try:
            db.commit()
        except IntegrityError:
            # A second request made the row first: apply this request's check to that row too.
            db.rollback()
            claim = _find(db, jid, user.user_id)
            if claim is None:
                raise HTTPException(status_code=409, detail="Claim could not be saved")
            _apply_check(claim, person_id)
            db.commit()
        db.refresh(claim)
        span.set_attribute("claim.status", claim.status)
        logger.info("Community page claim {} for {} by user {}: {}", claim.community_site_claim_id, jid, user.user_id, claim.status)
        return _out(claim)


@router.get("/{jurisdiction_id}/claim", response_model=SiteClaimOut | None)
async def get_my_community_site_claim(jurisdiction_id: str, user: CurrentUser, db: DbSession) -> SiteClaimOut | None:
    """The signed-in user's claim on this page, or null. Reads only the user's own row."""
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        place = await conn.fetchrow(_PLACE_SQL, jurisdiction_id)
    if place is None:
        raise HTTPException(status_code=404, detail="Unknown jurisdiction")
    claim = _find(db, place["jurisdiction_id"], user.user_id)
    return _out(claim) if claim else None


class StatementIn(BaseModel):
    """The government's own words for its page. Plain text; links are https only."""

    description: str | None = Field(None, max_length=STATEMENT_DESCRIPTION_MAX)
    links: list[StatementLink] = Field(default_factory=list, max_length=STATEMENT_LINKS_MAX)

    @field_validator("description")
    @classmethod
    def _description(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        return v or None


def _verified_claim(db: Session, jid: str, user_id: int) -> CommunitySiteClaim:
    claim = _find(db, jid, user_id)
    if claim is None or claim.status != "verified":
        raise HTTPException(
            status_code=403,
            detail="Only a verified claim can add the government's own links and description.",
        )
    return claim


def _statement_out(row: CommunitySiteStatement | None, name: str) -> GovernmentStatement | None:
    if row is None:
        return None
    return statement_from_row(
        {"description": row.description, "links": row.links or [], "updated_at": row.updated_at}, name
    )


async def _government_name(jurisdiction_id: str) -> str:
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        name = await conn.fetchval(_NAME_SQL, jurisdiction_id)
    return name or jurisdiction_id


_NAME_SQL = """
    SELECT coalesce(j.display_name, j.name) FROM public.jurisdictions j WHERE j.jurisdiction_id = $1 LIMIT 1
"""


@router.put("/{jurisdiction_id}/statement", response_model=GovernmentStatement | None)
async def put_community_site_statement(
    jurisdiction_id: str, body: StatementIn, user: CurrentUser, db: DbSession
) -> GovernmentStatement | None:
    """Set the government's own description and links ("From [government]"); a verified claim only."""
    with tracer.start_as_current_span("community_site_statement") as span:
        span.set_attribute("jurisdiction_id", jurisdiction_id)
        jid, _ = await _place_and_officials(jurisdiction_id)
        claim = _verified_claim(db, jid, user.user_id)
        row = db.query(CommunitySiteStatement).filter(CommunitySiteStatement.jurisdiction_id == jid).first()
        links = [link.model_dump() for link in body.links]
        if not body.description and not links:
            if row is not None:
                db.delete(row)
                db.commit()
            span.set_attribute("statement.removed", True)
            logger.info("Community page statement for {} removed by user {}", jid, user.user_id)
            return None
        if row is None:
            row = CommunitySiteStatement(jurisdiction_id=jid, community_site_claim_id=claim.community_site_claim_id)
            db.add(row)
        row.community_site_claim_id = claim.community_site_claim_id
        row.description = body.description
        row.links = links
        try:
            db.commit()
        except IntegrityError:
            # Another verified claimant saved this place's first statement at the same moment: write over theirs.
            db.rollback()
            row = db.query(CommunitySiteStatement).filter(CommunitySiteStatement.jurisdiction_id == jid).one()
            row.community_site_claim_id = claim.community_site_claim_id
            row.description = body.description
            row.links = links
            db.commit()
        db.refresh(row)
        span.set_attribute("statement.links", len(links))
        logger.info("Community page statement for {} saved by user {} ({} links)", jid, user.user_id, len(links))
        return _statement_out(row, await _government_name(jid))

