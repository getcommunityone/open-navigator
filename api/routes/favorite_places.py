"""A signed-in reader's favorite places (#2895): up to 10 cities to switch between in one click.

Routes (prefix ``/api/me``), sign-in required (401 without it):

* ``GET /api/me/places`` answers ``{places: [{jurisdiction_id, name, state_code, state, created_at}], limit: 10}``,
  oldest first.
* ``POST /api/me/places`` with ``{jurisdiction_id}``, or ``{state_code, city}`` for the place the header shows (it keeps
  a state and a city name, not an id; resolved to a city first, then a town, a county, the most populous on a tie), answers 201 and the place, 200 and the place when it is already
  saved (a no-op), 404 for a jurisdiction ``public.jurisdictions`` doesn't hold, and 422
  ``"You can save up to 10 places."`` past the limit. Nothing is dropped to make room.
* ``DELETE /api/me/places/{jurisdiction_id}`` answers 204, or 404 when it isn't saved.

Storage reuses ``user_locations`` (``api/models.py``): a favorite is a row with ``shared_level = 'city'`` and a
``jurisdiction_id``, so the feed (``/api/feed/config``) follows the same places. Only the jurisdiction is stored: its
name and state come from ``public.jurisdictions``, never a street address or coordinates the reader typed (AGENTS.md
"Our users' data"). Deleting the account removes them with the rest of the reader's locations
(``api/routes/data_deletion.py``).

Every answer sends ``Cache-Control: no-store`` and the route is not on the response cache allowlist. Logs and spans
name counts only, never the user or the place. Docs: ``web_docs/docs/development/favorite-places.md``.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import JSONResponse
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, field_validator, model_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.auth import require_auth
from api.database import get_db
from api.models import User, UserLocation

router = APIRouter(prefix="/me", tags=["favorites"])
tracer = trace.get_tracer(__name__)

MAX_FAVORITE_PLACES = 10
LIMIT_MESSAGE = "You can save up to 10 places."
FAVORITE_LEVEL = "city"
NO_STORE = "no-store"


class FavoritePlace(BaseModel):
    jurisdiction_id: str
    name: str
    state_code: str | None = None
    state: str | None = None
    created_at: datetime | None = None


class FavoritePlaces(BaseModel):
    places: list[FavoritePlace]
    limit: int = MAX_FAVORITE_PLACES


class FavoritePlaceIn(BaseModel):
    jurisdiction_id: str | None = None
    state_code: str | None = None
    city: str | None = None

    @field_validator("jurisdiction_id", "city")
    @classmethod
    def _trim(cls, v: str | None) -> str | None:
        v = (v or "").strip()
        if len(v) > 100:
            raise ValueError("must be at most 100 characters")
        return v or None

    @field_validator("state_code")
    @classmethod
    def _state(cls, v: str | None) -> str | None:
        v = (v or "").strip().upper()
        if v and (len(v) != 2 or not v.isalpha()):
            raise ValueError("state_code must be a 2-letter code")
        return v or None

    @model_validator(mode="after")
    def _a_place(self) -> FavoritePlaceIn:
        if not self.jurisdiction_id and not (self.state_code and self.city):
            raise ValueError("give jurisdiction_id, or state_code and city")
        return self


def lookup_jurisdiction(db: Session, jurisdiction_id: str) -> dict | None:
    """The served jurisdiction's name and state, or None when ``public.jurisdictions`` doesn't hold it."""
    row = (
        db.execute(
            text(
                "select jurisdiction_id, name, state_code, state_name "
                "from jurisdictions where jurisdiction_id = :jid limit 1"
            ),
            {"jid": jurisdiction_id},
        )
        .mappings()
        .first()
    )
    return dict(row) if row else None


def resolve_city(db: Session, state_code: str, city: str) -> str | None:
    """A state and a place name (the header's saved place) to one jurisdiction: a city first, then a town, a county;
    the most populous on a tie. None when nothing matches."""
    row = db.execute(
        text(
            "select jurisdiction_id from jurisdictions "
            "where state_code = :sc and lower(name) = lower(:city) "
            "and jurisdiction_type in ('city', 'town', 'county') "
            "order by case jurisdiction_type when 'city' then 0 when 'town' then 1 else 2 end, "
            "population desc nulls last, jurisdiction_id limit 1"
        ),
        {"sc": state_code, "city": city},
    ).first()
    return row[0] if row else None


def _favorites_query(db: Session, user_id: int):
    return db.query(UserLocation).filter(
        UserLocation.user_id == user_id,
        UserLocation.shared_level == FAVORITE_LEVEL,
        UserLocation.jurisdiction_id.isnot(None),
    )


def _out(loc: UserLocation) -> FavoritePlace:
    return FavoritePlace(
        jurisdiction_id=loc.jurisdiction_id,
        name=loc.name,
        state_code=loc.state_code,
        state=loc.state,
        created_at=loc.created_at,
    )


def _json(model: BaseModel, code: int) -> JSONResponse:
    return JSONResponse(model.model_dump(mode="json"), status_code=code, headers={"Cache-Control": NO_STORE})


@router.get("/places", response_model=FavoritePlaces)
def list_places(response: Response, user: User = Depends(require_auth), db: Session = Depends(get_db)):
    """The reader's saved places, oldest first."""
    with tracer.start_as_current_span("favorite_places.list") as span:
        rows = _favorites_query(db, user.user_id).order_by(UserLocation.created_at.asc(), UserLocation.id.asc()).all()
        span.set_attribute("favorites.count", len(rows))
        response.headers["Cache-Control"] = NO_STORE
        return FavoritePlaces(places=[_out(r) for r in rows])


@router.post(
    "/places",
    response_model=FavoritePlace,
    status_code=status.HTTP_201_CREATED,
    responses={200: {"model": FavoritePlace}, 404: {}, 422: {}},
)
def add_place(body: FavoritePlaceIn, user: User = Depends(require_auth), db: Session = Depends(get_db)):
    """Save a place. Saving one already saved is a no-op (200); an 11th is refused (422), never dropped."""
    with tracer.start_as_current_span("favorite_places.add") as span:
        jid = body.jurisdiction_id or resolve_city(db, body.state_code or "", body.city or "")
        jur = lookup_jurisdiction(db, jid) if jid else None
        if jur is None:
            raise HTTPException(status_code=404, detail="Unknown place.")
        jid = jur["jurisdiction_id"]
        existing = _favorites_query(db, user.user_id).filter(UserLocation.jurisdiction_id == jid).first()
        if existing is not None:
            span.set_attribute("favorites.duplicate", True)
            return _json(_out(existing), status.HTTP_200_OK)

        count = _favorites_query(db, user.user_id).count()
        span.set_attribute("favorites.count", count)
        if count >= MAX_FAVORITE_PLACES:
            raise HTTPException(status_code=422, detail=LIMIT_MESSAGE)

        # The reader may already follow this place in the feed at another level (county, state): one row per place
        # (uq_user_locations_user_jurisdiction), so saving it makes that row a favorite instead of adding a second one.
        loc = (
            db.query(UserLocation)
            .filter(UserLocation.user_id == user.user_id, UserLocation.jurisdiction_id == jid)
            .first()
        )
        if loc is not None:
            loc.shared_level = FAVORITE_LEVEL
        else:
            loc = UserLocation(
                user_id=user.user_id,
                name=jur["name"],
                shared_level=FAVORITE_LEVEL,
                # The first place a reader saves leads their feed only when they follow nothing else yet.
                is_primary=db.query(UserLocation).filter(UserLocation.user_id == user.user_id).count() == 0,
                state_code=jur.get("state_code"),
                state=jur.get("state_name"),
                jurisdiction_id=jid,
            )
            db.add(loc)
        try:
            db.commit()
        except IntegrityError:
            # A second request for the same place (a double click) won the race: answer as a repeat save.
            db.rollback()
            again = _favorites_query(db, user.user_id).filter(UserLocation.jurisdiction_id == jid).first()
            if again is not None:
                return _json(_out(again), status.HTTP_200_OK)
            raise HTTPException(status_code=500, detail="Failed to save the place") from None
        except Exception as exc:  # roll back, surface a clean 500
            db.rollback()
            span.record_exception(exc)
            logger.error("Saving a favorite place failed: {}", type(exc).__name__)
            raise HTTPException(status_code=500, detail="Failed to save the place") from exc
        db.refresh(loc)
        logger.info("Favorite place saved ({} of {})", count + 1, MAX_FAVORITE_PLACES)
        return _json(_out(loc), status.HTTP_201_CREATED)


@router.delete("/places/{jurisdiction_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_place(jurisdiction_id: str, user: User = Depends(require_auth), db: Session = Depends(get_db)):
    """Remove a saved place: 204, or 404 when the reader hasn't saved it."""
    with tracer.start_as_current_span("favorite_places.remove"):
        removed = (
            _favorites_query(db, user.user_id)
            .filter(UserLocation.jurisdiction_id == jurisdiction_id)
            .delete(synchronize_session=False)
        )
        if not removed:
            db.rollback()
            raise HTTPException(status_code=404, detail="That place isn't saved.")
        db.commit()
        return Response(status_code=status.HTTP_204_NO_CONTENT, headers={"Cache-Control": NO_STORE})
