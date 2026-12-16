"""#1064: an approved hide or remove is honoured where data center quotes are served.

The runtime ``speaker_claim`` table runs on in-memory SQLite; the quotes are the route's own ``PositionQuote``.
"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.models import SpeakerClaim, User
from api.routes import speaker_claims as sc
from api.routes.data_centers import PositionQuote


@pytest.fixture()
def factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    for model in (User, SpeakerClaim):
        model.__table__.create(engine)
    make = sessionmaker(bind=engine)
    with make() as db:
        db.add(User(user_id=1, email="one@example.com"))
        db.commit()
    return make


def _claim(make, cid: str, action: str, status: str) -> None:
    with make() as db:
        db.add(SpeakerClaim(public_comment_id=cid, comment_source="meeting_comment", user_id=1,
                            requested_action=action, status=status))
        db.commit()


def _q(cid: str, name: str | None = "Audra T.") -> PositionQuote:
    return PositionQuote(public_comment_id=cid, quote="We need to study the water use first.",
                         speaker_display_name=name, match_basis="data_center_item")


def test_only_approved_hide_and_remove_count(factory) -> None:
    _claim(factory, "a", "hide", "approved")
    _claim(factory, "b", "remove", "approved")
    _claim(factory, "c", "hide", "pending")
    _claim(factory, "d", "remove", "rejected")
    _claim(factory, "e", "claim", "approved")
    assert sc.approved_hide_remove(["a", "b", "c", "d", "e", None], factory) == {"a": "hide", "b": "remove"}


def test_remove_wins_over_hide(factory) -> None:
    _claim(factory, "a", "hide", "approved")
    _claim(factory, "a", "remove", "approved")
    _claim(factory, "a", "hide", "approved")
    assert sc.approved_hide_remove(["a"], factory) == {"a": "remove"}


def test_no_ids_does_not_query() -> None:
    def boom():
        raise AssertionError("no query expected")

    assert sc.approved_hide_remove([None, "  "], boom) == {}


def test_missing_table_means_no_approved_requests() -> None:
    engine = create_engine("sqlite://", poolclass=StaticPool)
    assert sc.approved_hide_remove(["a"], sessionmaker(bind=engine)) == {}


def test_other_failure_answers_none() -> None:
    class _Broken:
        def __enter__(self):
            raise OperationalError("SELECT", {}, Exception("connection refused"))

        def __exit__(self, *a):
            return False

    assert sc.approved_hide_remove(["a"], _Broken) is None


def test_apply_hides_name_and_drops_removed() -> None:
    out = sc.apply_speaker_claims([_q("a"), _q("b"), _q("c")], {"a": "hide", "b": "remove"})
    assert [(q.public_comment_id, q.speaker_display_name) for q in out] == [("a", "A resident"), ("c", "Audra T.")]
    assert out[0].quote == "We need to study the water use first."  # the words stay; only the name changes


def test_failed_lookup_keeps_quotes_without_any_name() -> None:
    out = sc.apply_speaker_claims([_q("a"), _q("b", None)], None)
    assert [q.speaker_display_name for q in out] == [None, None] and len(out) == 2
