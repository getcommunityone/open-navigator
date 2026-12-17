"""A signed-in reader's email settings (#3578): how often topic alerts go, and stop all email.

Routes (prefix ``/api/me``), sign-in required (401 without it):

* ``GET /api/me/email-prefs`` answers ``{alert_frequency, all_off}``. A reader with no ``user_email_pref`` row has the
  defaults: ``weekly`` (alerts in the Monday email) and ``all_off: false``. Reading never writes a row.
* ``PUT /api/me/email-prefs`` with ``{alert_frequency?, all_off?}`` (at least one) changes them and answers
  ``{alert_frequency, all_off, changed}``. ``daily`` means one alert email on any day with a new match and none on
  other days (design Decision 5). ``site`` means no alert email: they show on the website only (#4295). ``all_off: true`` stops every email, the same as the "Stop all email" link, and is
  recorded in ``email_unsubscribe_event`` (scope ``all``, ``via='settings'``) only when it changed something;
  ``all_off: false`` turns email back on with each place's and topic's own setting as it was.

Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` ("API"). The issue's ``PUT /api/follows/alerts``
is not built: one topic's alerts go on or off with ``PUT /api/follows/notify`` (#3577), as the design says.

Every answer sends ``Cache-Control: no-store`` and the route is not on the response cache allowlist
(``tests/test_response_cache_allowlist_3540.py`` lists ``/api/me/email-prefs`` as never). Logs and spans name the
setting only, never the user, an address or a token (AGENTS.md "Our users' data").
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Response
from fastapi.responses import JSONResponse
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, model_validator
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from api.auth import require_auth
from api.database import get_db
from api.models import EmailUnsubscribeEvent, User, UserEmailPref

router = APIRouter(prefix="/me", tags=["email"])
tracer = trace.get_tracer(__name__)

NO_STORE = "no-store"
#: ``site`` (#4295): topic alerts show on the website only, and no email carries them.
AlertFrequency = Literal["weekly", "daily", "site"]
DEFAULT_FREQUENCY: AlertFrequency = "weekly"


class EmailPrefs(BaseModel):
    """The reader's email settings: ``weekly`` puts topic alerts in the Monday email, ``daily`` sends them on their
    own. ``all_off`` is true when the reader stopped all email."""

    alert_frequency: AlertFrequency = DEFAULT_FREQUENCY
    all_off: bool = False


class EmailPrefsUpdate(BaseModel):
    alert_frequency: AlertFrequency | None = None
    all_off: bool | None = None

    @model_validator(mode="after")
    def _one_at_least(self) -> EmailPrefsUpdate:
        if self.alert_frequency is None and self.all_off is None:
            raise ValueError("give alert_frequency, all_off or both")
        return self


class EmailPrefsState(EmailPrefs):
    # True only when this call changed something: the page fires GA on it, so a repeat click is never counted twice.
    changed: bool = False


def _prefs(row: UserEmailPref | None) -> EmailPrefs:
    if row is None:
        return EmailPrefs()
    return EmailPrefs(
        alert_frequency=row.alert_frequency or DEFAULT_FREQUENCY,
        all_off=row.all_off_at is not None,
    )


def _unavailable(db: Session, exc: SQLAlchemyError) -> JSONResponse:
    db.rollback()
    # The class name only: the error's text quotes the bound user id.
    logger.error("email prefs: database error {}", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": "Failed to change your email settings"},
        headers={"Cache-Control": NO_STORE},
    )


@router.get("/email-prefs", response_model=EmailPrefs)
async def get_email_prefs(
    response: Response,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db),
):
    """The signed-in reader's email settings (the defaults when they never changed them)."""
    response.headers["Cache-Control"] = NO_STORE
    try:
        return _prefs(db.get(UserEmailPref, current_user.user_id))
    except SQLAlchemyError as exc:
        return _unavailable(db, exc)


def _apply(
    db: Session, user_id: int, body: EmailPrefsUpdate, now: datetime
) -> tuple[UserEmailPref, bool, bool]:
    """(row, changed, stopped_all): the row after the change, whether anything changed, and whether this call stopped
    all email."""
    row = db.get(UserEmailPref, user_id)
    if row is None:
        row = UserEmailPref(
            user_id=user_id,
            alert_frequency=DEFAULT_FREQUENCY,
            all_off_at=None,
            updated_at=now,
        )
        db.add(row)
    changed = stopped_all = False
    if body.alert_frequency is not None and row.alert_frequency != body.alert_frequency:
        row.alert_frequency = body.alert_frequency
        changed = True
    if body.all_off is True and row.all_off_at is None:
        row.all_off_at = now
        changed = stopped_all = True
    elif body.all_off is False and row.all_off_at is not None:
        row.all_off_at = None
        changed = True
    if changed:
        row.updated_at = now
    if stopped_all:
        db.add(
            EmailUnsubscribeEvent(
                user_id=user_id,
                scope="all",
                target_uid=None,
                via="settings",
                created_at=now,
            )
        )
    return row, changed, stopped_all


@router.put("/email-prefs", response_model=EmailPrefsState)
async def put_email_prefs(
    body: EmailPrefsUpdate,
    response: Response,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db),
):
    """Change how often topic alerts go, or stop (or restart) all email."""
    response.headers["Cache-Control"] = NO_STORE
    user_id = current_user.user_id
    with tracer.start_as_current_span("email-prefs.put") as span:
        span.set_attribute("email_prefs.alert_frequency", body.alert_frequency or "")
        span.set_attribute(
            "email_prefs.all_off",
            "" if body.all_off is None else str(body.all_off).lower(),
        )
        try:
            for attempt in (1, 2):
                now = datetime.now(UTC)
                row, changed, _stopped = _apply(db, user_id, body, now)
                try:
                    db.commit()
                    break
                except IntegrityError:
                    # A second request created the row first: read it and apply the change again.
                    db.rollback()
                    if attempt == 2:
                        raise
        except (
            SQLAlchemyError
        ) as exc:  # caught inside the span, so its text isn't recorded there
            return _unavailable(db, exc)
        span.set_attribute("email_prefs.changed", changed)
    if changed:
        logger.info(
            "email prefs changed: alerts {}, all email {}",
            row.alert_frequency,
            "off" if row.all_off_at is not None else "on",
        )
    return EmailPrefsState(**_prefs(row).model_dump(), changed=changed)
