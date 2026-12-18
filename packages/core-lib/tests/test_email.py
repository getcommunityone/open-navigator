"""#3576: every email carries From, Reply-To, the CAN-SPAM footer and RFC 8058 headers, or isn't built.

Fake and console transports only: no network, no real email. Addresses are on the reserved .test domain.
"""

from __future__ import annotations

import smtplib
from dataclasses import replace

import pytest
from core_lib.email import (
    ONE_CLICK_POST,
    STOP_ALL_LABEL,
    ConsoleTransport,
    EmailConfigError,
    EmailRefused,
    EmailSettings,
    FakeTransport,
    OutgoingEmail,
    SmtpTransport,
    StopLink,
    azure_smtp_username,
    build_mime,
    get_transport,
    make_token,
    one_click_url,
    send,
    unsubscribe_page_url,
)
from loguru import logger

SECRET = "test-secret-" + "x" * 32
SITE = "https://site.example.test"
POSTAL = "5617 Lakeridge Court, Tuscaloosa, AL 35406"
SETTINGS = EmailSettings(
    transport="fake", postal_address=POSTAL, token_secret=SECRET, public_site_url=SITE
)


@pytest.fixture()
def caplog(caplog):
    """loguru into caplog, so tests can read what was logged."""
    handler_id = logger.add(caplog.handler, format="{message}", level="DEBUG")
    yield caplog
    logger.remove(handler_id)


def _message(**overrides) -> OutgoingEmail:
    place = make_token(7, "place", "test_place_al", secret=SECRET)
    all_token = make_token(7, "all", None, secret=SECRET)
    base = OutgoingEmail(
        to="reader-7@example.test",
        subject="Our Town Weekly for Testville",
        text="Decisions made\n- One decision",
        html="<html><body><h1>Our Town Weekly for Testville</h1></body></html>",
        reason="You follow Testville on CommunityOne Navigator",
        stop_links=(
            StopLink(
                "Our Town Weekly for Testville", unsubscribe_page_url(SITE, place)
            ),
        ),
        stop_all_url=unsubscribe_page_url(SITE, all_token),
        one_click_url=one_click_url(SITE, all_token),
    )
    return replace(base, **overrides)


def _parts(mime) -> tuple[str, str]:
    text = mime.get_body(preferencelist=("plain",)).get_content()
    html = mime.get_body(preferencelist=("html",)).get_content()
    return text, html


def test_the_fake_transport_gets_every_header_and_the_footer():
    fake = FakeTransport()
    result = send(_message(), settings=SETTINGS, transport=fake)
    assert result.ok and result.transport == "fake" and result.provider_message_id
    (mime,) = fake.sent
    assert mime["From"] == "CommunityOne Navigator <support@communityone.com>"
    assert mime["Reply-To"] == "support@communityone.com"
    assert mime["To"] == "reader-7@example.test"
    assert mime["Subject"] == "Our Town Weekly for Testville"
    assert (
        mime["List-Unsubscribe"]
        == f"<{SITE}/api/unsubscribe?token={make_token(7, 'all', None, secret=SECRET)}>"
    )
    assert (
        mime["List-Unsubscribe-Post"] == ONE_CLICK_POST == "List-Unsubscribe=One-Click"
    )
    assert mime["Message-ID"].endswith("@communityone.com>")
    assert fake.envelopes == [("support@communityone.com", "reader-7@example.test")]

    text, html = _parts(mime)
    for body in (text, html):
        assert POSTAL in body
        assert "You follow Testville on CommunityOne Navigator." in body
        assert "Stop Our Town Weekly for Testville" in body
        assert STOP_ALL_LABEL in body
        assert f"{SITE}/unsubscribe?token=" in body
    # The footer sits inside the HTML body, before </body>.
    assert html.index(POSTAL) < html.lower().index("</body>")


def test_reply_to_follows_the_setting():
    mime = build_mime(_message(), replace(SETTINGS, reply_to="help@example.test"))
    assert mime["Reply-To"] == "help@example.test"


@pytest.mark.parametrize(
    "settings_change,message_change,missing",
    [
        ({"postal_address": ""}, {}, "postal address"),
        ({"sender": "no address here"}, {}, "From"),
        ({}, {"stop_links": ()}, "stop link per place or topic"),
        (
            {},
            {
                "stop_links": (
                    StopLink(
                        "Our Town Weekly for Testville",
                        "https://x.example.test/no-token",
                    ),
                )
            },
            "stop link",
        ),
        ({}, {"stop_all_url": ""}, "stop-all link"),
        ({}, {"one_click_url": ""}, "List-Unsubscribe"),
        ({}, {"reason": " "}, "reason"),
        ({}, {"to": "not-an-address"}, "recipient"),
        ({}, {"subject": ""}, "subject"),
        ({}, {"text": ""}, "plain text"),
        ({}, {"html": ""}, "HTML"),
    ],
)
def test_send_refuses_without_a_required_part(settings_change, message_change, missing):
    fake = FakeTransport()
    with pytest.raises(EmailRefused) as err:
        send(
            _message(**message_change),
            settings=replace(SETTINGS, **settings_change),
            transport=fake,
        )
    assert missing in str(err.value)
    assert "@" not in str(err.value)
    assert fake.sent == []


def test_header_injection_and_caller_set_unsubscribe_headers_are_refused():
    with pytest.raises(EmailRefused):
        build_mime(_message(subject="Hi\r\nBcc: someone@example.test"), SETTINGS)
    with pytest.raises(EmailRefused):
        build_mime(
            _message(extra_headers={"List-Unsubscribe": "<mailto:x@example.test>"}),
            SETTINGS,
        )


def test_html_in_the_footer_is_escaped():
    _, html = _parts(
        build_mime(_message(reason='You follow <script>alert("x")</script>'), SETTINGS)
    )
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_a_delivery_failure_is_a_failed_result_with_no_address_logged(caplog):
    fake = FakeTransport()
    fake.fail_with = smtplib.SMTPRecipientsRefused(
        {"reader-7@example.test": (550, b"no such user")}
    )
    result = send(_message(), settings=SETTINGS, transport=fake)
    assert not result.ok and result.error == "SMTPRecipientsRefused"
    assert "email send failed" in caplog.text
    assert "@" not in caplog.text and "token" not in caplog.text.lower()


def test_console_transport_logs_no_address_and_no_token(caplog):
    message = _message()
    result = send(message, settings=replace(SETTINGS, transport="console"))
    assert result.ok and result.transport == "console"
    assert "Our Town Weekly for Testville" in caplog.text
    assert "[recipient]" in caplog.text and "List-Unsubscribe" in caplog.text
    assert "@" not in caplog.text
    token = message.one_click_url.split("token=", 1)[1]
    assert token not in caplog.text
    assert make_token(7, "place", "test_place_al", secret=SECRET) not in caplog.text


def test_settings_from_env_defaults_to_console_and_the_owner_sender():
    s = EmailSettings.from_env({})
    assert s.transport == "console"
    assert isinstance(get_transport(s), ConsoleTransport)
    assert s.sender == "CommunityOne Navigator <support@communityone.com>"
    assert (s.smtp_host, s.smtp_port) == ("smtp.azurecomm.net", 587)
    assert s.postal_address == ""  # no default: nothing is built until it is set
    with pytest.raises(EmailConfigError):
        EmailSettings.from_env({"EMAIL_TRANSPORT": "carrier-pigeon"})
    with pytest.raises(EmailConfigError):
        s.require_token_secret()


def test_smtp_needs_its_settings_and_the_azure_user_name_format():
    with pytest.raises(EmailConfigError) as err:
        get_transport(EmailSettings(transport="smtp"))
    assert "SMTP_USER" in str(err.value) and "SMTP_PASSWORD" in str(err.value)
    assert (
        azure_smtp_username("acs-test", "client-id", "tenant-id")
        == "acs-test.client-id.tenant-id"
    )


def test_smtp_transport_uses_starttls_and_login(monkeypatch):
    calls: list[str] = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            calls.append(f"connect {host}:{port}")

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            calls.append("quit")

        def ehlo(self):
            calls.append("ehlo")

        def starttls(self, context):
            calls.append("starttls")

        def login(self, user, password):
            calls.append(f"login {user}")

        def send_message(self, mime, from_addr, to_addrs):
            calls.append(f"send {len(to_addrs)}")

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    transport = SmtpTransport(
        "smtp.azurecomm.net", 587, "acs.app.tenant", "not-a-real-secret"
    )
    result = send(_message(), settings=SETTINGS, transport=transport)
    assert result.ok and result.transport == "smtp"
    assert calls == [
        "connect smtp.azurecomm.net:587",
        "ehlo",
        "starttls",
        "ehlo",
        "login acs.app.tenant",
        "send 1",
        "quit",
    ]


def test_resend_needs_settings_only(monkeypatch):
    """The 2027 move off Azure email (#3766): Resend's SMTP is reached by changing settings, not code.

    Values from text-and-email-providers-decision.md ("Email: the move to Resend").
    """
    calls: list[str] = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            calls.append(f"connect {host}:{port}")

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            calls.append("quit")

        def ehlo(self):
            calls.append("ehlo")

        def starttls(self, context):
            calls.append("starttls")

        def login(self, user, password):
            calls.append(f"login {user}")

        def send_message(self, mime, from_addr, to_addrs):
            calls.append(f"send from {from_addr.rsplit('@', 1)[-1]}")

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    settings = EmailSettings.from_env(
        {
            "EMAIL_TRANSPORT": "smtp",
            "SMTP_HOST": "smtp.resend.com",
            "SMTP_PORT": "587",
            "SMTP_USER": "resend",
            "SMTP_PASSWORD": "not-a-real-key",
            "EMAIL_FROM": "CommunityOne Navigator <support@updates.communityone.com>",
            "EMAIL_REPLY_TO": "support@communityone.com",
            "EMAIL_POSTAL_ADDRESS": SETTINGS.postal_address,
            "EMAIL_TOKEN_SECRET": SECRET,
            "PUBLIC_SITE_URL": "https://www.communityone.com",
        }
    )
    transport = get_transport(settings)
    assert isinstance(transport, SmtpTransport)
    result = send(_message(), settings=settings, transport=transport)
    assert result.ok and result.transport == "smtp"
    assert calls == [
        "connect smtp.resend.com:587",
        "ehlo",
        "starttls",
        "ehlo",
        "login resend",
        "send from updates.communityone.com",
        "quit",
    ]
    mime = build_mime(_message(), settings)
    assert mime["Reply-To"] == "support@communityone.com"
    assert mime["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"


def test_list_unsubscribe_goes_out_as_a_plain_uri_on_the_wire():
    """Mail apps read the raw header: an RFC 2047 encoded word (=?utf-8?q?...) is not a URI (review of #3629)."""
    message = _message()
    raw = build_mime(message, SETTINGS).as_bytes().decode("ascii")
    headers = raw.split("\r\n\r\n", 1)[0].split("\r\n")
    assert f"List-Unsubscribe: <{message.one_click_url}>" in headers
    assert "List-Unsubscribe-Post: List-Unsubscribe=One-Click" in headers
    assert "=?utf-8?" not in raw.split("\r\n\r\n", 1)[0]


def test_port_465_uses_implicit_tls(monkeypatch):
    """Port 465 opens TLS first and skips STARTTLS (587 is blocked on some networks, #4445)."""
    calls: list[str] = []

    class FakeSMTPSSL:
        def __init__(self, host, port, timeout=None, context=None):
            calls.append(f"connect-ssl {host}:{port}")

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            calls.append("quit")

        def login(self, user, password):
            calls.append(f"login {user}")

        def send_message(self, mime, from_addr, to_addrs):
            calls.append(f"send {len(to_addrs)}")

    def no_plain_smtp(*a, **k):
        raise AssertionError("port 465 must not use plain SMTP + STARTTLS")

    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTPSSL)
    monkeypatch.setattr(smtplib, "SMTP", no_plain_smtp)
    transport = SmtpTransport("smtp.example.org", 465, "user", "not-a-real-secret")
    result = send(_message(), settings=SETTINGS, transport=transport)
    assert result.ok
    assert calls == ["connect-ssl smtp.example.org:465", "login user", "send 1", "quit"]
