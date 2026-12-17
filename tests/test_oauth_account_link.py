"""Tests for the OAuth account-linking safety gate (get_or_create_user).

Guards against email-confusion account takeover: an OAuth login must not merge
into a pre-existing account (matched only by email) unless the provider attests
the email is verified. The (provider, oauth_id) match path is always safe.
"""
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from api.models import Base
from api.routes.auth import get_or_create_user


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


def test_new_user_created_even_if_unverified(db):
    # No existing account with this email → creation is fine regardless of
    # verification (there is nothing to take over).
    user = get_or_create_user(
        db, email="new@x.com", provider="google", oauth_id="g1", email_verified=False
    )
    assert user.user_id is not None
    assert user.email == "new@x.com"


def test_same_identity_relogin_needs_no_verification(db):
    get_or_create_user(
        db, email="a@x.com", provider="google", oauth_id="g1", email_verified=True
    )
    # Same (provider, oauth_id) → matched by stable provider id, not email.
    again = get_or_create_user(
        db, email="a@x.com", provider="google", oauth_id="g1", email_verified=False
    )
    assert again.oauth_id == "g1"


def test_relogin_refreshes_email_and_admin(db, monkeypatch):
    # Admin allowlist keyed on the user's current provider email. A relogin whose
    # provider email changed must refresh user.email so the request-time
    # is_admin_email(user.email) check in require_admin stays consistent and the
    # admin isn't silently locked out.
    monkeypatch.setenv("ADMIN_EMAILS", "new@x.com")
    user = get_or_create_user(
        db, email="old@x.com", provider="google", oauth_id="g1", email_verified=True
    )
    assert user.email == "old@x.com"
    assert user.is_admin is False  # old@x.com not in ADMIN_EMAILS

    same = get_or_create_user(
        db, email="new@x.com", provider="google", oauth_id="g1", email_verified=True
    )
    # Same identity (g1), but email changed at the provider and is now an admin.
    assert same.user_id == user.user_id
    assert same.email == "new@x.com"
    assert same.is_admin is True


def test_unverified_cross_provider_link_refused(db):
    get_or_create_user(
        db, email="v@x.com", provider="google", oauth_id="g1", email_verified=True
    )
    # Different provider claims the same email without verification → refuse.
    with pytest.raises(HTTPException) as excinfo:
        get_or_create_user(
            db,
            email="v@x.com",
            provider="facebook",
            oauth_id="f9",
            email_verified=False,
        )
    assert excinfo.value.status_code == 409


def test_verified_cross_provider_link_allowed(db):
    get_or_create_user(
        db, email="v@x.com", provider="google", oauth_id="g1", email_verified=True
    )
    linked = get_or_create_user(
        db, email="v@x.com", provider="github", oauth_id="h2", email_verified=True
    )
    assert linked.oauth_provider == "github"
    assert linked.oauth_id == "h2"


def test_oauth_state_expiration_and_naive_timestamps(db):
    """#1586: replacing datetime.utcnow() preserves naive DB timestamps and expiration checks."""
    from datetime import UTC, datetime, timedelta

    from api.models import OAuthState
    from api.routes.auth import _is_expired, _utcnow_naive

    now_naive = _utcnow_naive()
    assert now_naive.tzinfo is None

    expired_state = OAuthState(
        state_token="expired-tok",
        provider="google",
        expires_at=now_naive - timedelta(seconds=1),
    )
    fresh_state = OAuthState(
        state_token="fresh-tok",
        provider="google",
        expires_at=now_naive + timedelta(minutes=10),
    )
    db.add_all([expired_state, fresh_state])
    db.commit()

    stored_expired = db.query(OAuthState).filter(OAuthState.state_token == "expired-tok").one()
    stored_fresh = db.query(OAuthState).filter(OAuthState.state_token == "fresh-tok").one()
    assert _is_expired(stored_expired.expires_at) is True
    assert _is_expired(stored_fresh.expires_at) is False
    # Also safe against timezone-aware datetimes.
    assert _is_expired(datetime.now(UTC) - timedelta(seconds=5)) is True
    assert _is_expired(datetime.now(UTC) + timedelta(minutes=5)) is False

    user = get_or_create_user(
        db, email="ts@x.com", provider="google", oauth_id="g-ts", email_verified=True
    )
    assert user.last_login is not None
    assert user.last_login.tzinfo is None


def test_signin_links_to_an_email_only_newsletter_account_whatever_the_case(db):
    # #4251: confirming an email-only newsletter sign-up makes a verified account with a lower-case address and no
    # provider. A later OAuth sign-in with the same address (any case) finds that account instead of making a second.
    from api.models import User

    made = User(email="reader@x.com", is_verified=True, is_active=True)
    db.add(made)
    db.commit()
    again = get_or_create_user(
        db, email="Reader@X.com", provider="google", oauth_id="g9", email_verified=True
    )
    assert again.user_id == made.user_id
    assert again.oauth_provider == "google" and again.oauth_id == "g9"
    assert db.query(User).count() == 1
