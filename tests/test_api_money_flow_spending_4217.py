"""Money Moves public-spending lens (#4217): approved public money only.

Denied / withdrawn / presented / discussed outcomes, private developer costs, and
duplicate subject_keys must not inflate the total. DB is mocked; dollar figures are
fixture stand-ins for filter behaviour, not warehouse demos.
"""

from __future__ import annotations

import asyncio
import re
from datetime import date
from typing import Any

from api.routes import money_flow


def _row(
    *,
    decision_id: str,
    amount: float,
    outcome: str,
    is_public_spend: bool = True,
    public_amount: float | None = None,
    subject_key: str | None = None,
    title: str | None = None,
    statement: str | None = None,
    body: str | None = "City Council",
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
        "jurisdiction_name": "Tuscaloosa",
        "state_code": "AL",
        "decision_statement": statement,
        "jurisdiction_type": "city",
        "body_name": body,
        "subject_key": subject_key,
        # #4485: the decision's largest public money item; None when it has none (developer / private money only).
        "public_spend_amount": (amount if public_amount is None else public_amount) if is_public_spend else None,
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
                subject_key="phase-3-project",
                title="Bond ordinance Phase 3",
            ),
            _row(
                decision_id="funding",
                amount=84_000_000,
                outcome="Approved",
                subject_key="phase-3-project",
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
    assert "public_spend_amount" in money_flow._SPENDING_SQL
    assert "event_financial_item" in money_flow._SPENDING_SQL
    assert money_flow._PUBLIC_AMOUNT_TYPE_RE in money_flow._SPENDING_SQL
    conn = _SpendConn([])
    asyncio.run(
        money_flow._spending(
            conn, state_code=None, city=None, scope_label="Local government"
        )
    )
    # Default lens wants 6 items; fetch_limit is max(6*20, 120) = 120 (#4485: stricter filters drop more candidates).
    assert conn.calls[0][1][4] == 120


# --- #4485: the amount is the public items', negated approvals don't count, revenue isn't spending, no contracts ------


def test_the_amount_shown_is_the_public_item_not_the_whole_decision() -> None:
    # A decision whose net_dollar_impact mixes a private project with a small public line counts only the public line.
    lens = _lens([_row(decision_id="mixed", amount=400_000_000, public_amount=250_000, outcome="Approved 5-0")])
    assert len(lens.links) == 1
    assert lens.links[0].value == 250_000
    assert lens.head_amount == money_flow.money_fmt(250_000)


def test_the_spending_sql_takes_the_largest_positive_public_item() -> None:
    sql = money_flow._SPENDING_SQL
    assert "max(f.amount)" in sql and "f.amount > 0" in sql
    assert "net_dollar_impact IS NOT NULL" in sql  # candidates are still the decisions with money at stake


def test_negated_or_refused_approvals_are_not_approved() -> None:
    for outcome in (
        "Disapproved",
        "Not accepted",
        "Motion to approve failed",
        "Failed to pass",
        "Tabled",
        "Deferred to next meeting",
        "Withdrawn",
        "Vetoed by mayor",
        "No action taken",
        "Did not pass",
        "Was not approved",
        "Discussion and deep concern, no formal vote taken on budget adoption.",
    ):
        assert not money_flow.outcome_is_approved(outcome), outcome
    for outcome in ("Approved", "Approved 7-0 with no opposition", "Adopted as amended", "Contract awarded"):
        assert money_flow.outcome_is_approved(outcome), outcome


def test_revenue_coming_in_is_not_spending() -> None:
    pattern = re.compile(money_flow._PUBLIC_AMOUNT_TYPE_RE)
    for kind in ("fee", "fine", "tax", "property tax levy", "revenue"):
        assert not pattern.search(kind), kind
    for kind in ("contract", "appropriation", "expenditure", "grant", "bond", "capital", "budget"):
        assert pattern.search(kind), kind
    not_spending = re.compile(money_flow._NOT_SPENDING_AMOUNT_TYPE_RE)
    for kind in ("capital investment", "investment_value", "tax abatement", "assessed valuation"):
        assert not_spending.search(kind), kind
    for kind in ("capital", "capital project", "contract", "budget"):
        assert not not_spending.search(kind), kind
    assert money_flow._NOT_SPENDING_AMOUNT_TYPE_RE in money_flow._SPENDING_SQL


def test_a_search_never_folds_in_unverified_contract_lines() -> None:
    conn = _SpendConn([_row(decision_id="ok", amount=2_000_000, outcome="Approved", title="Water plant upgrade")])
    lens = asyncio.run(
        money_flow._spending(
            conn, state_code="AL", city="Tuscaloosa", scope_label="Tuscaloosa, AL", q="water",
            jurisdiction_id="tuscaloosa_0177256",
        )
    )
    assert len(conn.calls) == 1  # only the decision query; contract lines have no approval or funding check
    assert [link.meta.source_label for link in lens.links] == ["decision"]
    assert lens.count_label == "1 decision"


def test_the_headline_says_how_it_was_calculated() -> None:
    lens = _lens([_row(decision_id="ok", amount=1_500_000, outcome="Approved")])
    assert lens.how_calculated
    for words in ("approved decisions", "largest item of government money", "left out", "not the government's whole budget"):
        assert words in lens.how_calculated
    empty = _lens([_row(decision_id="denied", amount=1_500_000, outcome="Denied")])
    assert empty.placeholder and empty.head_amount == "—" and empty.how_calculated is None


def test_proposals_scenarios_and_requests_are_not_approved_items() -> None:
    item = re.compile(money_flow._NOT_APPROVED_ITEM_RE)
    for text in (
        "Proposed FY27 Budget - Scenario 3",
        "Swayback Bridge replacement grant funding request",
        "Money spent on the museum (criticized, likely hyperbole)",
        "Estimated annual cost for pay raises",
    ):
        assert item.search(text.lower()), text
    for text in ("Contract award for wastewater plant expansion", "2026 general fund budget"):
        assert not item.search(text.lower()), text
    assert money_flow._NOT_APPROVED_ITEM_RE in money_flow._SPENDING_SQL


def test_a_title_goes_through_the_privacy_filter_before_it_is_cut(monkeypatch) -> None:
    """#5551; the name and the address are made up. The chart's label is cut to 40 letters."""

    async def loaded() -> None:
        return None

    monkeypatch.setattr(money_flow, "ensure_officials", loaded)
    lens = _lens([
        _row(decision_id="d1", amount=100.0, outcome="Approved",
             title="Settlement for the house of Dana Quillfeather at 4127 Elmwood approved",
             statement="The council approved a settlement for the home at 4127 Elmwood Drive.")
    ])
    said = lens.model_dump_json()
    assert "Quillfeather" not in said and "Elmwood" not in said and "4127" not in said
    assert lens.links[0].meta.title == "Settlement for the house of Dana Q. at (address removed) approved"


def test_a_school_boards_title_gives_no_name_at_all(monkeypatch) -> None:
    """#5551: the meeting's body says school. The name is made up."""

    async def loaded() -> None:
        return None

    monkeypatch.setattr(money_flow, "ensure_officials", loaded)
    lens = _lens([
        _row(decision_id="d1", amount=100.0, outcome="Approved", title="Settlement with Dana Quillfeather",
             body="Board of Education")
    ])
    assert lens.links[0].meta.title == "Settlement with [name]"


def test_the_query_reads_what_the_filter_needs() -> None:
    for part in ("d.decision_statement", "d.jurisdiction_type", "m.body_name", "state_code", "jurisdiction_name"):
        assert part in money_flow._SPENDING_SQL, part
