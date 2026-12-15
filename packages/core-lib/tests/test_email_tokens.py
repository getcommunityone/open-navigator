"""#3576: unsubscribe tokens are signed, hold no address, never expire, and fail on any changed byte."""

from __future__ import annotations

import base64

import pytest
from core_lib.email import UnsubscribeClaim, make_token, read_token

SECRET = "test-secret-" + "y" * 32


@pytest.mark.parametrize(
    "scope,target",
    [("place", "test_place_al"), ("topic", "data-centers"), ("all", None)],
)
def test_round_trip(scope, target):
    token = make_token(42, scope, target, secret=SECRET)
    assert read_token(token, secret=SECRET) == UnsubscribeClaim(
        user_id=42, scope=scope, target=target
    )


def test_scope_all_has_no_target_and_a_target_breaks_it():
    assert (
        read_token(make_token(5, "all", None, secret=SECRET), secret=SECRET).target
        is None
    )
    with pytest.raises(ValueError):
        make_token(5, "all", "test_place_al", secret=SECRET)
    with pytest.raises(ValueError):
        make_token(5, "place", "", secret=SECRET)


def test_every_changed_byte_fails():
    token = make_token(42, "place", "test_place_al", secret=SECRET)
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    for i, ch in enumerate(token):
        if ch == ".":
            continue
        swapped = alphabet[(alphabet.index(ch) + 1) % len(alphabet)]
        changed = token[:i] + swapped + token[i + 1 :]
        assert read_token(changed, secret=SECRET) is None, i


def test_another_users_payload_with_the_old_signature_fails():
    token = make_token(42, "all", None, secret=SECRET)
    _, sig = token.split(".")
    forged = base64.urlsafe_b64encode(b"1:43:all:").rstrip(b"=").decode() + "." + sig
    assert read_token(forged, secret=SECRET) is None


def test_another_secret_and_junk_fail():
    token = make_token(42, "topic", "data-centers", secret=SECRET)
    assert read_token(token, secret="other-secret-" + "z" * 32) is None
    for junk in ("", "abc", "a.b.c", "....", "%%%.###", token + "A", "x" * 5000, None):
        assert read_token(junk, secret=SECRET) is None


def test_no_email_inside_and_no_expiry_field():
    token = make_token(42, "place", "test_place_al", secret=SECRET)
    payload = base64.urlsafe_b64decode(token.split(".")[0] + "==").decode()
    assert payload == "1:42:place:test_place_al"
    assert "@" not in payload


def test_a_secret_is_required():
    with pytest.raises(ValueError):
        make_token(1, "all", None, secret="")
    with pytest.raises(ValueError):
        read_token("a.b", secret="")
