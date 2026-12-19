"""Tests for sourced per-jurisdiction approval limits in the flags lens (#4442)."""

from __future__ import annotations

import json

from api.routes.lenses import _build_flag_card


def test_build_flag_card_uses_sourced_limit_and_url() -> None:
    row = {
        "event_description": "Paving contract",
        "amount": 28500,
        "amount_type": "contract",
        "analysis_id": 42,
        "financial_item_id": "fi_42",
        "jurisdiction_name": "Testville",
        "state_code": "AL",
        "state": "Alabama",
        "evidence": json.dumps(
            {
                "amount": 28500,
                "approval_limit": 30000,
                "limit_kind": "formal_bid",
                "pct_below_limit": 5.0,
                "source_url": "https://example.gov/code/purchasing",
                "as_of": "2026-12-19",
            }
        ),
    }
    card = _build_flag_card(row)
    assert card.badge == "Near $30,000 formal bid limit"
    assert "$50,000" not in (card.badge or "")
    assert card.description == "Limit source: https://example.gov/code/purchasing (as of 2026-12-19)"
    assert card.stats[0].value == "$28,500"
    assert card.stats[2].value == "5.0% under"
    assert card.stats[2].label == "$30,000"
    assert card.url == "/meetings/42?item=fi_42"


def test_build_flag_card_council_approval_kind_label() -> None:
    row = {
        "event_description": "Software renewal",
        "amount": 24000,
        "amount_type": None,
        "analysis_id": None,
        "financial_item_id": None,
        "jurisdiction_name": "Sampletown",
        "state_code": "GA",
        "state": "Georgia",
        "evidence": json.dumps(
            {
                "approval_limit": 25000,
                "limit_kind": "council_approval",
                "pct_below_limit": 4.0,
                "source_url": "https://sampletown.gov/purchasing",
            }
        ),
    }
    card = _build_flag_card(row)
    assert card.badge == "Near $25,000 council approval limit"
    assert card.description == "Limit source: https://sampletown.gov/purchasing"
    assert card.url is None
