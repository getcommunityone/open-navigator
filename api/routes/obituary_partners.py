"""Obituary partners: funeral homes and organisations that push notices by API (#3239, epic #3238).

Admin (``require_admin``):
    POST /api/admin/obituary-partners   {name, website_url?, city?, state_code?} -> 201 {partner_id, api_key}

The API key is made here, shown once in the response, and never stored: only its SHA-256 hash goes in
``obituary_partner.api_key_hash`` (``api.models.ObituaryPartner``). A new partner is unverified; the partner
submission API (#3241) checks the hash. Privacy rule: ``web_docs/docs/development/obituary-privacy.md``.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from api.auth import require_admin
from api.database import get_db
from api.models import ObituaryPartner
from api.seo import STATE_NAMES

admin_router = APIRouter(
    prefix="/admin/obituary-partners",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)

tracer = trace.get_tracer(__name__)

#: Prefix on every partner key, so a leaked key is easy to recognise and revoke.
KEY_PREFIX = "obp_"


def hash_api_key(key: str) -> str:
    """The stored form of a partner API key (hex SHA-256)."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def new_api_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)


class ObituaryPartnerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    website_url: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=120)
    state_code: str | None = None

    @field_validator("name", "city", "website_url")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        v = " ".join(v.split()) if v else None
        return v or None

    @field_validator("website_url")
    @classmethod
    def _https(cls, v: str | None) -> str | None:
        if v and not v.lower().startswith(("https://", "http://")):
            raise ValueError("website_url must start with http:// or https://")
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


class ObituaryPartnerCreated(BaseModel):
    partner_id: uuid.UUID
    api_key: str = Field(description="Shown once. Only its hash is stored.")


@admin_router.post("", response_model=ObituaryPartnerCreated, status_code=201)
def create_obituary_partner(
    body: ObituaryPartnerCreate, db: Session = Depends(get_db)
) -> ObituaryPartnerCreated:
    with tracer.start_as_current_span("obituary_partners.create"):
        if not body.name:
            raise HTTPException(status_code=422, detail="name is required")
        key = new_api_key()
        partner = ObituaryPartner(
            name=body.name,
            website_url=body.website_url,
            city=body.city,
            state_code=body.state_code,
            state=STATE_NAMES.get(body.state_code) if body.state_code else None,
            verified=False,
            api_key_hash=hash_api_key(key),
        )
        db.add(partner)
        db.commit()
        db.refresh(partner)
        logger.info("obituary partner {} created (unverified)", partner.partner_id)
        return ObituaryPartnerCreated(partner_id=partner.partner_id, api_key=key)
