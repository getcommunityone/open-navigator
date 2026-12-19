"""Claim an organization's page, ask for a correction or removal, and propose its own words (#4316).

    POST /api/organizations/claim                                  body {master_org_id}
    GET  /api/organizations/claim?master_org_id=...
    POST /api/organizations/claim/{organization_claim_id}/edits    body {field, new_value}
    GET  /api/organizations/claim/from-organization?master_org_id=...   (public)

Verification is by domain. A claim is 'verified' only when the signed-in user's verified sign-in email is on the
domain of the organization's own website as we already hold it. A shared email domain (gmail.com and similar) never
verifies, and neither does an organization whose recorded website is itself on a shared host (a Facebook page, say).
Every other claim is 'pending' for review by hand (the review screen is #1070).

A claimant's name and email are never returned and never logged. Edits (description, website, contact) need a
verified claim; a correction or removal request is allowed on a pending claim too. Every edit is stored 'pending':
only an approved description, website or contact is shown, labelled "From [organization]", apart from the record.
A claimed page is not an endorsement (AGENTS.md, "Nonprofit and neutral"). Design:
web_docs/docs/development/people-claim-and-privacy.md.
"""

from __future__ import annotations

import hmac
from datetime import datetime
from typing import Annotated, Any, Literal
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.auth import require_auth
from api.database import get_db
from api.models import OrganizationClaim, OrganizationProfileEdit, User
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/organizations/claim", tags=["organization-claims"])

CurrentUser = Annotated[User, Depends(require_auth)]
DbSession = Annotated[Session, Depends(get_db)]
tracer = trace.get_tracer(__name__)

MAX_VALUE_CHARS = 4000
VERIFIED_FIELDS = {"description", "website_url", "contact"}
EditField = Literal["description", "website_url", "contact", "correction", "removal"]

# Mailbox and social hosts anyone can sign up on. An email there says nothing about who runs an organization, and a
# recorded website on one of them (a page, not the organization's own domain) can't prove it either.
SHARED_DOMAINS = frozenset(
    {
        "gmail.com", "googlemail.com", "yahoo.com", "ymail.com", "rocketmail.com", "outlook.com", "hotmail.com",
        "live.com", "msn.com", "aol.com", "icloud.com", "me.com", "mac.com", "proton.me", "protonmail.com",
        "pm.me", "gmx.com", "gmx.net", "mail.com", "zoho.com", "yandex.com", "comcast.net", "att.net",
        "sbcglobal.net", "verizon.net", "cox.net", "charter.net", "bellsouth.net", "earthlink.net",
        "facebook.com", "instagram.com", "linkedin.com", "twitter.com", "x.com", "youtube.com", "tiktok.com",
        "google.com", "sites.google.com", "wixsite.com", "wix.com", "weebly.com", "squarespace.com",
        "wordpress.com", "blogspot.com", "godaddysites.com", "github.io", "linktr.ee", "carrd.co", "business.site",
    }
)

# The organization's own website, read from whichever organization table holds it. A table that isn't in the serving
# copy yet reads as no website, so the claim waits for review rather than failing.
_ORG_SQL = {
    "mdm_organization": "SELECT website AS website_url FROM mdm_organization WHERE master_org_id = $1 LIMIT 1",
    "mdm_organization_short_term_rental": (
        "SELECT website_url FROM mdm_organization_short_term_rental WHERE master_org_id = $1 LIMIT 1"
    ),
    "mdm_organization_data_center": (
        "SELECT website_url FROM mdm_organization_data_center WHERE master_org_id = $1 LIMIT 1"
    ),
}


def host_of(value: str | None) -> str | None:
    """Lower-case host of a URL or bare domain, without ``www.`` and any port; None when there isn't one."""
    raw = (value or "").strip()
    if not raw:
        return None
    if "://" not in raw:
        raw = "https://" + raw
    try:
        host = (urlparse(raw).hostname or "").lower().rstrip(".")
    except ValueError:
        return None
    if host.startswith("www."):
        host = host[4:]
    return host if "." in host else None


def email_domain(email: str | None) -> str | None:
    """Lower-case domain of an email address; None when it isn't one."""
    norm = (email or "").strip().lower()
    if norm.count("@") != 1:
        return None
    domain = norm.split("@", 1)[1].rstrip(".")
    return domain if "." in domain else None


def _is_shared(domain: str) -> bool:
    return any(domain == d or domain.endswith("." + d) for d in SHARED_DOMAINS)


def email_matches_site(email: str | None, website_url: str | None) -> bool:
    """True when ``email`` is on the organization's own website domain.

    The email's domain must equal the site's host, or be a subdomain of it (``mail.example.org`` for
    ``example.org``). A shared domain on either side never matches, and a sibling or a parent domain doesn't.
    """
    mail, site = email_domain(email), host_of(website_url)
    if not mail or not site or _is_shared(mail) or _is_shared(site):
        return False
    return hmac.compare_digest(mail, site) or mail.endswith("." + site)


class ClaimIn(BaseModel):
    master_org_id: str = Field(..., min_length=1, max_length=64)

    @field_validator("master_org_id")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("master_org_id is required")
        return v


class ClaimOut(BaseModel):
    organization_claim_id: int
    master_org_id: str
    status: Literal["pending", "verified", "rejected"]
    verified_via: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class EditIn(BaseModel):
    field: EditField
    new_value: str = Field(..., min_length=1, max_length=MAX_VALUE_CHARS)

    @field_validator("new_value")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("new_value is required")
        return v


class EditOut(BaseModel):
    organization_profile_edit_id: int
    organization_claim_id: int
    field: EditField
    new_value: str
    status: Literal["pending", "approved", "rejected"]
    created_at: datetime | None = None


class FromOrganization(BaseModel):
    """What the organization itself says, approved and shown apart from the record."""

    master_org_id: str
    description: str | None = None
    website_url: str | None = None
    contact: str | None = None


def _claim_out(c: OrganizationClaim) -> ClaimOut:
    return ClaimOut(
        organization_claim_id=c.organization_claim_id,
        master_org_id=c.master_org_id,
        status=c.status,
        verified_via=c.verified_via,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


def _is_https_url(value: str) -> bool:
    try:
        u = urlparse(value)
    except ValueError:
        return False
    return u.scheme == "https" and bool(u.netloc) and " " not in value


async def _organization_site(master_org_id: str) -> tuple[bool, str | None]:
    """(exists, website_url) for an organization, read from the serving copy."""
    pool = await get_db_pool()
    exists, site = False, None
    async with pool.acquire() as conn:
        for table, sql in _ORG_SQL.items():
            if not await conn.fetchval("SELECT to_regclass($1) IS NOT NULL", table):
                continue
            rows = await conn.fetch(sql, master_org_id)
            if rows:
                exists = True
                site = site or rows[0]["website_url"]
    return exists, site


def _lookup(db: Session, master_org_id: str, user_id: int) -> OrganizationClaim | None:
    return (
        db.query(OrganizationClaim)
        .filter(OrganizationClaim.master_org_id == master_org_id, OrganizationClaim.user_id == user_id)
        .first()
    )


@router.post("", response_model=ClaimOut)
async def claim_organization(body: ClaimIn, user: CurrentUser, db: DbSession) -> ClaimOut:
    """Claim an organization's page as the signed-in user."""
    with tracer.start_as_current_span("organization_claims.claim") as span:
        span.set_attribute("org.master_org_id", body.master_org_id)
        exists, website_url = await _organization_site(body.master_org_id)
        if not exists:
            raise HTTPException(status_code=404, detail="No organization with that id")

        matched = bool(user.is_verified) and email_matches_site(user.email, website_url)

        claim = _lookup(db, body.master_org_id, user.user_id)
        if claim is None:
            claim = OrganizationClaim(master_org_id=body.master_org_id, user_id=user.user_id, status="pending")
            db.add(claim)
        if claim.status != "rejected":
            if matched:
                claim.status, claim.verified_via = "verified", "website_domain"
            elif claim.status != "verified":
                claim.status, claim.verified_via = "pending", None
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            claim = _lookup(db, body.master_org_id, user.user_id)
            if claim is None:
                raise HTTPException(status_code=409, detail="Claim could not be saved")
        db.refresh(claim)
        span.set_attribute("claim.status", claim.status)
        # Ids and status only: never the email, its domain or the user's name.
        logger.info(
            "Organization claim {} for {} by user {}: {}",
            claim.organization_claim_id, body.master_org_id, user.user_id, claim.status,
        )
        return _claim_out(claim)


@router.get("", response_model=ClaimOut | None)
def get_my_claim(
    user: CurrentUser,
    db: DbSession,
    master_org_id: Annotated[str, Query(min_length=1, max_length=64)],
) -> ClaimOut | None:
    """The signed-in user's claim on this organization, or null."""
    with tracer.start_as_current_span("organization_claims.get"):
        claim = _lookup(db, master_org_id.strip(), user.user_id)
        return _claim_out(claim) if claim else None


@router.get("/from-organization", response_model=FromOrganization)
def from_organization(
    db: DbSession,
    master_org_id: Annotated[str, Query(min_length=1, max_length=64)],
) -> FromOrganization:
    """The newest approved description, website and contact the organization gave. Public; names nobody."""
    with tracer.start_as_current_span("organization_claims.from_organization"):
        org_id = master_org_id.strip()
        rows = (
            db.query(OrganizationProfileEdit.field, OrganizationProfileEdit.new_value)
            .join(
                OrganizationClaim,
                OrganizationClaim.organization_claim_id == OrganizationProfileEdit.organization_claim_id,
            )
            .filter(
                OrganizationClaim.master_org_id == org_id,
                OrganizationClaim.status == "verified",
                OrganizationProfileEdit.status == "approved",
                OrganizationProfileEdit.field.in_(sorted(VERIFIED_FIELDS)),
            )
            .order_by(OrganizationProfileEdit.organization_profile_edit_id.desc())
            .all()
        )
        newest: dict[str, Any] = {}
        for field, value in rows:
            newest.setdefault(field, value)
        return FromOrganization(master_org_id=org_id, **newest)


@router.post("/{organization_claim_id}/edits", response_model=EditOut, status_code=201)
def propose_edit(
    organization_claim_id: int,
    body: EditIn,
    user: CurrentUser,
    db: DbSession,
) -> EditOut:
    """Store a proposed edit, correction request or removal request as pending."""
    with tracer.start_as_current_span("organization_claims.edit") as span:
        span.set_attribute("edit.field", body.field)
        claim = db.get(OrganizationClaim, organization_claim_id)
        # Another user's claim reads as missing: don't confirm it exists.
        if claim is None or claim.user_id != user.user_id:
            raise HTTPException(status_code=404, detail="Claim not found")
        if claim.status == "rejected":
            raise HTTPException(status_code=403, detail="This claim was not approved")
        if body.field in VERIFIED_FIELDS and claim.status != "verified":
            raise HTTPException(
                status_code=403,
                detail="Page edits need a verified claim; you can still ask for a correction or removal",
            )
        if body.field == "website_url" and not _is_https_url(body.new_value):
            raise HTTPException(status_code=422, detail="website_url must be an https:// URL")

        edit = OrganizationProfileEdit(
            organization_claim_id=claim.organization_claim_id,
            field=body.field,
            new_value=body.new_value,
            status="pending",
        )
        db.add(edit)
        db.commit()
        db.refresh(edit)
        logger.info(
            "Organization edit {} ({}) on claim {} stored pending",
            edit.organization_profile_edit_id, body.field, claim.organization_claim_id,
        )
        return EditOut(
            organization_profile_edit_id=edit.organization_profile_edit_id,
            organization_claim_id=edit.organization_claim_id,
            field=edit.field,
            new_value=edit.new_value,
            status=edit.status,
            created_at=edit.created_at,
        )
