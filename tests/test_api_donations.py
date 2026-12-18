"""Donations through Every.org, Zeffy and PayPal (#2348, #4234): config, webhooks, no donor data, GA report."""
from __future__ import annotations

import asyncio
import uuid
from decimal import Decimal
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import donations

PID = str(uuid.uuid4())


def _payload(**kw: Any) -> dict[str, Any]:
    body = {
        "chargeId": "ch_1",
        "partnerDonationId": PID,
        "partnerMetadata": {"action": "add_public_hearing", "topic": "data-centers", "state_code": "ga", "recipient": "communityone", "ga_client_id": "123.456"},
        "firstName": "Jane", "lastName": "Doe", "email": "jane@example.org",
        "address": {"streetAddress": "123 Main St", "city": "Savannah", "state": "Georgia", "postalCode": "31401", "country": "US"},
        "publicTestimony": "hello", "privateNote": "private",
        "toNonprofit": {"slug": "communityone", "ein": "12-3456789", "name": "CommunityOne"},
        "amount": "25.00", "netAmount": "24.10", "currency": "usd", "frequency": "Monthly",
        "donationDate": "2026-12-07T15:00:00.000Z",
    }
    body.update(kw)
    return body


def _zeffy_payload(**kw: Any) -> dict[str, Any]:
    body = {
        "id": "zf_1",
        "amount": "1.00",
        "currency": "USD",
        "ga_client_id": "123.456",
        "email": "donor@example.org",
        "firstName": "Pat",
        "lastName": "Lee",
    }
    body.update(kw)
    return body


def _paypal_payload(**kw: Any) -> dict[str, Any]:
    body = {
        "id": "WH-1",
        "event_type": "PAYMENT.CAPTURE.COMPLETED",
        "resource": {
            "id": "cap_1",
            "status": "COMPLETED",
            "amount": {"value": "1.00", "currency_code": "USD"},
            "custom_id": "123.456",
            "payer": {"email_address": "donor@example.org", "name": {"given_name": "Pat", "surname": "Lee"}},
        },
    }
    body.update(kw)
    return body


class _Conn:
    def __init__(self, status: str = "INSERT 0 1"):
        self.status = status
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def execute(self, sql: str, *params: Any) -> str:
        self.calls.append((sql, params))
        return self.status if sql is donations.INSERT_SQL else "CREATE TABLE"


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _call(monkeypatch, method: str, path: str, conn: _Conn | None = None, **kw) -> httpx.Response:
    async def pool():
        return _Pool(conn or _Conn())

    monkeypatch.setattr(donations, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(donations.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.request(method, path, **kw)

    return asyncio.run(go())


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    for k in (
        "EVERYORG_COMMUNITYONE_SLUG",
        "EVERYORG_WEBHOOK_TOKEN",
        "EVERYORG_WEBHOOK_SECRET",
        "ZEFFY_WEBHOOK_SECRET",
        "PAYPAL_WEBHOOK_SECRET",
        "PAYPAL_CLIENT_ID",
        "PAYPAL_CLIENT_SECRET",
        "PAYPAL_WEBHOOK_ID",
        "PAYPAL_API_BASE",
        "GA_MEASUREMENT_API_SECRET",
    ):
        monkeypatch.delenv(k, raising=False)


def test_config_is_off_until_the_slug_is_set(monkeypatch) -> None:
    assert _call(monkeypatch, "GET", "/api/donations/config").json() == {"enabled": False, "communityone_slug": None, "webhook_token": None}
    monkeypatch.setenv("EVERYORG_COMMUNITYONE_SLUG", "communityone")
    monkeypatch.setenv("EVERYORG_WEBHOOK_TOKEN", "tok")
    assert _call(monkeypatch, "GET", "/api/donations/config").json() == {"enabled": True, "communityone_slug": "communityone", "webhook_token": "tok"}


def test_webhook_refuses_without_the_secret(monkeypatch) -> None:
    assert _call(monkeypatch, "POST", "/api/donations/everyorg-webhook", json=_payload()).status_code == 503
    monkeypatch.setenv("EVERYORG_WEBHOOK_SECRET", "s3cret")
    assert _call(monkeypatch, "POST", "/api/donations/everyorg-webhook", json=_payload()).status_code == 401
    assert _call(monkeypatch, "POST", "/api/donations/everyorg-webhook?secret=wrong", json=_payload()).status_code == 401


def test_webhook_stores_one_row_with_no_donor_fields(monkeypatch) -> None:
    monkeypatch.setenv("EVERYORG_WEBHOOK_SECRET", "s3cret")
    monkeypatch.setenv("EVERYORG_COMMUNITYONE_SLUG", "communityone")
    conn = _Conn()
    r = _call(monkeypatch, "POST", "/api/donations/everyorg-webhook?secret=s3cret", conn=conn, json=_payload())
    assert r.status_code == 200
    assert r.json() == {"stored": True, "reported": False}
    sql, params = conn.calls[-1]
    assert sql is donations.INSERT_SQL
    assert params[0] == "ch_1"
    assert str(params[1]) == PID
    assert params[2:7] == ("add_public_hearing", "data-centers", "GA", "communityone", "123456789")
    assert params[7] == Decimal("25.00") and params[8] == "USD" and params[9] == "monthly"
    stored = " ".join(str(p) for p in params)
    for donor in ("Jane", "Doe", "jane@example.org", "Main St", "31401", "hello", "private", "123.456"):
        assert donor not in stored
    assert not any(c in donations.CREATE_SQL for c in ("email", "first_name", "last_name", "address"))


def test_unknown_metadata_is_dropped_and_recipient_follows_everyorg(monkeypatch) -> None:
    row = donations.donation_row(
        _payload(partnerMetadata={"action": "drop table", "topic": "Hi there", "state_code": "Georgia", "ga_client_id": "x"},
                 toNonprofit={"slug": "givedirectly", "ein": None, "name": "GiveDirectly"}),
        "communityone",
    )
    assert (row.action, row.topic, row.state_code, row.ga_client_id) == (None, None, None, None)
    assert row.recipient_kind == "nonprofit" and row.recipient_ein is None


def test_bad_bodies_are_rejected(monkeypatch) -> None:
    monkeypatch.setenv("EVERYORG_WEBHOOK_SECRET", "s3cret")
    url = "/api/donations/everyorg-webhook?secret=s3cret"
    assert _call(monkeypatch, "POST", url, json=_payload(chargeId="")).status_code == 422
    assert _call(monkeypatch, "POST", url, json=_payload(amount="lots")).status_code == 422
    assert _call(monkeypatch, "POST", url, json=[1, 2]).status_code == 400


def test_a_repeat_is_stored_once_and_not_reported_again(monkeypatch) -> None:
    monkeypatch.setenv("EVERYORG_WEBHOOK_SECRET", "s3cret")
    monkeypatch.setenv("GA_MEASUREMENT_API_SECRET", "ga")
    sent: list[Any] = []

    async def fake(row, method=None):
        sent.append((row, method))
        return True

    monkeypatch.setattr(donations, "report_to_ga", fake)
    r = _call(monkeypatch, "POST", "/api/donations/everyorg-webhook?secret=s3cret", conn=_Conn("INSERT 0 0"), json=_payload())
    assert r.json() == {"stored": False, "reported": False}
    assert sent == []


def test_ga_event_ties_the_donation_to_the_action() -> None:
    row = donations.donation_row(_payload(), "communityone")
    assert donations.ga_event(row) == {
        "client_id": "123.456",
        "events": [{"name": "donation_completed", "params": {
            "value": 25.0, "currency": "USD", "method": "communityone",
            "content_type": "add_public_hearing", "topic": "data-centers", "state_code": "GA",
        }}, {"name": "donation_to_communityone", "params": {
            "method": "communityone", "content_type": "add_public_hearing", "topic": "data-centers", "state_code": "GA",
        }}],
    }
    to_other = donations.ga_event(row.model_copy(update={"recipient_kind": "nonprofit"}))
    assert [e["name"] for e in to_other["events"]] == ["donation_completed", "donation_to_nonprofit"]
    assert "value" not in to_other["events"][1]["params"]
    no_client = donations.donation_row(_payload(partnerMetadata={}), None)
    assert donations.ga_event(no_client) is None
    zeffy = donations.ga_event(row, method="zeffy")
    assert zeffy["events"][0]["params"]["method"] == "zeffy"
    assert zeffy["events"][1]["name"] == "donation_to_communityone"


def test_zeffy_and_paypal_refuse_bad_secrets(monkeypatch) -> None:
    assert _call(monkeypatch, "POST", "/api/donations/zeffy-webhook", json=_zeffy_payload()).status_code == 503
    assert _call(monkeypatch, "POST", "/api/donations/paypal-webhook", json=_paypal_payload()).status_code == 503
    monkeypatch.setenv("ZEFFY_WEBHOOK_SECRET", "zf")
    monkeypatch.setenv("PAYPAL_WEBHOOK_SECRET", "pp")
    assert _call(monkeypatch, "POST", "/api/donations/zeffy-webhook?secret=wrong", json=_zeffy_payload()).status_code == 401
    assert _call(monkeypatch, "POST", "/api/donations/paypal-webhook?secret=wrong", json=_paypal_payload()).status_code == 401


def test_zeffy_stores_once_with_method_and_no_donor_fields(monkeypatch) -> None:
    monkeypatch.setenv("ZEFFY_WEBHOOK_SECRET", "zf")
    conn = _Conn()
    r = _call(monkeypatch, "POST", "/api/donations/zeffy-webhook?secret=zf", conn=conn, json=_zeffy_payload())
    assert r.status_code == 200
    assert r.json() == {"stored": True, "reported": False}
    sql, params = conn.calls[-1]
    assert sql is donations.INSERT_SQL
    assert params[0] == "zeffy:zf_1"
    assert params[5] == "communityone"
    assert params[7] == Decimal("1.00") and params[8] == "USD"
    stored = " ".join(str(p) for p in params)
    for donor in ("Pat", "Lee", "donor@example.org"):
        assert donor not in stored
    event = donations.ga_event(
        donations._communityone_gift_row("zeffy:zf_1", Decimal("1.00"), "USD", "123.456"),
        method="zeffy",
    )
    assert event["events"][0]["params"]["method"] == "zeffy"


def test_zeffy_repeat_is_not_reported_again(monkeypatch) -> None:
    monkeypatch.setenv("ZEFFY_WEBHOOK_SECRET", "zf")
    monkeypatch.setenv("GA_MEASUREMENT_API_SECRET", "ga")
    sent: list[Any] = []

    async def fake(row, method=None):
        sent.append((row, method))
        return True

    monkeypatch.setattr(donations, "report_to_ga", fake)
    r = _call(
        monkeypatch,
        "POST",
        "/api/donations/zeffy-webhook?secret=zf",
        conn=_Conn("INSERT 0 0"),
        json=_zeffy_payload(),
    )
    assert r.json() == {"stored": False, "reported": False}
    assert sent == []


def test_paypal_stores_once_with_method_and_no_donor_fields(monkeypatch) -> None:
    monkeypatch.setenv("PAYPAL_WEBHOOK_SECRET", "pp")
    _paypal_signed(monkeypatch)
    conn = _Conn()
    r = _call(monkeypatch, "POST", "/api/donations/paypal-webhook?secret=pp", conn=conn, json=_paypal_payload())
    assert r.status_code == 200
    assert r.json() == {"stored": True, "reported": False}
    _, params = conn.calls[-1]
    assert params[0] == "paypal:cap_1"
    assert params[5] == "communityone"
    assert params[7] == Decimal("1.00") and params[8] == "USD"
    stored = " ".join(str(p) for p in params)
    for donor in ("Pat", "Lee", "donor@example.org"):
        assert donor not in stored


def test_paypal_repeat_is_not_reported_again(monkeypatch) -> None:
    monkeypatch.setenv("PAYPAL_WEBHOOK_SECRET", "pp")
    _paypal_signed(monkeypatch)
    monkeypatch.setenv("GA_MEASUREMENT_API_SECRET", "ga")
    sent: list[Any] = []

    async def fake(row, method=None):
        sent.append((row, method))
        return True

    monkeypatch.setattr(donations, "report_to_ga", fake)
    r = _call(
        monkeypatch,
        "POST",
        "/api/donations/paypal-webhook?secret=pp",
        conn=_Conn("INSERT 0 0"),
        json=_paypal_payload(),
    )
    assert r.json() == {"stored": False, "reported": False}
    assert sent == []


# --- #4484: PayPal signature, completed events only, and amount checks -----------------------------------------------

def _paypal_signed(monkeypatch, ok: bool = True) -> list[Any]:
    """PayPal's signature check, answered without the network. Returns the events it was asked about."""
    asked: list[Any] = []

    async def fake(headers, event):
        asked.append(event)
        return ok

    monkeypatch.setattr(donations, "paypal_signature_ok", fake)
    return asked


def test_paypal_is_refused_until_its_signature_check_is_configured(monkeypatch) -> None:
    monkeypatch.setenv("PAYPAL_WEBHOOK_SECRET", "pp")
    conn = _Conn()
    r = _call(monkeypatch, "POST", "/api/donations/paypal-webhook?secret=pp", conn=conn, json=_paypal_payload())
    assert r.status_code == 503
    assert not any(sql is donations.INSERT_SQL for sql, _ in conn.calls)


def test_a_forged_paypal_event_is_refused_and_not_stored(monkeypatch) -> None:
    monkeypatch.setenv("PAYPAL_WEBHOOK_SECRET", "pp")
    _paypal_signed(monkeypatch, ok=False)
    conn = _Conn()
    r = _call(monkeypatch, "POST", "/api/donations/paypal-webhook?secret=pp", conn=conn, json=_paypal_payload())
    assert r.status_code == 401
    assert conn.calls == []


def test_paypal_signature_check_refuses_an_event_without_paypal_headers(monkeypatch) -> None:
    for k, v in (("PAYPAL_CLIENT_ID", "id"), ("PAYPAL_CLIENT_SECRET", "sec"), ("PAYPAL_WEBHOOK_ID", "wh")):
        monkeypatch.setenv(k, v)

    def no_network(*a, **kw):
        raise AssertionError("no call to PayPal without its headers")

    monkeypatch.setattr(donations.httpx, "AsyncClient", no_network)
    assert asyncio.run(donations.paypal_signature_ok({}, _paypal_payload())) is False


def test_paypal_signature_check_asks_paypal_with_the_signed_headers(monkeypatch) -> None:
    for k, v in (("PAYPAL_CLIENT_ID", "id"), ("PAYPAL_CLIENT_SECRET", "sec"), ("PAYPAL_WEBHOOK_ID", "wh")):
        monkeypatch.setenv(k, v)
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if req.url.path == "/v1/oauth2/token":
            return httpx.Response(200, json={"access_token": "tok"})
        body = __import__("json").loads(req.content)
        good = body["transmission_sig"] == "sig" and body["webhook_id"] == "wh"
        return httpx.Response(200, json={"verification_status": "SUCCESS" if good else "FAILURE"})

    real = httpx.AsyncClient
    monkeypatch.setattr(donations.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    headers = {h: "x" for h in donations.PAYPAL_SIGNATURE_HEADERS.values()}
    headers["paypal-transmission-sig"] = "sig"
    assert asyncio.run(donations.paypal_signature_ok(headers, _paypal_payload())) is True
    assert seen[-1].url.path == "/v1/notifications/verify-webhook-signature"
    assert seen[-1].headers["authorization"] == "Bearer tok"
    headers["paypal-transmission-sig"] = "forged"
    assert asyncio.run(donations.paypal_signature_ok(headers, _paypal_payload())) is False


@pytest.mark.parametrize(
    "event",
    [
        _paypal_payload(event_type="PAYMENT.CAPTURE.REFUNDED"),
        _paypal_payload(event_type="PAYMENT.CAPTURE.DENIED"),
        _paypal_payload(event_type="PAYMENT.CAPTURE.PENDING"),
        _paypal_payload(resource={"id": "cap_1", "status": "PENDING", "amount": {"value": "1.00", "currency_code": "USD"}}),
        _paypal_payload(event_type=None),
    ],
)
def test_a_paypal_event_that_is_not_a_completed_payment_is_ignored(monkeypatch, event) -> None:
    monkeypatch.setenv("PAYPAL_WEBHOOK_SECRET", "pp")
    monkeypatch.setenv("GA_MEASUREMENT_API_SECRET", "ga")
    _paypal_signed(monkeypatch)
    sent: list[Any] = []

    async def fake(row, method=None):
        sent.append(row)
        return True

    monkeypatch.setattr(donations, "report_to_ga", fake)
    conn = _Conn()
    r = _call(monkeypatch, "POST", "/api/donations/paypal-webhook?secret=pp", conn=conn, json=event)
    assert r.status_code == 200
    assert r.json()["stored"] is False and r.json()["ignored"]
    assert conn.calls == [] and sent == []


def test_a_completed_v1_paypal_sale_is_stored(monkeypatch) -> None:
    monkeypatch.setenv("PAYPAL_WEBHOOK_SECRET", "pp")
    _paypal_signed(monkeypatch)
    conn = _Conn()
    sale = _paypal_payload(
        event_type="PAYMENT.SALE.COMPLETED",
        resource={"id": "sale_1", "state": "completed", "amount": {"total": "1.00", "currency": "USD"}},
    )
    r = _call(monkeypatch, "POST", "/api/donations/paypal-webhook?secret=pp", conn=conn, json=sale)
    assert r.json() == {"stored": True, "reported": False}
    _, params = conn.calls[-1]
    assert params[0] == "paypal:sale_1" and params[7] == Decimal("1.00")


@pytest.mark.parametrize("status", ["refunded", "pending", "failed"])
def test_a_zeffy_payment_that_is_not_completed_is_ignored(monkeypatch, status) -> None:
    monkeypatch.setenv("ZEFFY_WEBHOOK_SECRET", "zf")
    conn = _Conn()
    r = _call(monkeypatch, "POST", "/api/donations/zeffy-webhook?secret=zf", conn=conn, json=_zeffy_payload(status=status))
    assert r.status_code == 200 and r.json()["stored"] is False
    assert conn.calls == []


def test_a_zeffy_refund_notification_is_ignored(monkeypatch) -> None:
    monkeypatch.setenv("ZEFFY_WEBHOOK_SECRET", "zf")
    conn = _Conn()
    r = _call(monkeypatch, "POST", "/api/donations/zeffy-webhook?secret=zf", conn=conn, json=_zeffy_payload(type="refund.created"))
    assert r.json()["stored"] is False and conn.calls == []


def test_a_completed_zeffy_status_is_stored(monkeypatch) -> None:
    monkeypatch.setenv("ZEFFY_WEBHOOK_SECRET", "zf")
    conn = _Conn()
    r = _call(monkeypatch, "POST", "/api/donations/zeffy-webhook?secret=zf", conn=conn, json=_zeffy_payload(status="Succeeded"))
    assert r.json()["stored"] is True


@pytest.mark.parametrize(
    ("amount", "currency"),
    [("NaN", "USD"), ("Infinity", "USD"), ("-1", "USD"), ("0", "USD"), ("abc", "USD"), ("1.00", "EUR"), ("10000.01", "USD")],
)
def test_implausible_gift_amounts_are_refused(monkeypatch, amount, currency) -> None:
    monkeypatch.setenv("ZEFFY_WEBHOOK_SECRET", "zf")
    monkeypatch.setenv("PAYPAL_WEBHOOK_SECRET", "pp")
    _paypal_signed(monkeypatch)
    z = _call(monkeypatch, "POST", "/api/donations/zeffy-webhook?secret=zf", json=_zeffy_payload(amount=amount, currency=currency))
    assert z.status_code == 422
    p = _call(
        monkeypatch,
        "POST",
        "/api/donations/paypal-webhook?secret=pp",
        json=_paypal_payload(resource={"id": "cap_1", "status": "COMPLETED", "amount": {"value": amount, "currency_code": currency}}),
    )
    assert p.status_code == 422


@pytest.mark.parametrize("amount", ["NaN", "-5", "0"])
def test_everyorg_refuses_an_amount_that_is_not_a_positive_number(monkeypatch, amount) -> None:
    monkeypatch.setenv("EVERYORG_WEBHOOK_SECRET", "s3cret")
    r = _call(monkeypatch, "POST", "/api/donations/everyorg-webhook?secret=s3cret", json=_payload(amount=amount))
    assert r.status_code == 422
