"""#3243: the family obituary form's route (pending review, privacy check, rights 422, honeypot) and the admin queue."""

from __future__ import annotations

import asyncio
import uuid
from datetime import date

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.auth import require_admin
from api.database import get_db
from api.main import app
from api.models import Obituary, ObituaryPartner, ObituaryRemovalRequest, User


class TestClient:
    """Sync client over httpx.ASGITransport (starlette's TestClient breaks on httpx 0.28)."""

    __test__ = False

    def __init__(self, asgi_app):
        self._app = asgi_app

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        async def go() -> httpx.Response:
            transport = httpx.ASGITransport(app=self._app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://testserver"
            ) as c:
                return await c.request(method, url, **kwargs)

        return asyncio.run(go())

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    ObituaryPartner.__table__.create(engine)
    Obituary.__table__.create(engine)
    ObituaryRemovalRequest.__table__.create(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


ADMIN = User(user_id=7, email="admin@example.com", is_admin=True)


@pytest.fixture()
def client(db_session):
    def _db():
        yield db_session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[require_admin] = lambda: ADMIN
    yield TestClient(app)
    app.dependency_overrides.clear()


# Written for the test; not a real notice.
TEXT = (
    "Robert Test Example, 81, of Testville died on December 1, 2026. "
    "He is survived by his wife, Mary Sample, and his son, David Sample."
)


def _form(**kw) -> dict:
    base = {
        "full_name": "Robert Test Example",
        "birth_date": "1945-03-02",
        "death_date": "2026-12-01",
        "age": 81,
        "city": "Testville",
        "state_code": "al",
        "obituary_text": TEXT,
        "service_details": {
            "date": "2026-12-06",
            "time": "2 pm",
            "location_name": "Test Chapel",
        },
        "rights_confirmed": True,
        "submitter_email": "Family@Example.com",
    }
    base.update(kw)
    return base


def test_submit_saves_a_pending_notice_with_the_checked_text(
    client, db_session
) -> None:
    resp = client.post("/api/obituaries/submit", json=_form())
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == "pending_review" and set(body) == {"id", "status"}
    saved = db_session.query(Obituary).one()
    assert str(saved.id) == body["id"]
    assert saved.status == "pending_review" and saved.published_at is None
    assert saved.source_partner_id is None and saved.license_type == "CC-BY-4.0"
    assert saved.state_code == "AL" and saved.state == "Alabama"
    assert saved.slug.startswith("robert-test-example-2026-")
    # The privacy check wrote the served copy; the submitted text is kept privately.
    assert saved.submitted_text == TEXT
    assert "Robert Test Example" in saved.obituary_text
    assert "Mary S." in saved.obituary_text and "Mary Sample" not in saved.obituary_text
    assert saved.submitter_email == "family@example.com"
    assert saved.service_details == {
        "date": "2026-12-06",
        "time": "2 pm",
        "location_name": "Test Chapel",
    }
    assert isinstance(saved.privacy_flags, list)
    # The response never echoes private fields.
    assert "family@example.com" not in resp.text and "Mary Sample" not in resp.text


@pytest.mark.parametrize("rights", [False, None, "true", "yes", 1])
def test_submit_refuses_unless_rights_confirmed_is_true(
    client, db_session, rights
) -> None:
    form = _form(rights_confirmed=rights)
    resp = client.post("/api/obituaries/submit", json=form)
    assert resp.status_code == 422, resp.text
    assert db_session.query(Obituary).count() == 0


def test_submit_refuses_a_missing_rights_field(client, db_session) -> None:
    form = _form()
    del form["rights_confirmed"]
    assert client.post("/api/obituaries/submit", json=form).status_code == 422
    assert db_session.query(Obituary).count() == 0


@pytest.mark.parametrize(
    "bad",
    [
        {"full_name": "   "},
        {"obituary_text": "  "},
        {"submitter_email": "not-an-email"},
        {"state_code": "ZZ"},
        {"license_type": "all-rights-reserved"},
        {"death_date": "2999-01-01"},
        {"birth_date": "2027-01-01", "death_date": "2026-12-01"},
        {"service_details": {"livestream_url": "http://example.com/live"}},
    ],
)
def test_submit_rejects_bad_input(client, db_session, bad) -> None:
    assert client.post("/api/obituaries/submit", json=_form(**bad)).status_code == 422
    assert db_session.query(Obituary).count() == 0


def test_a_filled_honeypot_looks_accepted_but_saves_nothing(client, db_session) -> None:
    resp = client.post(
        "/api/obituaries/submit", json=_form(website="https://spam.example")
    )
    assert resp.status_code == 201 and resp.json()["status"] == "pending_review"
    assert db_session.query(Obituary).count() == 0


def test_cc0_is_kept(client, db_session) -> None:
    assert (
        client.post(
            "/api/obituaries/submit", json=_form(license_type="CC0")
        ).status_code
        == 201
    )
    assert db_session.query(Obituary).one().license_type == "CC0"


def _submit(client) -> str:
    return client.post("/api/obituaries/submit", json=_form()).json()["id"]


def test_queue_lists_pending_with_both_texts_and_no_email(client) -> None:
    oid = _submit(client)
    resp = client.get("/api/admin/obituaries")
    assert resp.status_code == 200, resp.text
    (item,) = resp.json()
    assert item["id"] == oid and item["status"] == "pending_review"
    assert item["submitted_text"] == TEXT and "Mary S." in item["obituary_text"]
    assert "submitter_email" not in item and "family@example.com" not in resp.text
    assert client.get("/api/admin/obituaries?status=published").json() == []
    assert client.get("/api/admin/obituaries?status=live").status_code == 422


def test_approve_publishes_with_the_moderators_text(client, db_session) -> None:
    oid = _submit(client)
    resp = client.post(
        f"/api/admin/obituaries/{oid}/approve",
        json={"obituary_text": "  Edited served text.  "},
    )
    assert resp.status_code == 200 and resp.json() == {"id": oid, "status": "published"}
    saved = db_session.get(Obituary, uuid.UUID(oid))
    assert saved.obituary_text == "Edited served text." and saved.submitted_text == TEXT
    assert saved.published_at is not None and saved.reviewed_by == "user:7"
    # Approving twice is a conflict, not a second publish.
    assert client.post(f"/api/admin/obituaries/{oid}/approve").status_code == 409


def test_a_moderators_edit_goes_through_the_privacy_check(client, db_session) -> None:
    oid = _submit(client)
    client.post(
        f"/api/admin/obituaries/{oid}/approve",
        json={
            "obituary_text": "Robert Test Example is survived by his sister, Jane Sample."
        },
    )
    saved = db_session.get(Obituary, uuid.UUID(oid))
    assert "Jane S." in saved.obituary_text and "Jane Sample" not in saved.obituary_text


def test_reject_archives_without_publishing(client, db_session) -> None:
    oid = _submit(client)
    assert (
        client.post(f"/api/admin/obituaries/{oid}/reject").json()["status"]
        == "archived"
    )
    saved = db_session.get(Obituary, uuid.UUID(oid))
    assert saved.published_at is None and saved.removed_at is None


def test_archive_takes_a_published_notice_down(client, db_session) -> None:
    oid = _submit(client)
    client.post(f"/api/admin/obituaries/{oid}/approve")
    assert (
        client.post(f"/api/admin/obituaries/{oid}/archive").json()["status"]
        == "archived"
    )
    assert db_session.get(Obituary, uuid.UUID(oid)).removed_at is not None
    assert client.post(f"/api/admin/obituaries/{oid}/archive").status_code == 409
    assert (
        client.post(f"/api/admin/obituaries/{uuid.uuid4()}/archive").status_code == 404
    )


def test_admin_routes_need_an_admin() -> None:
    app.dependency_overrides.clear()
    c = TestClient(app)
    assert c.get("/api/admin/obituaries").status_code in (401, 403)
    assert c.post(f"/api/admin/obituaries/{uuid.uuid4()}/approve").status_code in (
        401,
        403,
    )


def test_submit_has_a_rate_limit_rule() -> None:
    from api.main import rate_limit_config

    assert "/api/obituaries/submit" in rate_limit_config.rules


def test_slug_is_ascii_and_carries_the_death_year() -> None:
    from api.routes.obituaries import make_slug

    assert make_slug("José Ñúñez", date(2026, 1, 2)).startswith("jose-nunez-2026-")



# --- Removal requests (#3243) ---


def _submitted(client, db_session) -> uuid.UUID:
    res = client.post("/api/obituaries/submit", json=_form())
    assert res.status_code == 201
    return uuid.UUID(res.json()["id"])


def test_removal_request_is_saved_with_the_email_match(client, db_session) -> None:
    oid = _submitted(client, db_session)
    res = client.post(
        f"/api/obituaries/{oid}/removal-request",
        json={"email": " FAMILY@example.com ", "reason": "Please take it down."},
    )
    assert res.status_code == 202
    assert res.json() == {"status": "received"}
    req = db_session.query(ObituaryRemovalRequest).one()
    assert req.obituary_id == oid
    assert req.status == "open"
    assert req.email_matches_submitter is True
    assert req.requester_email == "family@example.com"


def test_removal_request_answer_does_not_reveal_a_mismatch(client, db_session) -> None:
    oid = _submitted(client, db_session)
    res = client.post(
        f"/api/obituaries/{oid}/removal-request",
        json={"email": "someone@example.com", "reason": "I am his niece."},
    )
    assert res.status_code == 202 and res.json() == {"status": "received"}
    assert db_session.query(ObituaryRemovalRequest).one().email_matches_submitter is False


def test_a_repeated_open_request_is_not_saved_twice(client, db_session) -> None:
    oid = _submitted(client, db_session)
    body = {"email": "family@example.com", "reason": "Remove"}
    assert client.post(f"/api/obituaries/{oid}/removal-request", json=body).status_code == 202
    assert client.post(f"/api/obituaries/{oid}/removal-request", json=body).status_code == 202
    assert db_session.query(ObituaryRemovalRequest).count() == 1


def test_removal_request_for_an_unknown_notice_is_404(client) -> None:
    res = client.post(
        f"/api/obituaries/{uuid.uuid4()}/removal-request",
        json={"email": "a@example.com", "reason": "x"},
    )
    assert res.status_code == 404


@pytest.mark.parametrize(
    "body", [{"email": "not-an-email", "reason": "x"}, {"email": "a@example.com", "reason": "   "}, {"email": "a@example.com"}]
)
def test_removal_request_rejects_bad_input(client, db_session, body) -> None:
    oid = _submitted(client, db_session)
    assert client.post(f"/api/obituaries/{oid}/removal-request", json=body).status_code == 422


def test_admin_archives_the_notice_from_the_request_in_one_click(client, db_session) -> None:
    oid = _submitted(client, db_session)
    client.post(f"/api/admin/obituaries/{oid}/approve")
    client.post(f"/api/obituaries/{oid}/removal-request", json={"email": "family@example.com", "reason": "Remove"})

    queue = client.get("/api/admin/obituaries/removal-requests").json()
    assert len(queue) == 1
    item = queue[0]
    assert item["notice_status"] == "published"
    assert item["email_matches_submitter"] is True

    res = client.post(f"/api/admin/obituaries/removal-requests/{item['request_id']}/archive")
    assert res.status_code == 200
    assert res.json()["status"] == "archived"
    db_session.expire_all()
    notice = db_session.get(Obituary, oid)
    assert notice.status == "archived" and notice.removed_at is not None
    req = db_session.query(ObituaryRemovalRequest).one()
    assert req.status == "archived" and req.resolved_by == "user:7"
    assert client.get("/api/admin/obituaries/removal-requests").json() == []
    # A closed request can't be acted on twice.
    assert client.post(f"/api/admin/obituaries/removal-requests/{item['request_id']}/archive").status_code == 409


def test_admin_can_dismiss_a_request_and_keep_the_notice(client, db_session) -> None:
    oid = _submitted(client, db_session)
    client.post(f"/api/admin/obituaries/{oid}/approve")
    client.post(f"/api/obituaries/{oid}/removal-request", json={"email": "x@example.com", "reason": "spam"})
    rid = client.get("/api/admin/obituaries/removal-requests").json()[0]["request_id"]
    res = client.post(f"/api/admin/obituaries/removal-requests/{rid}/dismiss")
    assert res.status_code == 200 and res.json()["status"] == "published"
    assert client.get("/api/admin/obituaries/removal-requests?status=dismissed").json()[0]["request_id"] == rid


def test_removal_admin_routes_need_an_admin() -> None:
    app.dependency_overrides.clear()
    c = TestClient(app)
    assert c.get("/api/admin/obituaries/removal-requests").status_code in (401, 403)
    assert c.post(f"/api/admin/obituaries/removal-requests/{uuid.uuid4()}/archive").status_code in (401, 403)


def test_removal_request_has_a_rate_limit_rule() -> None:
    from api.main import rate_limit_config

    path = f"/api/obituaries/{uuid.uuid4()}/removal-request"
    assert rate_limit_config.rule_for(path) is rate_limit_config.rules["/api/obituaries/"]
    assert rate_limit_config.rule_for("/api/obituaries/submit") is rate_limit_config.rules["/api/obituaries/submit"]
