"""#1622: Money Moves lens renders '—' when net_dollar_impact is unavailable (None)."""

from __future__ import annotations

from api.routes.lenses import _stats_money, stats_contested


def test_stats_money_renders_em_dash_when_amount_unavailable() -> None:
    row = {
        "net_dollar_impact": None,
        "outcome": "Approved",
        "primary_theme": "Finance",
    }
    stats = _stats_money(row)
    assert stats[0].label == "Amount"
    assert stats[0].value == "—"
    assert stats[0].tone is None


def test_stats_money_formats_real_amount() -> None:
    row = {
        "net_dollar_impact": 2_700_000,
        "outcome": "Approved",
        "primary_theme": "Parks",
    }
    stats = _stats_money(row)
    assert stats[0].label == "Amount"
    assert stats[0].value == "$2.7M"
    assert stats[0].tone == "green"


def test_stats_money_omits_exact_zero() -> None:
    row = {
        "net_dollar_impact": 0,
        "outcome": "Approved",
        "primary_theme": "Finance",
    }
    labels = [s.label for s in _stats_money(row)]
    assert "Amount" not in labels


def test_stats_contested_still_omits_none_amount() -> None:
    row = {
        "total_votes": 5,
        "votes_yes": 3,
        "votes_no": 2,
        "competing_views_count": 2,
        "net_dollar_impact": None,
    }
    labels = [s.label for s in stats_contested(row)]
    assert "Dollar amount" not in labels
    # #4567: neutral words for the views count.
    assert "Views raised" in labels and "Opposing views" not in labels
