"""#4086: the sign-in screens offer only the providers set up on the site they run on."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import auth

ALL = {
    "GOOGLE_CLIENT_ID": "g", "GOOGLE_CLIENT_SECRET": "gs",
    "FACEBOOK_APP_ID": "f", "FACEBOOK_APP_SECRET": "fs",
    "GITHUB_CLIENT_ID": "h", "GITHUB_CLIENT_SECRET": "hs",
    "HUGGINGFACE_CLIENT_ID": "u", "HUGGINGFACE_CLIENT_SECRET": "us",
}  # fmt: skip


def test_every_provider_with_both_settings_is_offered_in_order():
    assert auth.configured_providers(ALL) == ["google", "facebook", "github", "huggingface"]


def test_a_provider_missing_its_id_or_secret_is_left_out():
    env = {**ALL, "GITHUB_CLIENT_ID": "", "HUGGINGFACE_CLIENT_SECRET": "  "}
    del env["FACEBOOK_APP_SECRET"]
    assert auth.configured_providers(env) == ["google"]
    assert auth.configured_providers({}) == []


def test_the_route_names_providers_and_never_a_setting(monkeypatch):
    for k in ALL:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "id-value")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "secret-value")
    app = FastAPI()
    app.include_router(auth.router, prefix="/api")
    r = TestClient(app).get("/api/auth/providers")
    assert r.status_code == 200
    assert r.json() == {"providers": ["google"]}
    assert "value" not in r.text


def test_every_listed_provider_has_a_login_config():
    assert set(auth.PROVIDER_ORDER) == set(auth.OAUTH_PROVIDERS)
