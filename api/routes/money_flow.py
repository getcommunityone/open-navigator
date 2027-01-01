"""
"Follow the money" flow endpoint — GET /api/money-flow.

Returns Sankey-flow data for three lenses, ALL traced to the warehouse (no
fabricated numbers, per CLAUDE.md):
  - spending : approved public-money decisions only (#4217; denied / private /
               duplicate subjects left out), jurisdiction -> decision.
  - grants   : real 990 Schedule I grant flows (public.grant), grantor -> grantee.
  - economy  : a real decomposition of nonprofit sector revenue into its 990
               components (contributions / program-service / other) — an honest
               breakdown of one real total, NOT invented funder->grantee edges.

WIRE-FORMAT: every displayed number is a STRING (head_amount / value_label). The
link `value` stays NUMERIC because the Sankey layout needs it to size links — it
is a chart magnitude, not a bare number rendered to the user.
"""
from __future__ import annotations

import asyncio
import re
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from core_lib.privacy import is_school_board

from api.place_scope import (
    COUNTY_OF_SQL,
    clean_place_id,
    place_by_id,
    shares_city_name,
)
from api.privacy_redaction import ensure_officials, redact_headline
from api.routes.local_finance import (
    _CITY_SQL,
    _COUNTY_SQL,
    _FINANCE_COLS,
    _SCHOOL_SQL,
    _STATE_SQL,
    _fetch_categories,
    _strip_county,
)
from api.routes.search_postgres import get_db_pool, normalize_state_input

router = APIRouter(prefix="/api/money-flow", tags=["money-flow"])
tracer = trace.get_tracer(__name__)

_ACCENT = {"spending": "#ea580c", "grants": "#0d9488", "economy": "#7c3aed"}

# Relations this database doesn't have. Production (Neon) deliberately doesn't carry
# the 990 money graph (`grant`, `nonprofit_sector_revenue`): it's ~5 GB against a
# 512 MB cap (hosting.neon.sync_public_to_neon NON_SERVING;
# web_docs/docs/development/neon-serving-scope.md). A lens whose table is absent
# is unavailable for the life of the process: logged once, then not queried again,
# and shown empty (placeholder), never with stand-in numbers (#284).
_NOT_SERVED: set[str] = set()


async def _fetch_served(conn, relation: str, sql: str, *args: Any) -> list[Any] | None:
    """Rows for ``sql``, or None when ``relation`` isn't in this database."""
    if relation in _NOT_SERVED:
        return None
    try:
        return await conn.fetch(sql, *args)
    except asyncpg.exceptions.UndefinedTableError:
        _NOT_SERVED.add(relation)
        logger.info(
            "money-flow: relation {!r} isn't in this database (not served in this deployment); "
            "its lens shows as unavailable",
            relation,
        )
        return None


def money_fmt(value: Any) -> str:
    """Compact dollar string: $3.5B / $1.2M / $4.5K / $850. Plain string (wire rule)."""
    if value is None:
        return "$0"
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return "$0"
    sign = "-" if amount < 0 else ""
    mag = abs(amount)
    if mag >= 1_000_000_000_000:
        return f"{sign}${mag / 1_000_000_000_000:.1f}T"
    if mag >= 1_000_000_000:
        return f"{sign}${mag / 1_000_000_000:.1f}B"
    if mag >= 1_000_000:
        return f"{sign}${mag / 1_000_000:.1f}M"
    if mag >= 1_000:
        return f"{sign}${mag / 1_000:.1f}K"
    return f"{sign}${mag:.0f}"


def _trunc(text: str, n: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else text[: n - 1] + "…"


# Wire `window` string (shared with /api/lenses) -> interval days. 'auto'/'all'/
# unknown -> None (no date filter). Used to make the homepage WHEN selector
# actually scope the spending lens instead of being decorative.
_WINDOW_DAYS = {"month": 31, "quarter": 92, "year": 366, "fiveyear": 1830}


def _window_days(window: Optional[str]) -> Optional[int]:
    if not window:
        return None
    return _WINDOW_DAYS.get(window.strip().lower())


def _like(q: Optional[str]) -> Optional[str]:
    """A trimmed `%q%` ILIKE pattern, or None when there's no usable query."""
    q = (q or "").strip()
    return f"%{q}%" if q else None


# ---------------------------------------------------------------------------
# Response models
# ---------------------------------------------------------------------------
class FlowMeta(BaseModel):
    title: str
    subtitle: Optional[str] = None
    url: Optional[str] = None
    source_label: Optional[str] = None


class FlowNode(BaseModel):
    name: str
    # Per-node drill-down target. Set on BOTH source and target nodes so either
    # side of the Sankey is clickable (a grantor node drills to that grantor's
    # grants just as a grantee node drills to the grantee's). None = not clickable.
    url: Optional[str] = None
    # The node's own total, when more than one link feeds it (#4204): a category several governments pay for. None = the
    # one feeding link's label is the total.
    value_label: Optional[str] = None


class FlowLink(BaseModel):
    source: int
    target: int
    value: float  # numeric magnitude for the Sankey layout (not a user-facing bare number)
    value_label: str
    meta: FlowMeta


class FlowLens(BaseModel):
    accent: str
    head_amount: str = "—"
    head_label: str = ""
    # Aggregate drill-down for the headline figure (e.g. the full decisions /
    # grants / nonprofit list behind the summed total). None = not clickable.
    head_url: Optional[str] = None
    count_label: str = ""
    # How the headline figure was worked out, in plain sentences, for the ⓘ beside it (#4485). None = no ⓘ.
    how_calculated: Optional[str] = None
    nodes: List[FlowNode] = []
    links: List[FlowLink] = []
    placeholder: bool = True


class MoneyFlowResponse(BaseModel):
    location_label: str
    lenses: Dict[str, FlowLens]


# ---------------------------------------------------------------------------
# Per-lens builders (each defensive: failure -> placeholder, never a 500)
# ---------------------------------------------------------------------------
# Public-spending lens (#4217): only approved public money, never denied /
# withdrawn / presented / discussed, never a developer's private project cost,
# and at most one row per subject_key so a funding agreement and a bond for the
# same road are not added together.
#
# Outcome polarity mirrors dbt `civic_outcome_polarity` = 1 (interestingness.sql).
# Public-money EXISTS mirrors the amount_type vocabulary in prompts/policy_analysis.md
# and drops Estimate/Bid plus developer/private/applicant funding sources.

_OUTCOME_APPROVED_RE = (
    r"(approv|adopt|pass|authoriz|award|grant|ratif|confirm|accept)"
)
_OUTCOME_NOT_RECOMMEND_RE = r"recommend"
# #4485: a negated or refused approval is not an approval ("disapproved", "not accepted", "failed to pass").
_OUTCOME_NEGATED_RE = (
    r"(disapprov|unapprov|\bnot\s+(be\s+|been\s+)?(approv|adopt|pass|accept|authoriz|award|ratif|confirm)|n't\s+(approv|adopt|pass|accept)|"
    r"\bno\s+(formal\s+)?(action|vote)|den(y|ied)|reject|fail|defeat|\btable|defer|withdr[ae]w|postpon|veto)"
)
# amount_type values that are government money going out (not a private bid/estimate). #4485: revenue coming in
# (fee, fine, tax, levy) is not spending, so it is left out.
_PUBLIC_AMOUNT_TYPE_RE = (
    r"(appropriat|expenditure|contract|grant|loan|bond|"
    r"reimburs|budget|capital|personnel)"
)
# #4485: "capital investment" and "investment value" are a company's own money in a tax abatement, and an assessed
# value or revenue is not money spent, so these amount types are left out even when "capital" or "budget" matches.
_NOT_SPENDING_AMOUNT_TYPE_RE = r"(investment|abatement|incentive|valuation|value|revenue|savings|request|application|estimat|projected|potential)"
# An item described as a proposal, a scenario, an estimate or a request, or one the reading itself calls hyperbole, is
# not money the decision approved.
_NOT_APPROVED_ITEM_RE = (
    r"(propos|scenario|estimat|projected|potential|request|application|hyperbole|criticiz|savings|shortfall|if approved)"
)
# Postgres POSIX regex (not Python): plain alternation; "private" also catches
# "privately funded" / "private party", which is what we want to leave out.
_PRIVATE_FUNDING_RE = r"(developer|private|applicant|property owner|owner.?funded)"


def outcome_is_approved(outcome: Any) -> bool:
    """True when the decision's outcome is an approval (dbt civic_outcome_polarity = 1)."""
    text = (str(outcome) if outcome is not None else "").strip().lower()
    if not text:
        return False
    if re.search(_OUTCOME_NOT_RECOMMEND_RE, text) or re.search(_OUTCOME_NEGATED_RE, text):
        return False
    return bool(re.search(_OUTCOME_APPROVED_RE, text))


def dedupe_spending_by_subject(rows: list[Any]) -> list[Any]:
    """Keep the largest public amount per subject_key (or per decision when no key)."""
    best: dict[str, Any] = {}
    order: list[str] = []
    for r in rows:
        key = (str(r["subject_key"]).strip() if r.get("subject_key") else "") or str(
            r["event_decision_id"]
        )
        amount = abs(float(r["public_spend_amount"] or 0))
        if key not in best:
            best[key] = r
            order.append(key)
        elif amount > abs(float(best[key]["public_spend_amount"] or 0)):
            best[key] = r
    return [best[k] for k in order]


# Decision-grain spending. The text filter ($3) and date window ($4) are NULL-able
# so the default homepage view (no query, 'auto'/'all' window) keeps the original
# "top N biggest decisions" behaviour; a search query or a WHEN selection narrows it.
# LIMIT is an over-fetch so Python can drop non-approved / private rows and dedupe
# subjects without under-filling the Sankey.
# #4485: the amount shown is the largest of the decision's own public money items (government money going out, not
# developer or private funding), never the decision-level net_dollar_impact, which can mix in a private project's cost.
# The largest item, not the sum, so an appropriation and the contract it pays for are not added together.
_SPENDING_SQL = f"""
    WITH cand AS (
        SELECT event_decision_id, title, net_dollar_impact, outcome, occurred_at,
               votes_yes, votes_no, total_votes, jurisdiction_id, subject_key, state_code, jurisdiction_name
        FROM item_interestingness
        WHERE net_dollar_impact IS NOT NULL AND net_dollar_impact <> 0
          AND ($1::text IS NULL OR state_code = $1)
          AND ($2::text IS NULL OR jurisdiction_name ILIKE $2)
          AND ($3::text IS NULL OR title ILIKE $3)
          AND ($4::int  IS NULL OR (occurred_at IS NOT NULL
                                    AND occurred_at >= (now() - make_interval(days => $4))))
          AND ($6::text IS NULL OR jurisdiction_id = $6)
        ORDER BY abs(net_dollar_impact) DESC
        LIMIT $5
    ),
    pub AS (
        -- Only the candidates' own items are looked up, in one join (#4485).
        -- The decision's sentence is read only for the privacy filter, never served (#5551).
        SELECT c.event_decision_id, max(f.amount) AS public_spend_amount, max(d.decision_statement) AS decision_statement,
               max(d.jurisdiction_type) AS jurisdiction_type, max(d.c1_event_id) AS c1_event_id
        FROM cand c
        JOIN event_decision d ON d.event_decision_id = c.event_decision_id
        CROSS JOIN LATERAL jsonb_array_elements_text(
            CASE WHEN jsonb_typeof(d.financial_item_refs) = 'array'
                 THEN d.financial_item_refs ELSE '[]'::jsonb END
        ) AS refs(fin_ref)
        JOIN event_financial_item f
          ON f.analysis_id = d.analysis_id
         AND f.financial_item_id = refs.fin_ref
         AND f.c1_event_id = d.c1_event_id
        WHERE f.amount IS NOT NULL AND f.amount > 0
          AND lower(trim(coalesce(f.amount_type, ''))) ~ '{_PUBLIC_AMOUNT_TYPE_RE}'
          AND lower(trim(coalesce(f.amount_type, ''))) !~ '{_NOT_SPENDING_AMOUNT_TYPE_RE}'
          AND lower(coalesce(f.funding_source, '')) !~ '{_PRIVATE_FUNDING_RE}'
          AND lower(coalesce(f.event_description, '')) !~ '{_NOT_APPROVED_ITEM_RE}'
        GROUP BY c.event_decision_id
    )
    SELECT cand.*, pub.public_spend_amount, pub.decision_statement, pub.jurisdiction_type,
           (SELECT m.body_name FROM event_meeting m WHERE m.c1_event_id = pub.c1_event_id LIMIT 1) AS body_name
    FROM cand LEFT JOIN pub ON pub.event_decision_id = cand.event_decision_id
    ORDER BY abs(cand.net_dollar_impact) DESC
"""


#: The ⓘ beside the spending headline (#4485): what is added up, and what is left out.
SPENDING_HOW_CALCULATED = (
    "This adds up the {n} largest approved decisions in meeting records we have read, one per subject. "
    "Each decision counts only its largest item of government money going out (an appropriation, contract, grant, loan, "
    "bond, budget or capital item), as read from the meeting. "
    "Developer and other private money, a company's own investment in a tax break, fees, fines and taxes coming in, "
    "items described as proposals, scenarios, estimates or requests, "
    "and decisions that were denied, withdrawn, tabled or only discussed are left out. "
    "It is not the government's whole budget, and amounts come from AI reading of meetings, so check the decision "
    "before quoting it."
)


async def _spending(
    conn,
    *,
    state_code: Optional[str],
    city: Optional[str],
    scope_label: str,
    q: Optional[str] = None,
    window: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
) -> FlowLens:
    lens = FlowLens(accent=_ACCENT["spending"])
    q_like = _like(q)
    # #4204: one government is matched by its id, never by part of its name.
    city_like = f"%{city}%" if city and not jurisdiction_id else None
    limit = 10 if q_like else 6
    # Over-fetch so approved/public filters and subject dedupe still fill the lens (#4217).
    fetch_limit = max(limit * 20, 120)
    days = _window_days(window)
    try:
        rows = await conn.fetch(
            _SPENDING_SQL, state_code, city_like, q_like, days, fetch_limit, jurisdiction_id
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("money-flow spending failed: {}", exc)
        return lens

    # #4217/#4485: approved outcomes only, counted only for their own public money items, one row per subject.
    kept: List[Any] = []
    for r in rows:
        if not outcome_is_approved(r["outcome"]):
            continue
        if not r["public_spend_amount"] or float(r["public_spend_amount"]) <= 0:
            continue
        kept.append(r)
    kept = dedupe_spending_by_subject(kept)

    # A uniform item shape so decisions and contracts can be ranked together by
    # dollar magnitude before the Sankey is built.
    # A decision's title is filtered as on its own page (#5551), before it is cut to fit the chart.
    await ensure_officials()
    items: List[Dict[str, Any]] = []
    juris_ids = {r["jurisdiction_id"] for r in kept if r["jurisdiction_id"]}
    for r in kept:
        sub_parts = []
        if r["outcome"]:
            sub_parts.append(r["outcome"])
        if r["occurred_at"]:
            sub_parts.append(r["occurred_at"].isoformat())
        if (r["total_votes"] or 0) > 0:
            sub_parts.append(f"{r['votes_yes']}–{r['votes_no']}")
        items.append({
            "amount": abs(float(r["public_spend_amount"])),
            "title": redact_headline(
                r["title"], r["decision_statement"], r["state_code"], r["jurisdiction_name"],
                is_school_board(r["jurisdiction_name"], r["jurisdiction_type"], r["body_name"]),
            ) or "Untitled decision",
            "subtitle": " · ".join(sub_parts) or None,
            "url": f"/decisions/{r['event_decision_id']}",
            "source_label": "decision",
        })

    if not items:
        return lens
    items.sort(key=lambda it: it["amount"], reverse=True)
    items = items[:limit]

    src = scope_label or "Local government"
    # Source node drill-down: when every (decision) spending row sits in a SINGLE
    # jurisdiction (a city-scoped view like "Tuscaloosa, AL"), drill into that
    # jurisdiction's own page rather than the broad geocoded decisions map.
    if len(juris_ids) == 1:
        src_url = f"/jurisdiction/{quote(str(next(iter(juris_ids))))}/meetings"
    elif state_code:
        src_url = f"/decisions-map?state={quote(state_code)}"
    else:
        src_url = "/decisions-map"
    nodes = [FlowNode(name=_trunc(src, 24), url=src_url)]
    links: List[FlowLink] = []
    total = 0.0
    for it in items:
        total += it["amount"]
        nodes.append(FlowNode(name=_trunc(it["title"], 40), url=it["url"]))
        links.append(FlowLink(
            source=0, target=len(nodes) - 1, value=it["amount"], value_label=money_fmt(it["amount"]),
            meta=FlowMeta(
                title=it["title"], subtitle=it["subtitle"], url=it["url"],
                source_label=it["source_label"],
            ),
        ))
    lens.nodes, lens.links, lens.placeholder = nodes, links, False
    lens.head_amount = money_fmt(total)
    # #4217/#4485: the total is approved public money only (denied / private / duplicate subjects / revenue left out).
    lens.head_label = "in approved public spending decisions"
    lens.head_url = f"/decisions-map?state={quote(state_code)}" if state_code else "/decisions-map"
    lens.count_label = f"{len(links)} decision" + ("" if len(links) == 1 else "s")
    lens.how_calculated = SPENDING_HOW_CALCULATED.format(n=len(links))
    return lens


_GRANTS_SQL = """
    SELECT grant_id, grantor_name, grantee_name, amount, purpose, tax_year
    FROM "grant"
    WHERE amount IS NOT NULL AND amount > 0
      AND grantor_name IS NOT NULL AND grantee_name IS NOT NULL
      AND ($1::text IS NULL OR grantor_state_code = $1 OR grantee_state_code = $1)
      AND ($2::text IS NULL OR grantor_name ILIKE $2 OR grantee_name ILIKE $2
           OR purpose ILIKE $2)
    -- NULLS LAST matches the grant mart's amount index (amount DESC NULLS LAST); plain DESC means NULLS FIRST
    -- in Postgres, which forced a seq scan + sort of all ~6M rows (4.5 s). Amounts are non-null here anyway.
    ORDER BY amount DESC NULLS LAST
    LIMIT 6
"""


async def _grants(conn, *, state_code: Optional[str], q: Optional[str] = None) -> FlowLens:
    lens = FlowLens(accent=_ACCENT["grants"])
    try:
        rows = await _fetch_served(conn, "grant", _GRANTS_SQL, state_code, _like(q))
    except Exception as exc:  # noqa: BLE001
        logger.warning("money-flow grants failed: {}", exc)
        return lens
    if rows is None:
        return lens
    if not rows:
        return lens
    idx: Dict[str, int] = {}
    nodes: List[FlowNode] = []

    def node_for(name: str) -> int:
        key = name.strip()
        if key not in idx:
            idx[key] = len(nodes)
            # url is filled in after the loop — it points at this org's largest grant.
            nodes.append(FlowNode(name=_trunc(key, 28)))
        return idx[key]

    links: List[FlowLink] = []
    total = 0.0
    # Largest grant touching each node, so clicking an org label lands on that
    # org's most significant grant detail (there is no standalone org page).
    node_top: Dict[int, tuple] = {}
    for r in rows:
        s = node_for(r["grantor_name"])
        t = node_for(r["grantee_name"])
        amt = float(r["amount"])
        total += amt
        gid = r["grant_id"]
        sub = " · ".join(
            p for p in [(r["purpose"] or "").strip(), f"FY{r['tax_year']}" if r["tax_year"] else ""] if p
        )
        # Each flow IS one real grant row — drill straight to its grant detail
        # page (/grants/{id}), not a generic search.
        url = f"/grants/{gid}" if gid else "/search?types=grants"
        links.append(FlowLink(
            source=s, target=t, value=amt, value_label=money_fmt(amt),
            meta=FlowMeta(title=r["grantee_name"], subtitle=sub or None,
                          url=url, source_label="990 Schedule I"),
        ))
        for n in (s, t):
            if gid and (n not in node_top or amt > node_top[n][0]):
                node_top[n] = (amt, gid)
    # Point each org node at its biggest grant's detail page.
    for n, (_amt, gid) in node_top.items():
        nodes[n].url = f"/grants/{gid}"
    lens.nodes, lens.links, lens.placeholder = nodes, links, False
    lens.head_amount = money_fmt(total)
    lens.head_label = "in grant flows"
    # Drill down to the full grants list (990 Schedule I flows).
    lens.head_url = "/search?types=grants"
    lens.count_label = f"{len(links)} grants · 990 Schedule I"
    return lens


# Pre-aggregated nonprofit-sector revenue by scope, 1 row per scope_key — built by
# the `nonprofit_sector_revenue` mart so this lens is a PK lookup, NOT a 3.6M-row
# scan of mdm_organization_nonprofit (which has no geo of its own). The mart joins
# the satellite to its master org for state_code/city_norm. scope_key is one of
# 'us' | 'state:AL' | 'city:AL|tuscaloosa' (city_norm lowercased). We fetch the
# candidate keys most-specific-first and use the first non-empty grain (city ->
# state -> us), so a city with no 990 orgs still shows honest state/national
# context instead of an empty lens.
_ECONOMY_SQL = """
    SELECT scope_key, scope, state_code, city_norm,
           COALESCE(contributions, 0)           AS contributions,
           COALESCE(program_service_revenue, 0) AS program,
           COALESCE(total_revenue, 0)           AS total,
           COALESCE(org_count, 0)               AS orgs
    FROM nonprofit_sector_revenue
    WHERE scope_key = ANY($1::text[])
"""


def _economy_scope_keys(state_code: Optional[str], city: Optional[str]) -> List[str]:
    """Candidate scope_keys, most-specific first: city -> state -> us."""
    keys: List[str] = []
    if state_code and city:
        keys.append(f"city:{state_code}|{city.strip().lower()}")
    if state_code:
        keys.append(f"state:{state_code}")
    keys.append("us")
    return keys


async def _economy(
    conn, *, state_code: Optional[str], city: Optional[str], scope_label: str, own_grain_only: bool = False
) -> FlowLens:
    """``own_grain_only`` (a page about one town, #4204) never falls back to the state or the nation."""
    lens = FlowLens(accent=_ACCENT["economy"])
    candidates = _economy_scope_keys(state_code, city)
    if own_grain_only:
        candidates = [k for k in candidates if k.startswith("city:")]
        if not candidates:
            return lens
    try:
        rows = await _fetch_served(conn, "nonprofit_sector_revenue", _ECONOMY_SQL, candidates)
    except Exception as exc:  # noqa: BLE001
        logger.warning("money-flow economy failed: {}", exc)
        return lens
    if rows is None:
        return lens
    by_key = {r["scope_key"]: r for r in rows}
    # First candidate (most specific) with a real, non-zero total.
    row = next((by_key[k] for k in candidates if k in by_key and by_key[k]["total"]), None)
    if row is None:
        return lens
    total = float(row["total"])
    contrib = float(row["contributions"] or 0)
    program = float(row["program"] or 0)
    other = max(total - contrib - program, 0.0)
    nodes = [FlowNode(name="Nonprofit sector", url="/nonprofits")]
    links: List[FlowLink] = []
    for label, val in (("Contributions & grants", contrib), ("Program service revenue", program), ("Other revenue", other)):
        if val <= 0:
            continue
        nodes.append(FlowNode(name=label, url="/nonprofits"))
        pct = round(100.0 * val / total) if total else 0
        links.append(FlowLink(
            source=0, target=len(nodes) - 1, value=val, value_label=money_fmt(val),
            meta=FlowMeta(title=label, subtitle=f"~{pct}% of sector revenue",
                          url="/nonprofits", source_label="990 aggregate"),
        ))
    if not links:
        return lens
    lens.nodes, lens.links, lens.placeholder = nodes, links, False
    lens.head_amount = money_fmt(total)
    # Label by the grain that actually matched (which may differ from what was
    # requested if a city fell back to its state/national context), so the figure
    # never implies a scope it doesn't have.
    matched_scope = row["scope"]
    if matched_scope == "city":
        lens.head_label = f"{scope_label} nonprofit revenue"
        lens.count_label = f"{int(row['orgs']):,} orgs · 990"
    elif matched_scope == "state":
        lens.head_label = f"{row['state_code']} nonprofit revenue"
        lens.count_label = f"{int(row['orgs']):,} orgs · 990"
    else:  # 'us'
        lens.head_label = "U.S. nonprofit sector revenue"
        lens.count_label = f"{int(row['orgs']):,} orgs · 990 · nationwide"
    # Drill down to the nonprofit directory behind this aggregate.
    lens.head_url = "/nonprofits"
    return lens


# ---------------------------------------------------------------------------
# Government-budget lens — the layers of government a resident funds: city +
# county + state + their school district. Each layer is scaled to the resident's
# PER-CAPITA share (direct expenditure / population) so the figures are
# comparable "money on your line" and the huge state budget doesn't visually
# dwarf the city. School districts carry no population in the Census file, so we
# borrow the matching city/county population. All REAL U.S. Census figures.
# Sankey: government layers (left) -> spending categories (right).
# ---------------------------------------------------------------------------
_GOV_ACCENT = "#1a6b6b"


def _whole_dollars(value: float) -> str:
    return f"${round(value):,}"


_OWN_BUDGET_SQL = f"""
    SELECT {_FINANCE_COLS}
    FROM jurisdiction_finance
    WHERE jurisdiction_id = $1 AND gov_type IN ('city', 'county')
    ORDER BY fiscal_year DESC
    LIMIT 1
"""


async def _government(
    conn, *, state_code: Optional[str], city: Optional[str], county: Optional[str], own_place_id: Optional[str] = None
) -> FlowLens:
    """
    ``own_place_id`` (a page about one government, #4204): its budget is matched by id, since the name match would take a
    city's for a town of the same name, and nothing is shown unless that government has its own.
    """
    lens = FlowLens(accent=_GOV_ACCENT)
    if not state_code:
        return lens

    try:
        # The shared local_finance queries take a fiscal year last; None is the newest year on file (#4204).
        own = await conn.fetchrow(_OWN_BUDGET_SQL, own_place_id) if own_place_id else None
        if own_place_id and own is None:
            return lens
        if own and city:
            city_row = own
        else:
            city_row = await conn.fetchrow(_CITY_SQL, state_code, city, None) if city else None
        county_row = own if own and not city else (
            await conn.fetchrow(_COUNTY_SQL, state_code, _strip_county(county), None)
            if county
            else None
        )
        state_row = await conn.fetchrow(_STATE_SQL, state_code, None)

        # School district: the city school district for a city resident, else the
        # county school district. Borrow the city/county population for per-capita.
        school_row = None
        school_pop: Optional[int] = None
        if city:
            school_row = await conn.fetchrow(_SCHOOL_SQL, state_code, f"{city} City", None)
            school_pop = city_row["population"] if city_row else None
        if school_row is None and county:
            school_row = await conn.fetchrow(
                _SCHOOL_SQL, state_code, f"{_strip_county(county)} County", None
            )
            school_pop = county_row["population"] if county_row else None

        # (label_key, row, population_override)
        layers: list[tuple[str, Any, Optional[int]]] = []
        if city_row is not None:
            layers.append(("city", city_row, None))
        if county_row is not None:
            layers.append(("county", county_row, None))
        if state_row is not None:
            layers.append(("state", state_row, None))
        if school_row is not None:
            layers.append(("school_district", school_row, school_pop))
    except Exception as exc:  # noqa: BLE001
        logger.warning("money-flow government failed: {}", exc)
        return lens

    if not layers:
        return lens

    nodes: List[FlowNode] = []
    layer_node: dict[int, int] = {}
    for li, (key, row, _pop) in enumerate(layers):
        if key == "city":
            name = f"{row['jurisdiction_name']} (city)"
        elif key == "county":
            name = f"{row['jurisdiction_name']} County"
        elif key == "state":
            name = f"{row['state']} (your share)"
        else:
            name = f"{row['jurisdiction_name']} schools"
        layer_node[li] = len(nodes)
        nodes.append(FlowNode(name=_trunc(name, 26)))

    cat_node: dict[str, int] = {}

    def _cat_index(category: str) -> int:
        if category not in cat_node:
            cat_node[category] = len(nodes)
            nodes.append(FlowNode(name=_trunc(category, 28)))
        return cat_node[category]

    links: List[FlowLink] = []
    per_capita_total = 0.0
    for li, (_key, row, pop_override) in enumerate(layers):
        pop = pop_override if pop_override else row["population"]
        direct = row["direct_expenditure"]
        if not pop or pop <= 0 or not direct or direct <= 0:
            continue
        cats = await _fetch_categories(conn, row["jurisdiction_finance_id"])
        for c in cats:
            amount = c["amount"]
            if amount is None or amount <= 0:
                continue
            per_capita = amount / pop  # the resident's share of this category
            if per_capita < 1:
                continue  # drop sub-$1/resident slivers
            per_capita_total += per_capita
            links.append(
                FlowLink(
                    source=layer_node[li],
                    target=_cat_index(c["category"]),
                    value=round(per_capita, 2),
                    value_label=_whole_dollars(per_capita) + "/yr",
                    meta=FlowMeta(
                        title=c["category"],
                        subtitle=f"{_whole_dollars(per_capita)} per resident, per year",
                        source_label=nodes[layer_node[li]].name,
                    ),
                )
            )

    if not links:
        return lens

    # A category's label is what every government spends on it together, not the first one's share (#4204).
    for index in cat_node.values():
        nodes[index].value_label = _whole_dollars(sum(link.value for link in links if link.target == index)) + "/yr"

    lens.nodes = nodes
    lens.links = links
    lens.placeholder = False
    lens.head_amount = _whole_dollars(per_capita_total)
    lens.head_label = "per resident, per year, across your governments"
    lens.count_label = f"{len(layers)} layers of government"
    return lens


@router.get("", response_model=MoneyFlowResponse)
async def get_money_flow(
    state: Optional[str] = Query(None, description="2-letter or full state name"),
    city: Optional[str] = Query(None, description="City name"),
    county: Optional[str] = Query(None, description="County name (for the government-budget lens)"),
    q: Optional[str] = Query(None, description="Free-text filter on spending/contract/grant descriptions"),
    window: Optional[str] = Query(None, description="Date window: month|quarter|year|fiveyear|all|auto"),
    jurisdiction_id: Optional[str] = Query(
        None,
        description="One government, by its exact id (#4204); state, city and county then come from it. Grants carry a "
        "state, not a town, so that lens is empty; the nonprofit lens shows only a city's own figure.",
    ),
) -> MoneyFlowResponse:
    state_code = normalize_state_input(state)
    try:
        place_id = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    if state_code and city:
        scope_label = f"{city}, {state_code}"
    elif city:
        scope_label = city
    elif state_code:
        scope_label = state_code
    else:
        scope_label = "Local government"
    location_label = scope_label if (state_code or city) else "the U.S."

    with tracer.start_as_current_span("money-flow") as span:
        span.set_attribute("money_flow.state", state_code or "")
        span.set_attribute("money_flow.city", city or "")
        span.set_attribute("money_flow.q", (q or "").strip())
        span.set_attribute("money_flow.window", window or "")
        pool = await get_db_pool()
        is_city = False
        is_county = False
        nonprofit_city: Optional[str] = None
        if place_id:
            async with pool.acquire() as conn:
                place = await place_by_id(conn, place_id)
                if place is None:
                    raise HTTPException(status_code=404, detail="No place matches")
                place_id, state_code = place["jurisdiction_id"], place["state_code"]
                is_county = place["jurisdiction_type"] == "county"
                is_city = place["jurisdiction_type"] in ("city", "town")
                # Nonprofits are kept by city name: under a shared name they are the city's, not the town's.
                nonprofit_city = None if await shares_city_name(conn, place) else place["name"]
                city = place["name"] if is_city else None
                county = place["name"] if is_county else None
                if is_city:
                    county = place["county_name"]
                    if not county and place["geoid"]:
                        counties = await _fetch_served(
                            conn, "jurisdiction_county_crosswalk", COUNTY_OF_SQL, place["geoid"]
                        )
                        county = counties[0]["county_name"] if counties and len(counties) == 1 else None
                location_label = scope_label = ", ".join(v for v in (place["name"], state_code) if v)

        async def _run_spending() -> FlowLens:
            async with pool.acquire() as c:
                return await _spending(
                    c,
                    state_code=state_code,
                    city=city,
                    scope_label=scope_label,
                    q=q,
                    window=window,
                    jurisdiction_id=place_id,
                )

        async def _run_grants() -> FlowLens:
            # A grant row names a state, never a town: nothing to show for one place (#4204).
            if place_id:
                return FlowLens(accent=_ACCENT["grants"])
            async with pool.acquire() as c:
                return await _grants(c, state_code=state_code, q=q)

        async def _run_economy() -> FlowLens:
            async with pool.acquire() as c:
                return await _economy(
                    c,
                    state_code=state_code,
                    city=nonprofit_city if place_id and is_city else city,
                    scope_label=scope_label,
                    own_grain_only=bool(place_id),
                )

        async def _run_government() -> FlowLens:
            if place_id and not (is_city or is_county):
                return FlowLens(accent=_GOV_ACCENT)
            async with pool.acquire() as c:
                return await _government(
                    c, state_code=state_code, city=city, county=county, own_place_id=place_id
                )

        spending, grants, economy, government = await asyncio.gather(
            _run_spending(), _run_grants(), _run_economy(), _run_government()
        )

    return MoneyFlowResponse(
        location_label=location_label,
        lenses={
            "spending": spending,
            "grants": grants,
            "economy": economy,
            "government": government,
        },
    )
