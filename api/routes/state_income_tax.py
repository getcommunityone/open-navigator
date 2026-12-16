"""State individual income-tax estimate for the money modal's bill (#353).

GET /api/local-finance/state-income-tax?state=AL&income=65000[&filing_status=single][&year=2026]

Reads ``state_income_tax_bracket`` (one row per state_code x tax_year x filing_status x bracket_floor; a sourced table
such as the Tax Foundation's annual state income-tax rates) and applies its brackets to the reader's household income
from the modal's slider:

    taxable = max(0, income - standard_deduction - personal_exemption)
    tax     = sum over brackets of rate x (the part of taxable inside the bracket)

- A state with no wage income tax is stored as one 0% bracket; the answer is ``estimated_tax: 0`` with
  ``no_income_tax: true`` so the modal can say "No state income tax" ($0, labelled).
- No rows for the state (or the table isn't loaded yet) is a 404: the modal hides the line. Nothing is made up
  (CLAUDE.md "No Fabricated Data").
- The estimate covers wages only. Credits, local income taxes, itemized deductions and phase-outs are left out, and the
  ``note`` says so.
- ``tax_year`` is a string on the wire and an integer in SQL (CLAUDE.md "Calendar Years").
- The income is used for one calculation; it is never stored or logged (AGENTS.md "Our users' data").
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.routes.search_postgres import get_db_pool, normalize_state_input

router = APIRouter(prefix="/api/local-finance", tags=["local-finance"])
tracer = trace.get_tracer(__name__)

FILING_STATUSES = ("single", "married_joint")
DEFAULT_SOURCE = "Tax Foundation, State Individual Income Tax Rates and Brackets"

# Brackets of the asked (or latest) tax year for one state and filing status, lowest first.
BRACKETS_SQL = """
    SELECT state_code, state, tax_year, filing_status, bracket_floor, rate_pct,
           standard_deduction, personal_exemption, source
    FROM state_income_tax_bracket
    WHERE state_code = $1
      AND filing_status = $2
      AND tax_year = COALESCE(
            $3::int,
            (SELECT max(tax_year) FROM state_income_tax_bracket WHERE state_code = $1 AND filing_status = $2)
          )
    ORDER BY bracket_floor
"""


class Bracket(BaseModel):
    bracket_floor: int  # whole dollars of taxable income where this rate starts
    rate_pct: float  # 4.5 = 4.5%


class StateIncomeTaxResponse(BaseModel):
    state_code: str
    state: str
    tax_year: str  # STRING at the wire
    filing_status: str
    household_income: int
    standard_deduction: int | None = None
    personal_exemption: int | None = None
    taxable_income: int
    estimated_tax: int  # whole dollars
    effective_rate_pct: float  # of household income
    no_income_tax: bool
    brackets: list[Bracket]
    source: str
    note: str


def _num(v: Any) -> float:
    return 0.0 if v is None else float(v)


def estimate_tax(income: float, rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Apply one state's brackets (any order) to ``income``. ``rows`` share one state, year and filing status."""
    brackets = sorted(rows, key=lambda r: _num(r["bracket_floor"]))
    if not brackets:
        raise ValueError("no brackets")
    first = brackets[0]
    std = first.get("standard_deduction")
    exemption = first.get("personal_exemption")
    taxable = max(0.0, float(income) - _num(std) - _num(exemption))
    tax = 0.0
    for i, b in enumerate(brackets):
        floor = _num(b["bracket_floor"])
        ceiling = (
            _num(brackets[i + 1]["bracket_floor"]) if i + 1 < len(brackets) else None
        )
        if taxable <= floor:
            break
        top = taxable if ceiling is None else min(taxable, ceiling)
        tax += (top - floor) * _num(b["rate_pct"]) / 100.0
    no_tax = all(_num(b["rate_pct"]) == 0 for b in brackets)
    return {
        "standard_deduction": None if std is None else round(float(std)),
        "personal_exemption": None if exemption is None else round(float(exemption)),
        "taxable_income": round(taxable),
        "estimated_tax": round(tax),
        "effective_rate_pct": round(tax / income * 100.0, 2) if income > 0 else 0.0,
        "no_income_tax": no_tax,
        "brackets": [
            {
                "bracket_floor": round(_num(b["bracket_floor"])),
                "rate_pct": round(_num(b["rate_pct"]), 3),
            }
            for b in brackets
        ],
    }


@router.get("/state-income-tax", response_model=StateIncomeTaxResponse)
async def get_state_income_tax(
    state: str = Query(..., description="2-letter state code (full names accepted)."),
    income: int = Query(
        ...,
        ge=0,
        le=100_000_000,
        description="Household income in whole dollars (the modal's slider).",
    ),
    filing_status: str = Query("single", description="single | married_joint"),
    year: str | None = Query(
        None, description="Tax year (4 digits). Omit for the latest loaded."
    ),
) -> StateIncomeTaxResponse:
    """A sourced estimate of the state income tax on ``income``, or 404 when the state has no brackets loaded."""
    state_code = normalize_state_input(state)
    if not state_code:
        raise HTTPException(status_code=400, detail="A valid state code is required.")
    if filing_status not in FILING_STATUSES:
        raise HTTPException(
            status_code=400,
            detail="filing_status must be one of: single, married_joint.",
        )
    year_int: int | None = None
    if year is not None and year.strip():
        if not (len(year.strip()) == 4 and year.strip().isdigit()):
            raise HTTPException(
                status_code=400, detail="year must be a 4-digit tax year, e.g. 2026."
            )
        year_int = int(year.strip())

    with tracer.start_as_current_span("state-income-tax") as span:
        span.set_attribute("state_income_tax.state_code", state_code)
        span.set_attribute("state_income_tax.filing_status", filing_status)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                try:
                    rows = await conn.fetch(
                        BRACKETS_SQL, state_code, filing_status, year_int
                    )
                except (
                    asyncpg.exceptions.UndefinedTableError,
                    asyncpg.exceptions.UndefinedColumnError,
                ) as e:
                    logger.warning(
                        "state_income_tax_bracket not available: {}", type(e).__name__
                    )
                    span.set_attribute("state_income_tax.available", False)
                    raise HTTPException(
                        status_code=404,
                        detail="State income-tax brackets aren't loaded yet.",
                    ) from None
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            span.record_exception(exc)
            logger.error("state-income-tax query failed: {}", type(exc).__name__)
            raise HTTPException(
                status_code=500, detail="Failed to load state income-tax brackets."
            ) from None

        if not rows:
            raise HTTPException(
                status_code=404,
                detail=f"No state income-tax brackets available for '{state_code}'"
                + (f" in tax year {year_int}." if year_int else "."),
            )

        est = estimate_tax(income, rows)
        first = rows[0]
        span.set_attribute("state_income_tax.bracket_count", len(rows))
        span.set_attribute("state_income_tax.no_income_tax", est["no_income_tax"])
        tax_year = str(first["tax_year"])
        note = (
            f"No state income tax on wages in tax year {tax_year}."
            if est["no_income_tax"]
            else f"Estimate for tax year {tax_year}: wages only, after the state's standard deduction and personal "
            "exemption. Credits, local income taxes and itemized deductions are left out."
        )
        return StateIncomeTaxResponse(
            state_code=first["state_code"],
            state=first["state"],
            tax_year=tax_year,
            filing_status=filing_status,
            household_income=income,
            source=first["source"] or DEFAULT_SOURCE,
            note=note,
            **est,
        )
