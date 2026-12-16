"""#2919: the website quality export's special districts row and the Census list source column (no warehouse)."""

from __future__ import annotations

from typing import Any

from ingestion.jurisdictions.mapping import export_quality_json as eq


class _Cur:
    """Answers the export's queries by their text; rows are dicts, like the export's RealDictCursor."""

    def __init__(self, *, columns: set[tuple[str, str]] = frozenset(), has_districts: bool = True, schema: str = "public"):
        self.columns = columns
        self.has_districts = has_districts
        self.schema = schema
        self.queries: list[tuple[str, Any]] = []
        self._next: dict[str, Any] | None = None

    def execute(self, query: str, vars: Any = None) -> None:
        self.queries.append((query, vars))
        if "information_schema.columns" in query:
            schema, table, column = vars
            self._next = {"ok": (schema, table) in self.columns and column == eq._CENSUS_COG_COL}
        elif "to_regclass('public.special_districts')" in query:
            self._next = {"ok": self.has_districts}
        elif "FROM public.special_districts" in query:
            self._next = {"total": 39313, "with_website": 10605, "tracked": 120}
        else:
            self._next = None

    def fetchone(self) -> dict[str, Any] | None:
        return self._next


def test_census_cog_column_is_read_when_the_mart_has_it() -> None:
    cur = _Cur(columns={("public", "dq_jurisdiction_mapping_summary")})
    cols = eq._summary_primary_from_cols(cur, "dq_jurisdiction_mapping_summary")
    assert "primary_from_census_cog," in cols
    assert "NULL::bigint" not in cols
    assert "primary_from_wikipedia" in cols and "primary_from_override" in cols


def test_census_cog_is_null_not_zero_before_dbt_rebuilds_the_mart() -> None:
    cols = eq._summary_primary_from_cols(_Cur(), "dq_jurisdiction_mapping_summary")
    assert "NULL::bigint AS primary_from_census_cog" in cols


def test_census_cog_check_follows_the_schema_the_cursor_reads() -> None:
    # #2759: with the marts only in gold, the column check looks in gold, not public.
    cur = _Cur(columns={("gold", "dq_jurisdiction_mapping_summary")}, schema="gold")
    assert "NULL::bigint" not in eq._summary_primary_from_cols(cur, "dq_jurisdiction_mapping_summary")


def test_special_district_row_counts_districts_websites_and_tracked() -> None:
    row = eq._special_district_summary(_Cur())
    assert row == {"entity": "special_district", "total": 39313, "with_website": 10605, "tracked": 120}


def test_special_district_row_is_absent_when_the_relation_is_not_published() -> None:
    cur = _Cur(has_districts=False)
    assert eq._special_district_summary(cur) is None
    assert not any("FROM public.special_districts" in q for q, _ in cur.queries)


def test_special_district_sql_counts_a_blank_website_as_none() -> None:
    assert "NULLIF(TRIM(website_url), '')" in eq.SPECIAL_DISTRICT_SUMMARY_SQL
    assert "is_tracked" in eq.SPECIAL_DISTRICT_SUMMARY_SQL


def test_census_list_is_explained_in_the_export_sources() -> None:
    src = eq.__loader__.get_source(eq.__name__)  # type: ignore[union-attr]
    assert '"census_cog": "Census list' in src
