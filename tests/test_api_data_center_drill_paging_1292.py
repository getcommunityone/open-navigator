"""#1292: the data center story's drill-down lists page with `offset` and report a `total` equal to their tile.

Pure builder and helper tests: no warehouse.
"""

from __future__ import annotations

from api.routes import data_centers as dc


def _scope(state: str | None = None, city: str | None = None):
    return dc.build_scope(state, city, None)


def test_offset_is_bound_after_the_limit_and_absent_on_the_first_page() -> None:
    sql, params = dc.build_job_claims_query(_scope("AL"), 25, 50)
    assert "LIMIT $2 OFFSET $3" in sql
    assert params == ["AL", 25, 50]
    first, first_params = dc.build_job_claims_query(_scope("AL"), 25)
    assert "OFFSET" not in first and first_params == ["AL", 25]


def test_sites_agenda_and_projects_take_an_offset() -> None:
    items, params, counts, counts_params = dc.build_sites_queries(_scope("VA"), "planned", 10, 20)
    assert items.endswith("LIMIT $3 OFFSET $4") and params == ["VA", "planned", 10, 20]
    assert "OFFSET" not in counts and counts_params == ["VA"]

    items, params, counts, _ = dc.build_agenda_queries(_scope("AL"), "past", 10, 30)
    assert items.endswith("OFFSET $3") and params[-2:] == [10, 30]
    assert "count(*)::int AS all_items" in counts

    sql, params, count_sql, count_params = dc.build_project_queries(_scope("TX"), None, None, 5, 15)
    assert sql.endswith("LIMIT $2 OFFSET $3") and params == ["TX", 5, 15]
    assert "OFFSET" not in count_sql and count_params == ["TX"]


def test_sites_total_matches_the_status_shown() -> None:
    rows = [{"status": "planned", "n": 4}, {"status": "operating", "n": 6}, {"status": "status_not_published", "n": 1}]
    assert dc.sites_total(rows, None) == 11
    assert dc.sites_total(rows, "planned") == 4
    assert dc.sites_total(rows, "cancelled") == 0


def test_agenda_total_counts_undated_rows_under_all() -> None:
    row = {"upcoming": 2, "past": 5, "all_items": 9}  # 2 agendas have no date
    assert dc.agenda_total(row, "upcoming") == 2
    assert dc.agenda_total(row, "past") == 5
    assert dc.agenda_total(row, "all") == 9
    assert dc.agenda_total({}, "all") == 0
