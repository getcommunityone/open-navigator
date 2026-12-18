"""#4617: execute the real compiled dbt redact_person_names SQL macro in PostgreSQL against the shared test cases.

Runs in CI with REQUIRE_DB_TESTS=1 against the throwaway Postgres from ``seeded_db``.
"""

from __future__ import annotations

import psycopg2
import pytest

from core_lib.privacy import ADDRESS_MASK
from tests.test_redact_person_names_macro_4617 import (
    API_ONLY_KEEP_CASES,
    PLACE_WORD_SURNAME_CASES,
    REDACTOR,
    SHARED_KEEP_CASES,
    SHARED_MASK_CASES,
    TRAILING_WORD_CASES,
    render_macro_sql,
)

pytestmark = pytest.mark.db


def _run_macro(conn, texts: list[str]) -> list[str]:
    expr = render_macro_sql("%s::text")
    with conn.cursor() as cur:
        out: list[str] = []
        for text in texts:
            cur.execute(f"SELECT {expr}", (text,))
            out.append(cur.fetchone()[0])
    return out


def test_redact_person_names_macro_matches_api_in_postgres(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        for text, got in zip(SHARED_MASK_CASES, _run_macro(conn, SHARED_MASK_CASES)):
            assert ADDRESS_MASK in REDACTOR.redact(text), f"API missed address: {text!r}"
            assert ADDRESS_MASK in got, f"Postgres macro missed address: {text!r} -> {got!r}"
            assert "Elm Street" not in got and "Maple Street" not in got and "Oak Avenue" not in got
            assert "Brierfield" not in got and "160" not in got and "412" not in got

        for text, got in zip(PLACE_WORD_SURNAME_CASES, _run_macro(conn, PLACE_WORD_SURNAME_CASES)):
            assert ADDRESS_MASK in got, f"Postgres macro missed address: {text!r} -> {got!r}"
            assert "Elm Street" not in got

        for text, got in zip(SHARED_KEEP_CASES, _run_macro(conn, SHARED_KEEP_CASES)):
            assert REDACTOR.redact(text) == text
            assert got == text, f"Postgres macro altered non-address: {text!r} -> {got!r}"

        for text, got in zip(API_ONLY_KEEP_CASES, _run_macro(conn, API_ONLY_KEEP_CASES)):
            assert ADDRESS_MASK not in REDACTOR.redact(text)
            assert ADDRESS_MASK in got, f"expected fail-closed mask in SQL: {text!r} -> {got!r}"

        inputs = [t for t, _ in TRAILING_WORD_CASES]
        for (text, expected), got in zip(TRAILING_WORD_CASES, _run_macro(conn, inputs)):
            assert got == expected, f"Postgres macro mismatch for {text!r}: got {got!r}, want {expected!r}"
    finally:
        conn.close()
