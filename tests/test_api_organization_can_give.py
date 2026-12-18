"""Which organizations a page may offer a way to give to (#4319; AGENTS.md, "Nonprofit and neutral")."""
from __future__ import annotations

import pytest

from api.routes.homeless_resources import build_query
from api.routes.organizations import can_give

OK = {"subsection_code": "03", "foundation_code": "15", "ntee_code": "C30"}


def test_an_ordinary_501c3_can_be_given_to():
    assert can_give("River Trust", "12-3456789", OK) is True


@pytest.mark.parametrize(
    ("name", "ein", "record"),
    [
        ("River Trust", "123456789", {**OK, "foundation_code": "10"}),  # the IRS says it is a church
        ("River Trust", "123456789", {**OK, "ntee_code": "X20"}),  # religion-related
        ("Grace Church", "123456789", OK),  # religious by name
        ("Masjid Omar", "123456789", OK),
        ("River Trust", "123456789", {**OK, "subsection_code": "04"}),  # a 501(c)(4) can lobby without the limit
        ("Yes on Measure 4", "123456789", OK),  # a ballot measure campaign
        ("Tuscaloosa County Democratic Party", "123456789", OK),
        ("River Trust", "123456789", {**OK, "ntee_code": None}),  # unknown kind
        ("River Trust", "123456789", {**OK, "foundation_code": ""}),
        ("River Trust", "123456789", {**OK, "subsection_code": None}),
        ("River Trust", "123456789", None),  # not on the IRS list we hold
        ("River Trust", None, OK),
        ("River Trust", "12345", OK),
        (None, "123456789", OK),
    ],
)
def test_religious_political_and_unknown_are_never_given_to(name, ein, record):
    assert can_give(name, ein, record) is False


def _query(**kw):
    return build_query(
        jurisdiction_id="testville_1", state_code=None, lat=None, lon=None, radius_miles=10, tags=[], limit=5, **kw
    )[0]


def test_place_of_worship_filter_is_a_to_z_and_never_shows_a_withheld_location():
    sql = _query(place_of_worship=True)
    assert "is_place_of_worship AND NOT location_withheld" in sql
    assert "ORDER BY lower(name), resource_id" in sql
    assert "is_place_of_worship" not in _query()
