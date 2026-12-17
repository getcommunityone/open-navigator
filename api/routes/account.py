"""A signed-in reader deletes their own account (#4294).

``DELETE /api/me``, sign-in required (401 without it), ``Cache-Control: no-store``. 204 once the account and what is tied
to it are gone (``api/account_deletion.py`` says exactly what). If any part fails nothing is deleted and the answer is
503. Sign-in tokens aren't stored, so they need no clean-up: a token for a deleted account answers 401 everywhere.

Logs and spans carry the outcome only, never the user or the email.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from fastapi.responses import JSONResponse
from loguru import logger
from opentelemetry import trace
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from api.account_deletion import delete_account
from api.auth import require_auth
from api.database import get_db
from api.models import User

router = APIRouter(prefix="/me", tags=["account"])
tracer = trace.get_tracer(__name__)

CurrentUser = Annotated[User, Depends(require_auth)]
DbSession = Annotated[Session, Depends(get_db)]
NO_STORE = {"Cache-Control": "no-store"}


@router.delete("", status_code=204)
def delete_my_account(current_user: CurrentUser, db: DbSession):
    """Delete the signed-in reader's account and everything tied to it. This can't be undone."""
    with tracer.start_as_current_span("account.delete") as span:
        try:
            delete_account(db, current_user)
            db.commit()
        except SQLAlchemyError as exc:
            db.rollback()
            span.set_attribute("account.outcome", "failed")
            # Exception text can echo row values (bound parameters), so log only its type.
            logger.error("account: deletion failed, nothing deleted ({})", type(exc).__name__)
            return JSONResponse(
                status_code=503,
                content={"detail": "We couldn't delete your account. Nothing was changed."},
                headers=NO_STORE,
            )
        span.set_attribute("account.outcome", "deleted")
    logger.info("account: deleted by its owner")
    return Response(status_code=204, headers=NO_STORE)
