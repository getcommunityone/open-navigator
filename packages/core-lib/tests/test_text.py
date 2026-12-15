"""#3783: the text-message module. Fake, console and a mocked Twilio only: no test sends a real text.

Numbers are in the 555-01xx range reserved for fiction.
"""

from __future__ import annotations

import httpx
import pytest
from loguru import logger

from core_lib.text import (
    ConsoleTransport,
    FakeTransport,
    OutgoingText,
    TextConfigError,
    TextRefused,
    TextSettings,
    TwilioTransport,
    compute_signature,
    get_transport,
    is_e164,
    is_valid_signature,
    segment_count,
    send,
)

PHONE = "+12055550123"
BODY = "Tuscaloosa City Council meets Tue 6pm: rezoning on the agenda. https://site.example.test/m/1 Reply STOP to stop."


def test_defaults_to_console_and_sends_nothing() -> None:
    s = TextSettings.from_env({})
    assert s.transport == "console"
    assert s.monthly_limit is None
    assert isinstance(get_transport(s), ConsoleTransport)


def test_settings_reject_unknown_transport_and_bad_limit() -> None:
    with pytest.raises(TextConfigError, match="TEXT_TRANSPORT"):
        TextSettings.from_env({"TEXT_TRANSPORT": "carrier-pigeon"})
    with pytest.raises(TextConfigError, match="TEXT_MONTHLY_LIMIT"):
        TextSettings.from_env({"TEXT_MONTHLY_LIMIT": "lots"})
    with pytest.raises(TextConfigError, match="TEXT_MONTHLY_LIMIT"):
        TextSettings.from_env({"TEXT_MONTHLY_LIMIT": "-1"})
    assert TextSettings.from_env({"TEXT_MONTHLY_LIMIT": "500"}).monthly_limit == 500


def test_twilio_transport_names_missing_settings_not_values() -> None:
    s = TextSettings(
        transport="twilio", account_sid="ACtest", api_key_secret="hunter2-secret"
    )
    with pytest.raises(TextConfigError) as exc:
        get_transport(s)
    msg = str(exc.value)
    assert "TWILIO_API_KEY_SID" in msg and "TWILIO_MESSAGING_SERVICE_SID" in msg
    assert "hunter2-secret" not in msg


@pytest.mark.parametrize("phone", ["+12055550123", "+447700900123"])
def test_e164_accepts(phone: str) -> None:
    assert is_e164(phone)


@pytest.mark.parametrize(
    "phone", ["2055550123", "+0205555", "+1 205 555 0123", "", "+1205555012345678"]
)
def test_e164_refuses(phone: str) -> None:
    assert not is_e164(phone)
    with pytest.raises(TextRefused) as exc:
        OutgoingText(to=phone, body=BODY)
    assert phone not in str(exc.value) or phone == ""


def test_body_must_say_how_to_stop() -> None:
    with pytest.raises(TextRefused, match="STOP"):
        OutgoingText(to=PHONE, body="Council meets Tuesday.")
    with pytest.raises(TextRefused, match="empty"):
        OutgoingText(to=PHONE, body="   ")


def test_segment_counts() -> None:
    assert segment_count("a" * 160) == 1
    assert segment_count("a" * 161) == 2
    assert segment_count("a" * 306) == 2
    assert segment_count("a" * 307) == 3
    assert segment_count("[" * 80) == 1  # extension characters take two septets
    assert segment_count("[" * 81) == 2
    assert segment_count("é" * 160) == 1  # é is in the GSM basic set
    assert segment_count("—" * 70) == 1  # an em dash forces UCS-2
    assert segment_count("—" * 71) == 2
    with pytest.raises(TextRefused, match="segments"):
        OutgoingText(to=PHONE, body="—" * 300 + " STOP")


def test_fake_transport_records_and_result_carries_segments() -> None:
    fake = FakeTransport()
    result = send(OutgoingText(to=PHONE, body=BODY), transport=fake)
    assert result.ok and result.transport == "fake" and result.segments == 1
    assert result.provider_message_id == "SMfake000001"
    assert fake.sent[0].to == PHONE


def test_failed_delivery_is_a_result_with_class_name_only() -> None:
    fake = FakeTransport()
    fake.fail_with = httpx.ConnectError(f"cannot reach {PHONE}")
    result = send(OutgoingText(to=PHONE, body=BODY), transport=fake)
    assert not result.ok
    assert result.error == "ConnectError"


def _capture_logs() -> tuple[list[str], int]:
    lines: list[str] = []
    return lines, logger.add(lambda m: lines.append(str(m)), level="DEBUG")


def test_console_and_failure_logs_never_hold_number_or_body() -> None:
    lines, sink = _capture_logs()
    try:
        send(OutgoingText(to=PHONE, body=BODY), transport=ConsoleTransport())
        fake = FakeTransport()
        fake.fail_with = httpx.ConnectError(f"cannot reach {PHONE}: {BODY}")
        send(OutgoingText(to=PHONE, body=BODY), transport=fake)
    finally:
        logger.remove(sink)
    text = "\n".join(lines)
    assert "not sent" in text and "failed" in text
    assert PHONE not in text and "rezoning" not in text and "5550123" not in text


def _twilio_settings() -> TextSettings:
    return TextSettings(
        transport="twilio",
        account_sid="ACtest0000",
        api_key_sid="SKtest0000",
        api_key_secret="key-secret",
        messaging_service_sid="MGtest0000",
    )


def test_twilio_posts_to_messages_api_through_messaging_service() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, json={"sid": "SM123"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    result = send(
        OutgoingText(to=PHONE, body=BODY),
        transport=TwilioTransport(_twilio_settings(), client=client),
    )
    assert (
        result.ok
        and result.provider_message_id == "SM123"
        and result.transport == "twilio"
    )
    req = seen[0]
    assert req.method == "POST"
    assert (
        str(req.url)
        == "https://api.twilio.com/2010-04-01/Accounts/ACtest0000/Messages.json"
    )
    form = dict(httpx.QueryParams(req.content.decode()))
    assert form == {"To": PHONE, "MessagingServiceSid": "MGtest0000", "Body": BODY}
    assert req.headers["authorization"].startswith("Basic ")


def test_twilio_error_status_is_a_failed_result() -> None:
    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(400, json={"message": f"bad {PHONE}"})
        )
    )
    result = send(
        OutgoingText(to=PHONE, body=BODY),
        transport=TwilioTransport(_twilio_settings(), client=client),
    )
    assert not result.ok and result.error == "HTTPStatusError"


def test_signature_matches_twilio_documented_example() -> None:
    url = "https://mycompany.com/myapp.php?foo=1&bar=2"
    params = {
        "CallSid": "CA1234567890ABCDE",
        "Caller": "+12349013030",
        "Digits": "1234",
        "From": "+12349013030",
        "To": "+18005551212",
    }
    expected = "0/KCTR6DLpKmkAf8muzZqo1nDgQ="
    assert compute_signature("12345", url, params) == expected
    assert is_valid_signature("12345", url, params, expected)
    assert not is_valid_signature("12345", url, {**params, "Digits": "9999"}, expected)
    assert not is_valid_signature("other-token", url, params, expected)
    assert not is_valid_signature("", url, params, expected)
    assert not is_valid_signature("12345", url, params, None)
