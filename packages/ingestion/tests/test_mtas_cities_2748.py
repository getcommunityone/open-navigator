"""#2748: the MTAS city export parses into one bronze row per city. No network, no database.

The fixture uses the export's real column layout; its rows are made up for the test, not MTAS data.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from ingestion.mtas import cities as mc

WHEN = datetime(2026, 12, 9, tzinfo=UTC)

CSV = (
    "﻿City,Address,Zip,Office Hours,Population,County,Grand Division\n"
    'Exampleville,"100 Main St",37000,"M-F 8:00 AM - 4:30 PM","12,345",Example County,Middle\n'
    "Sampletown,  200  Oak Ave ,3701,,  987 ,Sample County,East\n"
    "Exampleville,dup row,37000,,1,Example County,Middle\n"
    ",no city,37000,,1,X,West\n"
)


def test_parses_each_city_once_with_types() -> None:
    rows = mc.parse_csv(CSV, fetched_at=WHEN)
    assert [r.city for r in rows] == ["Exampleville", "Sampletown"]
    a, b = rows
    assert (
        a.population == 12345
        and a.office_hours == "M-F 8:00 AM - 4:30 PM"
        and a.grand_division == "Middle"
    )
    assert b.address == "200 Oak Ave" and b.population == 987 and b.office_hours is None
    assert b.zip == "03701"  # a dropped leading zero is restored
    assert a.source_url == mc.SOURCE_URL and a.fetched_at == WHEN


def test_a_changed_layout_is_refused() -> None:
    with pytest.raises(ValueError, match="missing columns"):
        mc.parse_csv("City,Street,Zip\nX,1 A St,37000\n", fetched_at=WHEN)


class _Conn:
    def __init__(self) -> None:
        self.executed: list[tuple[str, Any]] = []
        self.commits = 0

    def cursor(self):
        conn = self

        class _Cur:
            def __enter__(self):
                return self

            def __exit__(self, *a: object) -> None:
                return None

            def execute(self, sql: str, params: Any = None) -> None:
                conn.executed.append((sql, params))

        return _Cur()

    def commit(self) -> None:
        self.commits += 1


def test_upsert_creates_the_table_and_writes_every_row() -> None:
    conn = _Conn()
    n = mc.upsert(conn, mc.parse_csv(CSV, fetched_at=WHEN))
    assert n == 2 and conn.commits == 1
    assert "CREATE TABLE IF NOT EXISTS bronze.bronze_mtas_city" in conn.executed[0][0]
    assert [p["city"] for _, p in conn.executed[1:]] == ["Exampleville", "Sampletown"]
    assert "ON CONFLICT (city)" in conn.executed[1][0]


def test_dry_run_reads_a_given_file(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    f = tmp_path / "mtas.csv"
    f.write_text(CSV, encoding="utf-8")
    assert mc.main(["--csv", str(f), "--dry-run"]) == 0
