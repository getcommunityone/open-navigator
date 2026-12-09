"""Offline tests for Grants.gov eligibility / funding-category tagging (#2834)."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from ingestion.grants_gov import client as gg_client
from ingestion.grants_gov.bronze import (
    _write_seed,
    facet_codes,
    merge_tags,
    parse_grants_date,
)
from ingestion.grants_gov.client import GrantsGovBlocked, GrantsGovClient

NOW = datetime(2026, 12, 9, tzinfo=UTC)


def _hit(i: str, **kw):
    return {
        "id": i,
        "number": f"N-{i}",
        "title": "t",
        "openDate": "12/01/2026",
        "closeDate": "01/15/2027",
        "oppStatus": "posted",
        **kw,
    }


def test_merge_tags_unions_codes_per_id():
    hits = [_hit("1"), _hit("2"), _hit("3")]
    recs = {
        r["opportunity_id"]: r
        for r in merge_tags(
            hits,
            {"12": {"1", "2"}, "13": {"1"}},
            {"ELT": {"2"}, "BC": {"1", "2"}},
            NOW,
        )
    }
    assert recs["1"]["eligibility_codes"] == ["12", "13"]
    assert recs["1"]["funding_category_codes"] == ["BC"]
    assert recs["2"]["eligibility_codes"] == ["12"]
    assert recs["2"]["funding_category_codes"] == ["BC", "ELT"]
    # untagged id gets empty arrays, not None
    assert recs["3"]["eligibility_codes"] == []
    assert recs["3"]["funding_category_codes"] == []
    assert all(r["fetched_at"] == NOW for r in recs.values())


def test_merge_tags_dedupes_and_skips_idless():
    recs = merge_tags([_hit("1"), _hit("1"), {"title": "no id"}], {}, {}, NOW)
    assert [r["opportunity_id"] for r in recs] == ["1"]


def test_parse_dates():
    assert parse_grants_date("12/31/2026") == date(2026, 12, 31)
    assert parse_grants_date("2026-12-31") == date(2026, 12, 31)
    assert parse_grants_date("") is None
    assert parse_grants_date("garbage") is None


def test_facet_codes_and_seed_quoting(tmp_path):
    data = {
        "data": {
            "eligibilities": [
                {"value": "12", "label": "Nonprofits, 501(c)(3)", "count": 5},
                {"value": "00", "label": "State governments", "count": 1},
                {"value": "", "label": "x"},
            ]
        }
    }
    codes = facet_codes(data, "eligibilities")
    assert [c["value"] for c in codes] == ["12", "00"]
    out = tmp_path / "e.csv"
    _write_seed(out, codes)
    lines = out.read_text().splitlines()
    assert lines[0] == "code,label"
    assert lines[1] == "00,State governments"  # leading zero kept
    assert lines[2] == '12,"Nonprofits, 501(c)(3)"'


def test_user_agent_is_honest():
    ua = GrantsGovClient()._headers["User-Agent"]
    assert "open-navigator" in ua.lower()


def test_blocked_status_stops_without_retry():
    class R:
        status_code = 429
        text = ""

    with pytest.raises(GrantsGovBlocked):
        GrantsGovClient._check(R(), "https://api.grants.gov/x")  # type: ignore[arg-type]


def test_throttle_enforces_min_gap(monkeypatch):
    sleeps = []
    t = [100.0]
    monkeypatch.setattr(gg_client.time, "monotonic", lambda: t[0])
    monkeypatch.setattr(gg_client.time, "sleep", lambda s: sleeps.append(s))
    c = GrantsGovClient()
    c._last_request = 99.8
    c._throttle()
    assert sleeps and sleeps[0] == pytest.approx(0.8)
