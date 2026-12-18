"""Money Moves public-spending lens (#4217): approved public money only.

Denied / withdrawn / presented / discussed outcomes, private developer costs, and
duplicate subject_keys must not inflate the total. DB is mocked; dollar figures are
fixture stand-ins for filter behaviour, not warehouse demos.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

from api.routes import money_flow


def _row(
    *,
    decision_id: str,
    amount: float,
    outcome: str,
    is_public_spend: bool = True,
    subject_key: str | None = None,
    title: str | None = None,
    jurisdiction_id: str = "tuscaloosa_0177256",
) -> dict[str, Any]:
    return {
        "event_decision_id": decision_id,
        "title": title or f"Decision {decision_id}",
        "net_dollar_impact": amount,
        "outcome": outcome,
        "occurred_at": date(2025, 11, 4),
        "votes_yes": 8,
        "votes_no": 0,
        "total_votes": 8,
        "jurisdiction_id": jurisdiction_id,
        "subject_key": subject_key,
        "is_public_spend": is_public_spend,
    }


class _SpendConn:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows
        self.calls: list[tuple[Any, ...]] = []

    async def fetch(self, sql: str, *params: Any) -> list[dict[str, Any]]:
        self.calls.append((sql, params))
        return list(self.rows)


def _lens(rows: list[dict[str, Any]]) -> money_flow.FlowLens:
    return asyncio.run(
        money_flow._spending(
            _SpendConn(rows),
            state_code="AL",
            city="Tuscaloosa",
            scope_label="Tuscaloosa, AL",
            jurisdiction_id="tuscaloosa_0177256",
        )
    )


def test_outcome_is_approved_matches_dbt_polarity() -> None:
    assert money_flow.outcome_is_approved("Approved 8–0")
    assert money_flow.outcome_is_approved("Adopted")
    assert money_flow.outcome_is_approved("Passed as amended")
    assert not money_flow.outcome_is_approved("Denied 0–8")
    assert not money_flow.outcome_is_approved("Withdrawn by applicant")
    assert not money_flow.outcome_is_approved("Presented")
    assert not money_flow.outcome_is_approved("Discussed; no action")
    assert not money_flow.outcome_is_approved("Recommended for approval")
    assert not money_flow.outcome_is_approved(None)
    assert not money_flow.outcome_is_approved("")


def test_denied_decision_is_left_out() -> None:
    lens = _lens([_row(decision_id="denied", amount=400_000_000, outcome="Denied 0–8")])
    assert lens.placeholder and lens.links == []


def test_withdrawn_decision_is_left_out() -> None:
    lens = _lens([_row(decision_id="out", amount=12_000_000, outcome="Withdrawn")])
    assert lens.placeholder


def test_presented_or_discussed_only_is_left_out() -> None:
    lens = _lens(
        [
            _row(decision_id="budget", amount=239_800_000, outcome="Presented"),
            _row(decision_id="talk", amount=50_000_000, outcome="Discussed only"),
        ]
    )
    assert lens.placeholder and lens.links == []


def test_private_project_is_left_out() -> None:
    lens = _lens(
        [
            _row(
                decision_id="subdiv",
                amount=400_000_000,
                outcome="Approved",
                is_public_spend=False,
                title="Private high-density subdivision",
            )
        ]
    )
    assert lens.placeholder and lens.links == []


def test_same_subject_is_not_double_counted() -> None:
    lens = _lens(
        [
            _row(
                decision_id="bond",
                amount=45_000_000,
                outcome="Approved",
                subject_key="mlk-jack-warner-phase-3",
                title="Bond ordinance Phase 3",
            ),
            _row(
                decision_id="funding",
                amount=84_000_000,
                outcome="Approved",
                subject_key="mlk-jack-warner-phase-3",
                title="Funding agreement Phase 3",
            ),
        ]
    )
    assert not lens.placeholder
    assert len(lens.links) == 1
    assert lens.links[0].value == 84_000_000
    assert lens.head_amount == "$84.0M"
    assert "approved public spending" in lens.head_label


def test_approved_public_money_is_kept() -> None:
    lens = _lens(
        [
            _row(decision_id="denied", amount=400_000_000, outcome="Denied"),
            _row(decision_id="private", amount=200_000_000, outcome="Approved", is_public_spend=False),
            _row(
                decision_id="ok",
                amount=1_500_000,
                outcome="Approved",
                title="Water plant contract award",
            ),
        ]
    )
    assert not lens.placeholder
    assert len(lens.links) == 1
    assert lens.links[0].value == 1_500_000
    assert lens.head_amount == "$1.5M"


def test_spending_sql_marks_public_money_and_overfetches() -> None:
    assert "is_public_spend" in money_flow._SPENDING_SQL
    assert "event_financial_item" in money_flow._SPENDING_SQL
    assert money_flow._PUBLIC_AMOUNT_TYPE_RE in money_flow._SPENDING_SQL
    conn = _SpendConn([])
    asyncio.run(
        money_flow._spending(
            conn, state_code=None, city=None, scope_label="Local government"
        )
    )
    # Default lens wants 6 items; fetch_limit is max(6*5, 30) = 30.
    assert conn.calls[0][1][4] == 30
