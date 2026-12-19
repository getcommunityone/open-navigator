"""Obituary partners: funeral homes and organisations that push notices by API (#3239, epic #3238).

Admin (``require_admin``):
    POST /api/admin/obituary-partners   {name, website_url?, city?, state_code?} -> 201 {partner_id, api_key}

Partner submission API (#3241), ``Authorization: Bearer <partner key>``, 60 requests a minute per partner:
    POST   /api/v1/partners/obituaries        -> 201 {id, slug, status, url, privacy_flags}
    PUT    /api/v1/partners/obituaries/{id}   -> 200 same shape (the partner's own notices only)
    DELETE /api/v1/partners/obituaries/{id}   -> 200 same shape, status ``archived``

Nothing is saved unless ``confirm_open_license`` is exactly ``true`` (422). The text runs through
``core_lib.privacy.obituary.redact`` before it is stored as the served copy; the submitted text is kept privately.
A verified partner's notice with no privacy flag is ``published``; an unverified partner's notice, or any notice with a
flag, is ``pending_review`` (the moderation queue). Request docs: ``web_docs/docs/development/obituary-partner-api.md``.

The API key is made here, shown once in the response, and never stored: only its SHA-256 hash goes in
``obituary_partner.api_key_hash`` (``api.models.ObituaryPartner``). A new partner is unverified; the partner
submission API (#3241) checks the hash. Privacy rule: ``web_docs/docs/development/obituary-privacy.md``.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import secrets
import threading
import time
import unicodedata
import uuid
from collections import deque
from datetime import date, datetime, timezone
from typing import Literal

from core_lib.privacy.obituary import redact
from fastapi import APIRouter, Depends, Header, HTTPException, status
from loguru import logger
from opentelemetry import trace
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
    model_validator,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.auth import require_admin
from api.database import get_admin_db, get_db
from api.models import Obituary, ObituaryPartner
from api.seo import STATE_NAMES, site_url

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
    body: ObituaryPartnerCreate, db: Session = Depends(get_admin_db)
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


# ----------------------------------------------------------------------------------------------------------------------
# Partner submission API (#3241)
# ----------------------------------------------------------------------------------------------------------------------

partner_router = APIRouter(prefix="/v1/partners/obituaries", tags=["obituaries"])

#: Requests a partner may make in any rolling minute.
PARTNER_RATE_LIMIT = 60
_RATE_WINDOW_SECONDS = 60.0
_partner_hits: dict[str, deque[float]] = {}
_rate_lock = threading.Lock()


def clear_partner_rate_limits() -> None:
    """Forget every partner's recent requests (tests)."""
    with _rate_lock:
        _partner_hits.clear()


def _check_rate_limit(partner_id: str) -> None:
    now = time.monotonic()
    with _rate_lock:
        hits = _partner_hits.setdefault(partner_id, deque())
        while hits and now - hits[0] >= _RATE_WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= PARTNER_RATE_LIMIT:
            retry = max(1, int(_RATE_WINDOW_SECONDS - (now - hits[0])) + 1)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"limit is {PARTNER_RATE_LIMIT} requests a minute; try again in {retry} seconds",
                headers={"Retry-After": str(retry)},
            )
        hits.append(now)


def require_partner(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
) -> ObituaryPartner:
    """The partner whose key is in ``Authorization: Bearer <key>``; 401 for a missing or unknown key, 429 over the limit."""
    scheme, _, key = (authorization or "").partition(" ")
    key = key.strip()
    if scheme.lower() != "bearer" or not key:
        raise HTTPException(
            status_code=401, detail="partner API key required", headers={"WWW-Authenticate": "Bearer"}
        )
    partner = db.query(ObituaryPartner).filter(ObituaryPartner.api_key_hash == hash_api_key(key)).one_or_none()
    if partner is None:
        raise HTTPException(status_code=401, detail="unknown API key", headers={"WWW-Authenticate": "Bearer"})
    _check_rate_limit(str(partner.partner_id))
    return partner


class ServiceDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: dt.date | None = None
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


class PartnerObituaryIn(BaseModel):
    """A notice as a partner sends it. Unknown fields are refused so a typo never drops data silently."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=200)
    death_date: date
    obituary_text: str = Field(min_length=1, max_length=20000)
    confirm_open_license: StrictBool
    birth_date: date | None = None
    age: int | None = Field(default=None, ge=0, le=150)
    city: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    state_code: str | None = None
    photo_url: str | None = Field(default=None, max_length=500)
    service_details: ServiceDetails | None = None
    license_type: Literal["CC0", "CC-BY-4.0"] = "CC-BY-4.0"

    @field_validator("full_name", "city", "region")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        v = " ".join(v.split()) if v else None
        return v or None

    @field_validator("confirm_open_license")
    @classmethod
    def _must_confirm(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("confirm_open_license must be true: the notice is released under the chosen open licence")
        return v

    @field_validator("photo_url")
    @classmethod
    def _photo_https(cls, v: str | None) -> str | None:
        if v and not v.lower().startswith("https://"):
            raise ValueError("photo_url must start with https://")
        return v or None

    @field_validator("state_code")
    @classmethod
    def _state(cls, v: str | None) -> str | None:
        if not v:
            return None
        code = v.strip().upper()
        if code not in STATE_NAMES:
            raise ValueError(f"unknown state_code {v!r}")
        return code

    @model_validator(mode="after")
    def _dates(self) -> PartnerObituaryIn:
        if not self.full_name:
            raise ValueError("full_name is required")
        if not self.obituary_text.strip():
            raise ValueError("obituary_text is required")
        if self.birth_date and self.birth_date > self.death_date:
            raise ValueError("birth_date is after death_date")
        return self


class PartnerObituaryOut(BaseModel):
    id: uuid.UUID
    slug: str
    status: Literal["pending_review", "published", "archived"]
    url: str
    privacy_flags: list[dict[str, str]]


def slug_base(full_name: str, death_date: date) -> str:
    """``mary-ann-smith-2026``: ASCII words of the name and the year of death."""
    ascii_name = unicodedata.normalize("NFKD", full_name).encode("ascii", "ignore").decode("ascii")
    words = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    return f"{words or 'notice'}-{death_date.year}"


def _unique_slug(db: Session, full_name: str, death_date: date) -> str:
    base = slug_base(full_name, death_date)
    slug = base
    while db.query(Obituary.id).filter(Obituary.slug == slug).first() is not None:
        slug = f"{base}-{secrets.token_hex(3)}"
    return slug


def notice_url(slug: str) -> str:
    return f"{site_url()}/obituaries/{slug}"


#: Words that make a service location a public venue. "home" counts only as "funeral home": "the family home" is a
#: private residence, so its address must not go live without a moderator.
_VENUE = re.compile(
    r"\b(church|chapel|cathedral|parish|temple|synagogue|mosque|funeral home|mortuary|cemetery|memorial park|"
    r"crematory|hall|center|centre|lodge|club|park|school|auditorium|congregation|ministries|fellowship)\b",
    re.IGNORECASE,
)


def service_details_flags(details: ServiceDetails | None, deceased_name: str) -> list[dict[str, str]]:
    """Flags for the free text in ``service_details``, which ``redact`` doesn't see in the notice text.

    An address goes live only beside a named public venue (a church, funeral home, cemetery, hall ...). A location or
    time that names a living person (the redact rule would shorten or drop a name) also needs a moderator. The excerpt
    names the field, never its value, so a private address isn't copied into the flags.
    """
    if details is None:
        return []
    flags: list[dict[str, str]] = []
    if details.address and not (details.location_name and _VENUE.search(details.location_name)):
        flags.append({"kind": "address", "excerpt": "service_details.address is not beside a named public venue"})
    for name in ("location_name", "time"):
        value = getattr(details, name)
        if value:
            checked = redact(value, deceased_name)
            if checked.flags or checked.text.strip() != value.strip():
                flags.append({"kind": "unsure", "excerpt": f"service_details.{name} needs a moderator"})
    return flags


def _apply(notice: Obituary, body: PartnerObituaryIn, partner: ObituaryPartner) -> None:
    """Copy the body onto the row, run the privacy check and set the status.

    Any edit clears an earlier moderator review (``reviewed_at``/``reviewed_by``): the approved text is no longer the
    text being served.
    """
    result = redact(body.obituary_text, body.full_name)
    flags = [{"kind": f.kind, "excerpt": f.excerpt} for f in result.flags]
    flags += service_details_flags(body.service_details, body.full_name)
    notice.full_name = body.full_name
    notice.birth_date = body.birth_date
    notice.death_date = body.death_date
    notice.age = body.age
    notice.city = body.city
    notice.region = body.region
    notice.state_code = body.state_code
    notice.state = STATE_NAMES.get(body.state_code) if body.state_code else None
    notice.submitted_text = body.obituary_text
    notice.obituary_text = result.text
    notice.photo_url = body.photo_url
    notice.service_details = body.service_details.model_dump(mode="json", exclude_none=True) if body.service_details else None
    notice.license_type = body.license_type
    notice.rights_confirmed = True
    notice.privacy_flags = flags or None
    notice.reviewed_at = None
    notice.reviewed_by = None
    if partner.verified and not flags:
        notice.status = "published"
        notice.published_at = notice.published_at or datetime.now(timezone.utc)
    else:
        notice.status = "pending_review"
        notice.published_at = None


def _out(notice: Obituary) -> PartnerObituaryOut:
    return PartnerObituaryOut(
        id=notice.id,
        slug=notice.slug,
        status=notice.status,
        url=notice_url(notice.slug),
        privacy_flags=list(notice.privacy_flags or []),
    )


def _own_notice(db: Session, obituary_id: uuid.UUID, partner: ObituaryPartner) -> Obituary:
    """The partner's own notice; 404 for anyone else's, so a key can't learn which ids exist."""
    notice = db.get(Obituary, obituary_id)
    if notice is None or notice.source_partner_id != partner.partner_id:
        raise HTTPException(status_code=404, detail="notice not found")
    return notice


@partner_router.post("", response_model=PartnerObituaryOut, status_code=201)
def submit_obituary(
    body: PartnerObituaryIn,
    partner: ObituaryPartner = Depends(require_partner),
    db: Session = Depends(get_db),
) -> PartnerObituaryOut:
    with tracer.start_as_current_span("obituary_partners.submit") as span:
        notice = Obituary(
            id=uuid.uuid4(),
            slug=_unique_slug(db, body.full_name, body.death_date),
            source_partner_id=partner.partner_id,
        )
        _apply(notice, body, partner)
        db.add(notice)
        try:
            db.commit()
        except IntegrityError:
            # Two notices for the same name and year raced for one slug: retry once with a random suffix.
            db.rollback()
            notice.slug = f"{slug_base(body.full_name, body.death_date)}-{secrets.token_hex(3)}"
            db.add(notice)
            db.commit()
        db.refresh(notice)
        span.set_attribute("obituary.status", notice.status)
        span.set_attribute("obituary.flag_count", len(notice.privacy_flags or []))
        logger.info("obituary {} from partner {}: {}", notice.id, partner.partner_id, notice.status)
        return _out(notice)


@partner_router.put("/{obituary_id}", response_model=PartnerObituaryOut)
def update_obituary(
    obituary_id: uuid.UUID,
    body: PartnerObituaryIn,
    partner: ObituaryPartner = Depends(require_partner),
    db: Session = Depends(get_db),
) -> PartnerObituaryOut:
    with tracer.start_as_current_span("obituary_partners.update") as span:
        notice = _own_notice(db, obituary_id, partner)
        if notice.status == "archived":
            raise HTTPException(status_code=409, detail="notice is archived")
        _apply(notice, body, partner)
        db.commit()
        db.refresh(notice)
        span.set_attribute("obituary.status", notice.status)
        logger.info("obituary {} updated by partner {}: {}", notice.id, partner.partner_id, notice.status)
        return _out(notice)


@partner_router.delete("/{obituary_id}", response_model=PartnerObituaryOut)
def archive_obituary(
    obituary_id: uuid.UUID,
    partner: ObituaryPartner = Depends(require_partner),
    db: Session = Depends(get_db),
) -> PartnerObituaryOut:
    with tracer.start_as_current_span("obituary_partners.archive"):
        notice = _own_notice(db, obituary_id, partner)
        if notice.status != "archived":
            notice.status = "archived"
            notice.removed_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(notice)
        logger.info("obituary {} archived by partner {}", notice.id, partner.partner_id)
        return _out(notice)
