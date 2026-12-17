"""#4251: the transactional confirmation email (core_lib.email.confirmation), a separate message type with no stop links.

Fake transport only: no network, no real email. Addresses are on the reserved .test domain.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from core_lib.email import (
    ConfirmationEmail,
    EmailRefused,
    EmailSettings,
    FakeTransport,
    OutgoingEmail,
    build_confirmation_mime,
    build_mime,
    send_confirmation,
)

SITE = "https://site.example.test"
LINK = f"{SITE}/newsletter/confirm?token=abc123"
SETTINGS = EmailSettings(
    transport="fake",
    postal_address="1 Test Street, Testville, AL 35000",
    token_secret="x" * 32,
    public_site_url=SITE,
)


def _msg(**kw) -> ConfirmationEmail:
    base = dict(
        to="reader@example.test",
        subject="Confirm Our Town Weekly · Testville",
        confirm_url=LINK,
        place_name="Testville",
    )
    base.update(kw)
    return ConfirmationEmail(**base)


def test_built_with_sender_reply_to_postal_address_and_the_ignore_line():
    mime = build_confirmation_mime(_msg(), SETTINGS)
    assert mime["From"] and mime["Reply-To"] and mime["To"] == "reader@example.test"
    body = mime.get_body(("plain",)).get_content()
    assert LINK in body
    assert "1 Test Street, Testville, AL 35000" in body
    assert (
        "If you didn't ask for this, ignore this email and nothing more will come."
        in body
    )
    html = mime.get_body(("html",)).get_content()
    assert LINK in html and "ignore this email" in html
    # One link only: nothing bound to a user id.
    assert mime["List-Unsubscribe"] is None
    assert body.count("token=") == 1


def test_refused_without_postal_address_or_sender():
    with pytest.raises(EmailRefused):
        build_confirmation_mime(_msg(), replace(SETTINGS, postal_address=""))
    with pytest.raises(EmailRefused):
        build_confirmation_mime(_msg(), replace(SETTINGS, sender=""))


@pytest.mark.parametrize(
    "bad",
    [
        {"to": "not-an-address"},
        {"confirm_url": "https://site.example.test/newsletter/confirm"},
        {"confirm_url": LINK + "\nBcc: x@example.test"},
        {"subject": "Hi\r\nBcc: x@example.test"},
        {"subject": " "},
    ],
)
def test_refused_for_bad_parts(bad):
    with pytest.raises(EmailRefused):
        build_confirmation_mime(_msg(**bad), SETTINGS)


def test_send_confirmation_uses_the_transport():
    transport = FakeTransport()
    result = send_confirmation(_msg(), settings=SETTINGS, transport=transport)
    assert result.ok and len(transport.sent) == 1


def test_send_confirmation_reports_failure_without_text():
    transport = FakeTransport()
    transport.fail_with = OSError("reader@example.test refused")
    result = send_confirmation(_msg(), settings=SETTINGS, transport=transport)
    assert not result.ok and result.error == "OSError"


def test_outgoing_email_checks_are_unchanged():
    with pytest.raises(EmailRefused):
        build_mime(
            OutgoingEmail(
                to="reader@example.test",
                subject="s",
                text="t",
                html="<p>t</p>",
                reason="r",
                stop_links=(),
                stop_all_url="",
                one_click_url="",
            ),
            SETTINGS,
        )
