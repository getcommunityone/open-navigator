"""#2595: the OAuth callback tells the app whether a sign-in created the account (GA4 sign_up) or not (login)."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from api.models import Base
from api.routes.auth import auth_redirect_params, get_or_create_user


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


def test_first_sign_in_is_sign_up(db):
    user = get_or_create_user(db, email="new@x.com", provider="google", oauth_id="g1", email_verified=True)
    assert auth_redirect_params("tok", user, "google") == {"token": "tok", "auth": "sign_up", "auth_method": "google"}


def test_returning_sign_in_is_login(db):
    get_or_create_user(db, email="a@x.com", provider="google", oauth_id="g1", email_verified=True)
    again = get_or_create_user(db, email="a@x.com", provider="google", oauth_id="g1", email_verified=True)
    assert auth_redirect_params("tok", again, "google")["auth"] == "login"


def test_linking_a_provider_to_an_existing_email_is_login(db):
    get_or_create_user(db, email="b@x.com", provider="google", oauth_id="g2", email_verified=True)
    linked = get_or_create_user(db, email="b@x.com", provider="github", oauth_id="h2", email_verified=True)
    params = auth_redirect_params("tok", linked, "github")
    assert params["auth"] == "login" and params["auth_method"] == "github"


def test_no_personal_data_in_params(db):
    user = get_or_create_user(db, email="c@x.com", provider="google", oauth_id="g3", full_name="Pat Q", email_verified=True)
    assert set(auth_redirect_params("tok", user, "google")) == {"token", "auth", "auth_method"}
