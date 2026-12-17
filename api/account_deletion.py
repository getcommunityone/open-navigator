"""Deleting a reader's account and everything tied to it (#4294).

One function, :func:`delete_account`, used by ``DELETE /api/me`` (Settings) and by Facebook's data deletion callback
(``api/routes/data_deletion.py``). An account deleted by hand (an email request) must go through it too: removing only
the ``user`` row would undo the hide and remove requests below.

What happens, in one transaction the caller commits:

* **Hide and remove requests stay in force, without the person.** A resident who asked us to hide their name or remove
  their quote (``speaker_claim``) must not have it shown again because they left. A pending or approved hide or remove
  keeps only the quote's id, the action and its status: the account, the name and everything they typed are cleared
  (migration 132 lets ``speaker_claim.user_id`` be null). If a database hasn't run 132 the clearing is refused, so the
  whole deletion fails and nothing changes; it never goes ahead and brings a name back.
* **Rows keyed by email or by a plain id go:** pending newsletter sign-ups for the address, other readers' follows of
  this account, and the address on contact form messages (the rest of that row stays so its issue link works).
* **The ``user`` row goes, and the database takes the rest with it.** Every other table that names a user cascades, or
  clears the id (``job_application_link``). ``tests/test_account_deletion_4294.py`` fails if a new one does neither.

Never log the user, the email or anything they typed.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy import func
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from api.models import (
    ContactSubmission,
    NewsletterSignup,
    SocialFollow,
    SpeakerClaim,
    User,
    UserLocation,
)


def _missing_table(err: Exception) -> bool:
    """Postgres's undefined_table code, or SQLite's words. Not a missing column: Postgres words that almost the same, and
    skipping it would let the account go without clearing (or keeping) what it should."""
    orig = getattr(err, "orig", None)
    code = getattr(orig, "pgcode", None) or getattr(orig, "sqlstate", None)
    return code == "42P01" or "no such table" in str(orig).lower()


def _if_table_exists(db: Session, step: Callable[[], Any]) -> None:
    """Run one step in a savepoint. A database that hasn't created that table yet has nothing to clear; any other
    failure stops the deletion."""
    try:
        with db.begin_nested():
            step()
    except (OperationalError, ProgrammingError) as err:
        if not _missing_table(err):
            raise


def delete_account(db: Session, user: User) -> None:
    """Delete ``user`` and what is tied to them. The caller commits, and rolls back on any error."""
    uid = getattr(user, "user_id", None)
    email = str(getattr(user, "email", None) or "").strip().lower()

    if uid is not None:
        _if_table_exists(
            db,
            lambda: db.query(SpeakerClaim)
            .filter(
                SpeakerClaim.user_id == uid,
                SpeakerClaim.requested_action.in_(("hide", "remove")),
                SpeakerClaim.status.in_(("pending", "approved")),
            )
            .update(
                {
                    SpeakerClaim.user_id: None,
                    SpeakerClaim.display_name: None,
                    SpeakerClaim.gist: None,
                    SpeakerClaim.note: None,
                },
                synchronize_session=False,
            ),
        )
        # #2895: the foreign key covers Postgres; this covers a database without it.
        _if_table_exists(
            db,
            lambda: db.query(UserLocation).filter(UserLocation.user_id == uid).delete(synchronize_session=False),
        )
        _if_table_exists(
            db,
            lambda: db.query(SocialFollow)
            .filter(SocialFollow.target_type == "user", SocialFollow.target_id == uid)
            .delete(synchronize_session=False),
        )
    if email:
        _if_table_exists(
            db,
            lambda: db.query(NewsletterSignup)
            .filter(NewsletterSignup.email == email)
            .delete(synchronize_session=False),
        )
        _if_table_exists(
            db,
            lambda: db.query(ContactSubmission)
            .filter(func.lower(ContactSubmission.sender_email) == email)
            .update({ContactSubmission.sender_email: None}, synchronize_session=False),
        )
    db.delete(user)
