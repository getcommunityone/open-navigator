"""
Donations through Every.org, Zeffy and PayPal (#2348, #4234).

``GET /api/donations/config``
    ``{enabled, communityone_slug, webhook_token}``: what the page needs to build an Every.org donate link. Both values are
    public (they appear in every link). ``enabled`` is false until the owner sets ``EVERYORG_COMMUNITYONE_SLUG``.

``POST /api/donations/everyorg-webhook?secret=``
    Every.org's partner webhook, one call per completed donation. The request carries no token of its own, so the URL
    registered in Every.org's dashboard holds ``EVERYORG_WEBHOOK_SECRET``; any other request is refused (401), and every
    request is refused while the secret is unset (503). One row per donation is stored in ``public.donation_action``.
    **No donor field is read or stored**: name, email, address, testimony and note are dropped. The row keeps only the
    action, topic, state, recipient, amount, currency, frequency and date. When ``GA_MEASUREMENT_API_SECRET`` is set, the
    donation is reported to GA4 as the key event ``donation_completed`` on the session whose action prompted it.

``POST /api/donations/zeffy-webhook?secret=`` / ``POST /api/donations/paypal-webhook?secret=``
    Completed $1-a-year gifts to CommunityOne (#4234). Same secret check and ``ON CONFLICT`` dedupe as Every.org.
    ``donation_completed.method`` is ``zeffy`` or ``paypal``. No donor name, email or address is read or stored.

We never touch card data or hold funds: Every.org, Zeffy or PayPal processes the donation.
"""

from __future__ import annotations

import hmac
import os
import re
import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/api/donations", tags=["donations"])
tracer = trace.get_tracer(__name__)

TABLE = "public.donation_action"
CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    donation_action_id   text PRIMARY KEY,
    partner_donation_id  uuid,
    action               text,
    topic                text,
    state_code           char(2),
    recipient_kind       text NOT NULL CHECK (recipient_kind IN ('nonprofit', 'communityone')),
    recipient_ein        text,
    amount               numeric(12, 2) NOT NULL,
    currency             text NOT NULL,
    frequency            text,
    donated_at           timestamptz,
    received_at          timestamptz NOT NULL DEFAULT now()
)
"""
INSERT_SQL = f"""
INSERT INTO {TABLE} (donation_action_id, partner_donation_id, action, topic, state_code, recipient_kind, recipient_ein,
                     amount, currency, frequency, donated_at)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
ON CONFLICT (donation_action_id) DO NOTHING
"""

#: The conversion events a donation can follow (analytics.ts), plus none.
ACTIONS = frozenset(
    {
        *(f"{v}_{k}" for v in ("add", "share") for k in (
            "local_gov_meeting", "local_shelter_meeting", "public_hearing", "comment_deadline", "state_bill_action",
            "nonprofit_event", "conference",
        )),
        "call_representative", "email_representative", "share_representative",
        "contact_shelter", "share_shelter", "call_health_center", "share_health_center",
    }
)
_CODE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_STATE = re.compile(r"^[A-Z]{2}$")
_EIN = re.compile(r"^\d{9}$")
# A GA client id as the _ga cookie carries it, after the "GA1.1." prefix: two runs of digits.
_GA_CLIENT = re.compile(r"^\d{1,20}\.\d{1,20}$")
_FREQUENCY = {"one-time": "once", "monthly": "monthly", "yearly": "yearly"}

GA_ENDPOINT = "https://www.google-analytics.com/mp/collect"


class DonationConfig(BaseModel):
    enabled: bool
    communityone_slug: str | None = None
    webhook_token: str | None = None


def _env(name: str) -> str | None:
    v = (os.environ.get(name) or "").strip()
    return v or None


@router.get("/config", response_model=DonationConfig)
async def donation_config() -> DonationConfig:
    slug = _env("EVERYORG_COMMUNITYONE_SLUG")
    return DonationConfig(enabled=bool(slug), communityone_slug=slug, webhook_token=_env("EVERYORG_WEBHOOK_TOKEN"))


class DonationRow(BaseModel):
    donation_action_id: str
    partner_donation_id: uuid.UUID | None
    action: str | None
    topic: str | None
    state_code: str | None
    recipient_kind: str
    recipient_ein: str | None
    amount: Decimal
    currency: str
    frequency: str | None
    donated_at: datetime | None
    #: Kept only to report the donation to GA; never stored.
    ga_client_id: str | None = None


def _str(v: Any) -> str | None:
    return v.strip() if isinstance(v, str) and v.strip() else None


def donation_row(payload: dict[str, Any], communityone_slug: str | None) -> DonationRow:
    """The stored row from an Every.org webhook body. Only allow-listed, coded fields survive; donor fields are never read."""
    charge = _str(payload.get("chargeId"))
    if not charge:
        raise ValueError("chargeId is missing")
    try:
        amount = Decimal(str(payload.get("amount")))
    except (InvalidOperation, ValueError) as e:
        raise ValueError("amount is not a number") from e
    currency = (_str(payload.get("currency")) or "").upper()
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("currency is not an ISO code")

    meta = payload.get("partnerMetadata")
    meta = meta if isinstance(meta, dict) else {}
    action = _str(meta.get("action"))
    topic = _str(meta.get("topic"))
    state = (_str(meta.get("state_code")) or "").upper()
    client = _str(meta.get("ga_client_id"))

    to = payload.get("toNonprofit") if isinstance(payload.get("toNonprofit"), dict) else {}
    ein = re.sub(r"\D", "", str(to.get("ein") or ""))
    slug = _str(to.get("slug"))
    # The recipient is CommunityOne only when Every.org says the money went to CommunityOne's page, whatever the link said.
    kind = "communityone" if communityone_slug and slug and slug.lower() == communityone_slug.lower() else "nonprofit"

    pid: uuid.UUID | None = None
    try:
        pid = uuid.UUID(str(payload.get("partnerDonationId"))) if payload.get("partnerDonationId") else None
    except ValueError:
        pid = None
    when: datetime | None = None
    raw_when = _str(payload.get("donationDate"))
    if raw_when:
        try:
            when = datetime.fromisoformat(raw_when.replace("Z", "+00:00"))
        except ValueError:
            when = None

    return DonationRow(
        donation_action_id=charge[:128],
        partner_donation_id=pid,
        action=action if action in ACTIONS else None,
        topic=topic if topic and _CODE.match(topic) else None,
        state_code=state if _STATE.match(state) else None,
        recipient_kind=kind,
        recipient_ein=ein if _EIN.match(ein) else None,
        amount=amount,
        currency=currency,
        frequency=_FREQUENCY.get((_str(payload.get("frequency")) or "").lower()),
        donated_at=when,
        ga_client_id=client if client and _GA_CLIENT.match(client) else None,
    )


def ga_event(row: DonationRow, method: str | None = None) -> dict[str, Any] | None:
    """The Measurement Protocol body for `donation_completed`, or None without a client id to tie it to."""
    if not row.ga_client_id:
        return None
    params: dict[str, Any] = {
        "value": float(row.amount),
        "currency": row.currency,
        "method": method or row.recipient_kind,
    }
    if row.action:
        params["content_type"] = row.action
    if row.topic:
        params["topic"] = row.topic
    if row.state_code:
        params["state_code"] = row.state_code
    # #4253: who received it, under its own name. Not a key event: donation_completed is the one conversion, and only it
    # carries the amount, so a report that sums `value` never counts a gift twice.
    to_us = row.recipient_kind == "communityone"
    detail = {k: v for k, v in params.items() if k not in ("value", "currency")}
    return {
        "client_id": row.ga_client_id,
        "events": [
            {"name": "donation_completed", "params": params},
            {"name": "donation_to_communityone" if to_us else "donation_to_nonprofit", "params": detail},
        ],
    }


async def report_to_ga(row: DonationRow, method: str | None = None) -> bool:
    secret = _env("GA_MEASUREMENT_API_SECRET")
    body = ga_event(row, method=method)
    if not secret or not body:
        return False
    measurement_id = _env("GA_MEASUREMENT_ID") or "G-5EQV815915"
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            r = await client.post(GA_ENDPOINT, params={"measurement_id": measurement_id, "api_secret": secret}, json=body)
        return r.status_code < 300
    except httpx.HTTPError as e:
        logger.warning("GA donation report failed: {}", type(e).__name__)
        return False


async def _persist_and_report(row: DonationRow, method: str | None = None) -> dict[str, Any]:
    with tracer.start_as_current_span("donations.webhook") as span:
        span.set_attribute("donations.recipient_kind", row.recipient_kind)
        span.set_attribute("donations.action", row.action or "")
        if method:
            span.set_attribute("donations.method", method)
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            await conn.execute(CREATE_SQL)
            status = await conn.execute(
                INSERT_SQL, row.donation_action_id, row.partner_donation_id, row.action, row.topic, row.state_code,
                row.recipient_kind, row.recipient_ein, row.amount, row.currency, row.frequency, row.donated_at,
            )
        stored = status.endswith(" 1")
        reported = await report_to_ga(row, method=method) if stored else False
        logger.info(
            "Donation stored={} reported={} action={} recipient={} method={}",
            stored, reported, row.action, row.recipient_kind, method or row.recipient_kind,
        )
        return {"stored": stored, "reported": reported}


def _verify_webhook_secret(secret: str | None, env_var: str) -> None:
    expected = _env(env_var)
    if not expected:
        raise HTTPException(status_code=503, detail="Donations webhook is not configured")
    if not secret or not hmac.compare_digest(secret, expected):
        raise HTTPException(status_code=401, detail="Bad webhook secret")


async def _parse_json_object(request: Request) -> dict[str, Any]:
    try:
        payload = await request.json()
    except ValueError as e:
        raise HTTPException(status_code=400, detail="Body is not JSON") from e
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Body is not an object")
    return payload


def _communityone_gift_row(donation_action_id: str, amount: Decimal, currency: str, ga_client: str | None) -> DonationRow:
    """A CommunityOne gift from Zeffy or PayPal: coded id and amount only; no donor fields."""
    return DonationRow(
        donation_action_id=donation_action_id[:128],
        partner_donation_id=None,
        action=None,
        topic=None,
        state_code=None,
        recipient_kind="communityone",
        recipient_ein=None,
        amount=amount,
        currency=currency,
        frequency=None,
        donated_at=None,
        ga_client_id=ga_client if ga_client and _GA_CLIENT.match(ga_client) else None,
    )


@router.post("/everyorg-webhook")
async def everyorg_webhook(request: Request, secret: str | None = Query(None)) -> dict[str, Any]:
    _verify_webhook_secret(secret, "EVERYORG_WEBHOOK_SECRET")
    payload = await _parse_json_object(request)
    try:
        row = donation_row(payload, _env("EVERYORG_COMMUNITYONE_SLUG"))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return await _persist_and_report(row)


@router.post("/zeffy-webhook")
async def zeffy_webhook(request: Request, secret: str | None = Query(None)) -> dict[str, Any]:
    _verify_webhook_secret(secret, "ZEFFY_WEBHOOK_SECRET")
    payload = await _parse_json_object(request)
    tx_id = str(payload.get("id") or payload.get("paymentId") or "").strip()
    if not tx_id:
        raise HTTPException(status_code=422, detail="Missing Zeffy payment id")
    try:
        amount = Decimal(str(payload.get("amount") or "0"))
    except InvalidOperation as e:
        raise HTTPException(status_code=422, detail="Invalid amount") from e
    if amount <= 0:
        raise HTTPException(status_code=422, detail="Amount must be positive")
    currency = str(payload.get("currency") or "USD").upper()[:8]
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise HTTPException(status_code=422, detail="currency is not an ISO code")
    ga_client = str(payload.get("ga_client_id") or "").strip() or None
    row = _communityone_gift_row(f"zeffy:{tx_id}", amount, currency, ga_client)
    return await _persist_and_report(row, method="zeffy")


@router.post("/paypal-webhook")
async def paypal_webhook(request: Request, secret: str | None = Query(None)) -> dict[str, Any]:
    _verify_webhook_secret(secret, "PAYPAL_WEBHOOK_SECRET")
    payload = await _parse_json_object(request)
    resource = payload.get("resource") if isinstance(payload.get("resource"), dict) else payload
    tx_id = str(resource.get("id") or payload.get("id") or "").strip()
    if not tx_id:
        raise HTTPException(status_code=422, detail="Missing PayPal capture id")
    amt_obj = resource.get("amount") if isinstance(resource.get("amount"), dict) else {}
    raw_amt = amt_obj.get("value") if amt_obj else resource.get("amount")
    try:
        amount = Decimal(str(raw_amt or "0"))
    except InvalidOperation as e:
        raise HTTPException(status_code=422, detail="Invalid amount") from e
    if amount <= 0:
        raise HTTPException(status_code=422, detail="Amount must be positive")
    currency = str(
        (amt_obj.get("currency_code") if amt_obj else None) or resource.get("currency") or "USD"
    ).upper()[:8]
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise HTTPException(status_code=422, detail="currency is not an ISO code")
    ga_client = str(resource.get("custom_id") or payload.get("ga_client_id") or "").strip() or None
    row = _communityone_gift_row(f"paypal:{tx_id}", amount, currency, ga_client)
    return await _persist_and_report(row, method="paypal")
