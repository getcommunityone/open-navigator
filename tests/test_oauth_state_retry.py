"""#1577: a used, unknown or expired OAuth state sends the user back with a retry message, never a dead-end 400."""
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.database import get_db
from api.models import Base, OAuthState
from api.routes import auth as auth_routes


@pytest.fixture
def setup():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    app = FastAPI()
    app.include_router(auth_routes.router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: Session()
    return TestClient(app), Session


def _location(resp):
    assert resp.status_code == 302, resp.text
    return urlsplit(resp.headers["location"])


def test_unknown_state_redirects_home_with_retry_message(setup):
    client, _ = setup
    resp = client.get("/api/auth/callback/google?code=c&state=already-used", follow_redirects=False)
    loc = _location(resp)
    assert loc.path == "/"
    assert "sign in again" in parse_qs(loc.query)["error"][0]


def test_expired_state_redirects_to_its_page_keeping_scope_and_is_deleted(setup):
    client, Session = setup
    db = Session()
    db.add(OAuthState(state_token="old", provider="google", redirect_uri="/?state=GA",
                      expires_at=datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=1)))
    db.commit()
    resp = client.get("/api/auth/callback/google?code=c&state=old", follow_redirects=False)
    loc = _location(resp)
    q = parse_qs(loc.query)
    assert loc.path == "/" and q["state"] == ["GA"] and "sign in again" in q["error"][0]
    assert Session().query(OAuthState).filter_by(state_token="old").first() is None


def test_with_query_keeps_existing_params():
    assert auth_routes._with_query("/a", "error=x") == "/a?error=x"
    assert auth_routes._with_query("/?state=GA", "error=x") == "/?state=GA&error=x"
    assert auth_routes._with_query("/?state=GA#stories", "error=x") == "/?state=GA&error=x#stories"
