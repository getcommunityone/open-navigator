"""GET /api/jurisdiction/{jurisdiction_id}/photo: the place's header photo with its credit (#2327).

Reads ``place_photo`` (one row per jurisdiction: a Wikimedia Commons file, the banner P948 preferred over the main image
P18) through the connection search_path (public in dev, gold in prod).

- Until the mart is published the answer is ``available: false, photo: null``.
- A place with no row is ``available: true, photo: null``: the header shows a plain background.
- Only freely licensed files are served (public domain, CC0, CC BY, CC BY-SA). The mart already filters them; this
  route checks again so a file without a clear free licence never reaches the page, and it needs a credit author and
  an https image and Commons page. No stock or invented image is ever returned (CLAUDE.md "No Fabricated Data").
"""

from __future__ import annotations

import re
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/jurisdiction", tags=["jurisdiction"])
tracer = trace.get_tracer(__name__)

PLACE_PHOTO_SQL = """
    SELECT place_photo_id, jurisdiction_id, image_url, credit_author, license, license_url,
           commons_page_url, source_property
    FROM place_photo
    WHERE jurisdiction_id = $1
    LIMIT 1
"""

# Public domain, CC0, CC BY and CC BY-SA (any version or port). Not NC, not ND, not "fair use".
_FREE_LICENSE = re.compile(
    r"^(public domain|pd(-[a-z0-9.-]+)?|cc0( 1\.0)?|cc[ -]by( [0-9.]+)?([ -][a-z]{2})?|cc[ -]by-sa( [0-9.]+)?([ -][a-z]{2})?)$",
    re.IGNORECASE,
)
_JID = re.compile(r"^[A-Za-z0-9_.:-]{1,120}$")


def is_free_license(license_name: str | None) -> bool:
    """True for public domain, CC0, CC BY and CC BY-SA names as Commons reports them ("CC BY-SA 4.0", "CC0", "Public domain")."""
    return bool(license_name) and bool(_FREE_LICENSE.match(license_name.strip()))


class PlacePhoto(BaseModel):
    place_photo_id: str
    jurisdiction_id: str
    image_url: str
    credit_author: str
    license: str
    license_url: str | None = None
    commons_page_url: str
    source_property: str | None = None  # P948 (banner) or P18 (main image)


class PlacePhotoResponse(BaseModel):
    jurisdiction_id: str
    available: bool = True  # False until place_photo is published on this database
    photo: PlacePhoto | None = None


def servable_photo(row: Any) -> PlacePhoto | None:
    """The row as a PlacePhoto when it is free, credited and https; otherwise None."""
    if row is None:
        return None
    d = dict(row)
    if not is_free_license(d.get("license")):
        return None
    if not (d.get("credit_author") or "").strip():
        return None
    for key in ("image_url", "commons_page_url"):
        if not str(d.get(key) or "").startswith("https://"):
            return None
    if d.get("license_url") and not str(d["license_url"]).startswith(
        ("https://", "http://")
    ):
        d["license_url"] = None
    return PlacePhoto(
        **{
            k: (str(v) if v is not None else None)
            for k, v in d.items()
            if k in PlacePhoto.model_fields
        }
    )


@router.get("/{jurisdiction_id}/photo", response_model=PlacePhotoResponse)
async def get_place_photo(jurisdiction_id: str) -> PlacePhotoResponse:
    """The place's Commons header photo and credit, or ``photo: null`` (plain background)."""
    if not _JID.match(jurisdiction_id):
        raise HTTPException(status_code=400, detail="Invalid jurisdiction id")
    with tracer.start_as_current_span("place-photo") as span:
        span.set_attribute("jurisdiction.id", jurisdiction_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                try:
                    row = await conn.fetchrow(PLACE_PHOTO_SQL, jurisdiction_id)
                except (
                    asyncpg.exceptions.UndefinedTableError,
                    asyncpg.exceptions.UndefinedColumnError,
                ) as e:
                    logger.warning("place_photo not available: {}", e)
                    span.set_attribute("place_photo.available", False)
                    return PlacePhotoResponse(
                        jurisdiction_id=jurisdiction_id, available=False
                    )
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("place photo query failed for {}: {}", jurisdiction_id, e)
            raise HTTPException(
                status_code=500, detail="Failed to load the place photo"
            ) from None
        photo = servable_photo(row)
        span.set_attribute("place_photo.found", row is not None)
        span.set_attribute("place_photo.served", photo is not None)
        return PlacePhotoResponse(jurisdiction_id=jurisdiction_id, photo=photo)
