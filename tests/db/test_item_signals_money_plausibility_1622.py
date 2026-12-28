"""#1622: money lens plausibility gate on int_civic__item_signals -> item_interestingness.

Renders and executes the real dbt SQL and macros:
- ``dbt_project/macros/interestingness.sql``
- ``dbt_project/models/intermediate/int_civic__item_signals.sql``
- ``dbt_project/models/intermediate/int_civic__item_signal_norms.sql``
- ``dbt_project/models/marts/item_interestingness.sql``
- ``dbt_project/tests/assert_item_interestingness_money_plausible.sql``
against throwaway TEMP tables on ``seeded_db``, covering all 9 ``$1B+`` failure
patterns from #1622, per-unit rate titles, non-monetary units, and verifying
that the singular dbt test flags injected violations.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MACRO_SQL = REPO_ROOT / "dbt_project/macros/interestingness.sql"
SIGNALS_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_civic__item_signals.sql"
NORMS_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_civic__item_signal_norms.sql"
MART_SQL = REPO_ROOT / "dbt_project/models/marts/item_interestingness.sql"
TEST_SQL = REPO_ROOT / "dbt_project/tests/assert_item_interestingness_money_plausible.sql"


# #2091: (event_decision_id, analysis_id, jurisdiction, state, headline, decision_statement) of the six
# decisions found in the audit, the amount stored for each (100x), and the figure their own text states.
CENTS_2091 = [
    ("d15_federal_way_cdbg", 15, "Federal Way", "WA",
     "CDBG-CV Funds Allocated for Festival Street Conversion Equipment",
     "Allocated $258,559.25 in CDBG-CV funds for festival street conversion equipment."),
    ("d16_platteville_street", 16, "Platteville city", "WI",
     "Street Maintenance Contract Awarded",
     "Awarded the street maintenance contract for $103,263.05."),
    ("d17_winfield_pickleball", 17, "Winfield", "AL",
     "Pickleball Court Fencing Approved",
     "Approved pickleball court fencing at a cost of $21,725.04."),
    ("d18_lauderdale_coliseum", 18, "Lauderdale County", "AL",
     "Coliseum Floor Repair Change Order Approved",
     "Approved a $12,798.40 change order for the coliseum floor repair."),
    ("d19_quincy_sewer", 19, "Quincy", "MA",
     "FY27 Sewer Rates Approved at $732.19 per unit",
     "Approved FY27 sewer rates."),
    ("d20_vader_insurance", 20, "Vader city", "WA",
     "Approve Special Event Insurance for Mayday Festival",
     "Approved special event insurance of $460.35 for the Mayday Festival."),
]
CENTS_2091_STORED = [25_855_925, 10_326_305, 2_172_504, 1_279_840, 73_219, 46_035]
CENTS_2091_EXPECTED = [Decimal(v) for v in ("258559.25", "103263.05", "21725.04", "12798.40", "732.19", "460.35")]


def _render(path: Path) -> str:
    env = jinja2.Environment()
    ctx = {
        "config": lambda **_kwargs: "",
        "ref": lambda name: f"tmp_{name}",
        "var": lambda _name, default=None: default,
        "normalize_jurisdiction_label_for_match": lambda col: f"lower(trim(coalesce({col}, '')))",
        "state_code_to_name": lambda col: col,
        "execute": False,
    }
    macro_mod = env.from_string(MACRO_SQL.read_text(encoding="utf-8")).make_module(ctx)
    ctx["civic_component_weights"] = macro_mod.civic_component_weights
    ctx["civic_outcome_polarity"] = macro_mod.civic_outcome_polarity
    ctx["civic_max_stated_dollar"] = macro_mod.civic_max_stated_dollar
    ctx["civic_is_plausible_billion_decision"] = macro_mod.civic_is_plausible_billion_decision
    ctx["civic_cents_inflated_amount"] = macro_mod.civic_cents_inflated_amount
    return env.from_string(path.read_text(encoding="utf-8")).render(**ctx)


@pytest.mark.db
def test_money_plausibility_gate_and_dbt_test(seeded_db: str) -> None:
    """All 9 #1622 $1B+ cases resolve honestly and assert_item_interestingness_money_plausible passes & catches bad rows."""
    signals_sql = _render(SIGNALS_SQL)
    norms_sql = _render(NORMS_SQL)
    mart_sql = _render(MART_SQL)
    plausibility_test_sql = _render(TEST_SQL)

    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_event_decision (
                    event_decision_id text,
                    decision_id text,
                    analysis_id integer,
                    jurisdiction_name text,
                    state_code text,
                    city text,
                    subject_id text,
                    headline text,
                    decision_statement text,
                    primary_theme text,
                    outcome text,
                    vote_tally jsonb,
                    competing_views jsonb,
                    financial_item_refs jsonb,
                    source_ai_model text,
                    extracted_at timestamptz
                );
                CREATE TEMP TABLE tmp_event_meeting (
                    event_meeting_id integer,
                    meeting_date text,
                    event_date text,
                    body_name text
                );
                CREATE TEMP TABLE tmp_jurisdictions (
                    state_code text,
                    name text,
                    jurisdiction_id text,
                    population integer,
                    latitude double precision,
                    longitude double precision
                );
                CREATE TEMP TABLE tmp_policy_theme_cofog (
                    primary_theme text,
                    cofog_code text
                );
                CREATE TEMP TABLE tmp_bronze_public_participation_from_ai (
                    source_event_id integer,
                    speaker_id text,
                    timestamp_start_seconds double precision,
                    timestamp_end_seconds double precision
                );
                CREATE TEMP TABLE tmp_event_financial_item (
                    analysis_id integer,
                    financial_item_id text,
                    amount numeric,
                    amount_type text,
                    event_description text
                );
                CREATE TEMP TABLE tmp_event_decision_place (
                    event_decision_id text,
                    place_id text,
                    is_primary boolean
                );
                CREATE TEMP TABLE tmp_event_place_geocoded (
                    analysis_id integer,
                    place_id text,
                    latitude double precision,
                    longitude double precision
                );
                CREATE TEMP TABLE tmp_interestingness_weights (
                    component text,
                    weight double precision
                );
                INSERT INTO tmp_interestingness_weights VALUES
                    ('conflict', 0.25), ('money', 0.25), ('novelty', 0.15),
                    ('engagement', 0.15), ('surprise', 0.10), ('urgency', 0.05), ('buried', 0.05);
                """
            )

            decisions = [
                # 1. Statewide opioid settlement opt-in ($20B) -> NULL
                ("d1_opioid", 1, None, "PA", "Opioid Settlement Opt-In Approved",
                 "The council voted to opt into the state-wide opioid settlement class action litigation.",
                 '["FIN003"]'),
                # 2. Proposed $1.3B budget with $10.3B state school fund -> $1.3B
                ("d2_budget_13b", 2, None, "OR", "Review of Proposed 2023-2024 Budget",
                 "The Budget Committee reviewed the proposed $1.3 billion budget for the 2023-2024 fiscal year.",
                 '["FIN002", "FIN001", "FIN006", "FIN007"]'),
                # 3. Stillwater $79,200 advocacy contract with $4.8B FEMA BRIC -> $79,200
                ("d3_stillwater", 3, "Stillwater", "OK",
                 "Stillwater Utilities Authority Extends Federal Advocacy Contract for $79,200",
                 "Approved extension agreement in the amount of $79,200.",
                 '["FIN004", "FIN002", "FIN001"]'),
                # 4. Emergency Services JPA Budget ($3.388B uncorroborated in text) -> NULL
                ("d4_jpa_3b", 4, None, "CA", "Discussion on Emergency Services JPA Budget and Reserve Use",
                 "The committee reviewed the proposed budget for the Emergency Services JPA.",
                 '["FIN001", "FIN003"]'),
                # 5. Federal Way hazard pay ($1.8B corporate cash on hand) -> NULL
                ("d5_hazard", 5, None, None, "Federal Way City Council deliberates on hazard pay ordinance",
                 "Considering hazard pay ordinance for grocery workers.",
                 '["FIN006", "FIN007"]'),
                # 6. Gateway Program Update ($1.5B uncorroborated regional update) -> NULL
                ("d6_gateway", 6, None, None, "Gateway Program Update and Funding Discussion",
                 "Council received an update on the Gateway Program in the Puget Sound region.",
                 '["FIN001", "FIN004"]'),
                # 7. Douglas County $2.7M contract ($1.3B Economic Impact, $3.8M unrelated park, $2.7M contract) -> $2.7M
                ("d7_douglas_contract", 7, "Douglas County", "CO",
                 "Douglas County approves $2.7M contract for Zebulon Sports Complex design",
                 "Approved public contract in the amount of $2,700,000.",
                 '["FIN019", "FIN007", "FIN011", "FIN001"]'),
                # 8. Douglas County COPs ($1.3B Economic Impact, $193M Economic Activity, $100M Financing) -> $100M
                ("d8_douglas_cops", 8, "Douglas County", "CO",
                 "Douglas County adopts resolution to reimburse Zebulon project costs from future COPs issuance",
                 "Adopted reimbursement resolution for future COPs issuance.",
                 '["FIN019", "FIN021", "FIN014"]'),
                # 9. Florence 1% sales tax ($1B hyperbole, $9M annual revenue) -> $9M
                ("d9_florence_tax", 9, "Lauderdale County", "AL",
                 "Florence City Council approves 1% sales tax increase for public safety",
                 "Adopted ordinance to increase sales tax by 1%.",
                 '["FIN011", "FIN007"]'),
                # 10. Title states $79,200, only $4.8B attached (no matching item) -> NULL (never fabricated)
                ("d10_no_match", 10, "Stillwater", "OK",
                 "Stillwater approves $79,200 advocacy contract",
                 "Approved advocacy contract.",
                 '["FIN004"]'),
                # 11. Per-unit rate in title ($150,000 per unit) must NOT suppress $92M housing program
                ("d11_rate_title", 11, "Bellevue", "WA",
                 "Fee-in-lieu for affordable housing: $150,000 per unit adopted",
                 "Adopted fee-in-lieu program.",
                 '["FIN001"]'),
                # 12. Non-monetary amount_type (FTE / percentage) -> NULL (never $2)
                ("d12_fte_only", 12, None, "MA",
                 "Add 2 FTE staff for IEP process",
                 "Added two positions.",
                 '["FIN001", "FIN002"]'),
                # 13. Space before single-letter hyphenated code ("$500 K-12", "$500 B-1") must NOT scale as K/B
                ("d13_k12_code", 13, "Tuscaloosa", "AL",
                 "Approves $500 K-12 supply stipend",
                 "Approved $500 stipend for K-12 classrooms.",
                 '["FIN001", "FIN002"]'),
                # 14. Single-$ range ("$100-200 million") parses upper bound ($200M), NOT bare $100
                ("d14_range_million", 14, "Douglas County", "CO",
                 "Approves $100-200 million regional water bond",
                 "Approved $100-200 million bond package.",
                 '["FIN001"]'),
            ]
            # #2091: the six decisions whose cents lost their decimal point upstream (amount stored 100x the
            # "$x.cc" figure in their own text). The guard serves the stated figure.
            decisions += [
                (eid, aid, jur, st, hl, stmt, '["FIN001"]')
                for eid, aid, jur, st, hl, stmt in CENTS_2091
            ]
            for eid, aid, jur, st, hl, stmt, refs in decisions:
                cur.execute(
                    """
                    INSERT INTO tmp_event_decision VALUES (
                        %s, %s, %s, %s, %s, NULL, %s, %s, %s, 'Finance', 'Approved',
                        '{}'::jsonb, '{}'::jsonb, %s::jsonb, 'test', '2026-12-01T00:00:00Z'
                    )
                    """,
                    (eid, eid, aid, jur, st, eid, hl, stmt, refs),
                )
                cur.execute("INSERT INTO tmp_event_meeting VALUES (%s, '2026-12-01', '2026-12-01', 'Council')", (aid,))

            fin_items = [
                (1, "FIN003", 20_000_000_000, "settlement amount", "Opioid settlement funds"),
                (2, "FIN002", 10_300_000_000, "dollars", "Current Service Level Budget"),
                (2, "FIN001", 9_900_000_000, "dollars", "State School Fund Assumption"),
                (2, "FIN006", 1_300_000_000, "dollars", "Proposed Budget (All Funds)"),
                (2, "FIN007", 605_300_000, "dollars", "General Fund"),
                (3, "FIN004", 4_800_000_000, "Fund Balance", "Funds in FEMA BRIC account"),
                (3, "FIN002", 30_000_000, "Authorization", "Federal WRDA authorization"),
                (3, "FIN001", 79_200, "Contract Amount", "Extension agreement with MMO Partners"),
                (4, "FIN001", 3_388_340_000, "annual_budget", "Emergency Services JPA 23-24 Budget"),
                (4, "FIN003", 410_000, "reserve_allocation", "Use of Reserves"),
                (5, "FIN006", 1_800_000_000, "dollars", "Albertsons cash on hand"),
                (5, "FIN007", 4_400_000, "dollars", "Federal Way aid to retailers"),
                (6, "FIN001", 1_500_000_000, "dollars", "Gateway Program funding"),
                (6, "FIN004", 74_000_000, "dollars", "Local contributions"),
                (7, "FIN019", 1_300_000_000, "Economic Impact", "Projected total economic impact"),
                (7, "FIN007", 65_000_000, "Guaranteed Maximum Price", "Zebulon construction"),
                (7, "FIN011", 3_800_000, "Investment", "McCanta Park trailhead"),
                (7, "FIN001", 2_700_000, "Contract Amount", "KT Development Phase 1 design"),
                (8, "FIN019", 1_300_000_000, "Economic Impact", "Projected total economic impact"),
                (8, "FIN021", 193_000_000, "Economic Activity", "Projected annual economic activity"),
                (8, "FIN014", 100_000_000, "Financing", "Proposed COPs issuance"),
                (9, "FIN011", 1_000_000_000, "expenditure", "Money spent on Indian Mound Museum (criticized, likely hyperbole)"),
                (9, "FIN007", 9_000_000, "annual_revenue", "Estimated annual revenue from 1% sales tax"),
                (10, "FIN004", 4_800_000_000, "Fund Balance", "Funds in FEMA BRIC account"),
                (11, "FIN001", 92_000_000, "dollars", "Projected affordable housing fund program"),
                (12, "FIN001", 2, "FTE", "Two full-time positions"),
                (12, "FIN002", 5, "percentage", "5% adjustment"),
                (13, "FIN001", 500, "stipend", "K-12 classroom supply stipend"),
                (13, "FIN002", 500_000, "grant", "Unrelated district grant"),
                (14, "FIN001", 200_000_000, "bond_issuance", "Regional water bond package"),
            ]
            fin_items += [
                (aid, "FIN001", inflated, "dollars", "Amount with cents parsed without its decimal point")
                for (_eid, aid, *_rest), inflated in zip(CENTS_2091, CENTS_2091_STORED)
            ]
            for aid, fid, amt, atype, desc in fin_items:
                cur.execute(
                    "INSERT INTO tmp_event_financial_item VALUES (%s, %s, %s, %s, %s)",
                    (aid, fid, amt, atype, desc),
                )

            # #3472: the decision's government comes from int_civic__decision_place (tested in
            # test_decision_place_3472.py); money doesn't depend on it, so pass the state through.
            cur.execute(
                """
                CREATE TEMP TABLE tmp_int_civic__decision_place AS
                SELECT event_decision_id, NULL::text AS jurisdiction_id, NULL::text AS jurisdiction_source,
                       state_code
                FROM tmp_event_decision
                """
            )
            cur.execute(f"CREATE TEMP TABLE tmp_int_civic__item_signals AS {signals_sql}")
            cur.execute(f"CREATE TEMP TABLE tmp_int_civic__item_signal_norms AS {norms_sql}")
            cur.execute(f"CREATE TEMP TABLE tmp_item_interestingness AS {mart_sql}")

            cur.execute("SELECT event_decision_id, net_dollar_impact, money FROM tmp_item_interestingness")
            got = {eid: (impact, money) for eid, impact, money in cur.fetchall()}

            assert got["d1_opioid"] == (None, 0.0)
            assert got["d2_budget_13b"][0] == Decimal(1300000000)
            assert got["d3_stillwater"][0] == Decimal(79200)
            assert got["d4_jpa_3b"] == (None, 0.0)
            assert got["d5_hazard"] == (None, 0.0)
            assert got["d6_gateway"] == (None, 0.0)
            assert got["d7_douglas_contract"][0] == Decimal(2700000)
            assert got["d8_douglas_cops"][0] == Decimal(100000000)
            assert got["d9_florence_tax"][0] == Decimal(9000000)
            assert got["d10_no_match"] == (None, 0.0)
            assert got["d11_rate_title"][0] == Decimal(92000000)
            assert got["d12_fte_only"] == (None, 0.0)
            # $500 K-12 parses as $500 (not $500K), so the unrelated $500K grant (>10x) drops to $500.
            assert got["d13_k12_code"][0] == Decimal(500)
            # $100-200 million parses as $200M (not $100), so the real $200M bond survives.
            assert got["d14_range_million"][0] == Decimal(200000000)

            for (eid, *_rest), expected in zip(CENTS_2091, CENTS_2091_EXPECTED):
                assert got[eid][0] == expected, eid

            # Real dbt singular test passes cleanly (0 failing rows) on the gated output.
            cur.execute(plausibility_test_sql)
            assert cur.fetchall() == []

            # Injecting three implausible rows proves the dbt test flags all three rules.
            cur.execute(
                """
                UPDATE tmp_item_interestingness
                SET net_dollar_impact = 4800000000
                WHERE event_decision_id = 'd3_stillwater';
                UPDATE tmp_item_interestingness
                SET net_dollar_impact = 10300000000
                WHERE event_decision_id = 'd2_budget_13b';
                UPDATE tmp_item_interestingness
                SET net_dollar_impact = 20000000000
                WHERE event_decision_id = 'd1_opioid';
                UPDATE tmp_item_interestingness
                SET net_dollar_impact = 25855925
                WHERE event_decision_id = 'd15_federal_way_cdbg';
                """
            )
            cur.execute(plausibility_test_sql)
            failures = {row[0]: row[-1] for row in cur.fetchall()}
            assert failures == {
                "d3_stillwater": "exceeds_10x_title_amount",
                "d2_budget_13b": "exceeds_2x_summary_billion_amount",
                "d1_opioid": "implausible_billion_plus",
                "d15_federal_way_cdbg": "exactly_100x_stated_cents_amount",
            }
    finally:
        conn.close()
