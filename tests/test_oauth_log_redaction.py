"""#1582: OAuth diagnostic logs carry provider and outcome only, never credentials, response bodies, names or emails."""
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from loguru import logger
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.database import get_db
from api.models import Base, OAuthState
from api.routes import auth as auth_routes

SECRETS = [
    "ACCESS-TOKEN-SENTINEL-0123456789abcdef",
    "CLIENT-SECRET-SENTINEL",
    "Alice Exampleton",
    "alice.exampleton@example.org",
    "alice_exampleton",
    "BODY-SENTINEL-do-not-log",
    "987654321",
    "FB-APP-SECRET-SENTINEL",
]


class FakeResponse:
    def __init__(self, status_code, payload, text=None):
        self.status_code = status_code
        self._payload = payload
        self.text = text if text is not None else str(payload)
        self.headers = {"set-cookie": "BODY-SENTINEL-do-not-log"}

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def _fake_client(token_resp, user_resp):
    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, *a, **k):
            if isinstance(token_resp, Exception):
                raise token_resp
            return token_resp

        async def get(self, url, **k):
            if "emails" in url:
                return FakeResponse(404, {})
            return user_resp

    return FakeClient


USER = {"id": 987654321, "name": "Alice Exampleton", "email": "alice.exampleton@example.org",
        "login": "alice_exampleton", "verified_email": True}
TOKEN_OK = {"access_token": SECRETS[0], "token_type": "bearer"}


@pytest.fixture
def run(monkeypatch):
    monkeypatch.setenv("FACEBOOK_APP_SECRET", "FB-APP-SECRET-SENTINEL")
    for p in auth_routes.OAUTH_PROVIDERS.values():
        monkeypatch.setenv(p["client_id_env"], "client-id")
        monkeypatch.setenv(p["client_secret_env"], "CLIENT-SECRET-SENTINEL")
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    app = FastAPI()
    app.include_router(auth_routes.router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: Session()
    client = TestClient(app)

    def _run(provider, token_resp, user_resp=None):
        db = Session()
        db.add(OAuthState(state_token="s", provider=provider, redirect_uri="/",
                          expires_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(minutes=5)))
        db.commit()
        monkeypatch.setattr(auth_routes.httpx, "AsyncClient", _fake_client(token_resp, user_resp))
        lines = []
        sink = logger.add(lambda m: lines.append(m), level="DEBUG", format="{level} {message}\n{exception}")
        try:
            client.get(f"/api/auth/callback/{provider}?code=c&state=s", follow_redirects=False)
        finally:
            logger.remove(sink)
        return "\n".join(str(x) for x in lines)

    return _run


def _assert_clean(log, provider):
    assert provider in log.lower()
    for s in SECRETS:
        assert s not in log, f"{s!r} leaked into OAuth logs"
    assert "first 20" not in log and "appsecret" not in log.lower()


@pytest.mark.parametrize("provider", ["google", "github", "facebook"])
def test_success_path_logs_no_sensitive_fields(run, provider):
    log = run(provider, FakeResponse(200, TOKEN_OK), FakeResponse(200, USER))
    _assert_clean(log, provider)


@pytest.mark.parametrize("provider", ["google", "facebook"])
def test_token_exchange_failure_does_not_log_response_body(run, provider):
    body = '{"error": "bad", "detail": "BODY-SENTINEL-do-not-log"}'
    log = run(provider, FakeResponse(400, {"error": "bad"}, text=body))
    _assert_clean(log, provider)
    assert "400" in log


def test_missing_access_token_does_not_log_payload(run):
    log = run("google", FakeResponse(200, {"id_token": "BODY-SENTINEL-do-not-log"}))
    _assert_clean(log, "google")


def test_facebook_userinfo_failure_does_not_log_body(run):
    log = run("facebook", FakeResponse(200, TOKEN_OK),
              FakeResponse(400, {}, text="BODY-SENTINEL-do-not-log Alice Exampleton"))
    _assert_clean(log, "facebook")
    assert "400" in log


def test_facebook_missing_id_does_not_log_payload(run):
    log = run("facebook", FakeResponse(200, TOKEN_OK),
              FakeResponse(200, {"name": "Alice Exampleton", "email": "alice.exampleton@example.org"}))
    _assert_clean(log, "facebook")


def test_unexpected_error_logs_type_not_message(run):
    log = run("google", RuntimeError("boom ACCESS-TOKEN-SENTINEL-0123456789abcdef"))
    _assert_clean(log, "google")
    assert "RuntimeError" in log
