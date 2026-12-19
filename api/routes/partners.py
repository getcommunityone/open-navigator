"""Partner data-access API keys for researchers, local officials and legislatures (#4768).

    POST /api/partners/api-key (signed in) -> 201 {partner_api_key_id, api_key}

Reuses the hashed API-key pattern of ``api/routes/obituary_partners.py``: the key is created here, returned once in
the response, and never stored or logged. Only its SHA-256 hash goes into ``partner_api_key.api_key_hash``
(``api.models.PartnerApiKey``).
"""

from __future__ import annotations

import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from api.auth import require_auth
from api.database import get_db
from api.models import PartnerApiKey, User
from api.routes.obituary_partners import hash_api_key

router = APIRouter(prefix="/partners", tags=["partners"])
tracer = trace.get_tracer(__name__)

#: Distinct prefix on every partner data-access key, so a leaked key is easy to recognise and revoke.
KEY_PREFIX = "c1p_"

PartnerKind = Literal["researcher", "official", "legislature"]

CurrentUser = Annotated[User, Depends(require_auth)]
DbSession = Annotated[Session, Depends(get_db)]


def new_partner_api_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)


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
