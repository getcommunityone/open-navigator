"""Discover's county selection skips counties already done or recently searched (#1591)."""

from __future__ import annotations

from typing import Any

import pytest

from scrapers.youtube import load_missing_county_channels as mod


def test_done_filter_does_not_depend_on_jurisdiction_id_prefix() -> None:
    sql = mod.missing_counties_sql(with_cohort=False, recheck_after_days=7)
    # Ids are <slug>_<geoid>; the old LIKE 'county_%' filter matched nothing.
    assert "LIKE 'county_" not in sql
    assert "c.jurisdiction_id = j.jurisdiction_id" in sql
    # Same "done" as the dashboard: a channel on the scraped bronze row.
    assert "NULLIF(s.youtube_channel_id, '')" in sql
    assert "NULLIF(s.youtube_channel_url, '')" in sql


def test_cooldown_and_resume_order() -> None:
    sql = mod.missing_counties_sql(with_cohort=False, recheck_after_days=7)
    assert "s.channel_checked_at < NOW() - make_interval(days => %(recheck_days)s)" in sql
    assert "ORDER BY s.channel_checked_at ASC NULLS FIRST, j.name" in sql


def test_zero_days_disables_cooldown() -> None:
    sql = mod.missing_counties_sql(with_cohort=False, recheck_after_days=0)
    assert "make_interval" not in sql


def test_cohort_filter_only_when_given() -> None:
    assert "%(jids)s" not in mod.missing_counties_sql(with_cohort=False, recheck_after_days=7)
    assert "j.jurisdiction_id = ANY(%(jids)s)" in mod.missing_counties_sql(
        with_cohort=True, recheck_after_days=7
    )


class _Cur:
    def __init__(self, sink: dict[str, Any]) -> None:
        self.sink = sink

    def __enter__(self) -> "_Cur":
        return self

    def __exit__(self, *a: Any) -> None:
        return None

    def execute(self, sql: str, params: dict[str, Any]) -> None:
        self.sink["sql"], self.sink["params"] = sql, params

    def fetchall(self) -> list[tuple[Any, ...]]:
        return [("coffee_01031", "01031", "Coffee County", "", [], None, None)]


class _Conn:
    def __init__(self, sink: dict[str, Any]) -> None:
        self.sink = sink

    def __enter__(self) -> "_Conn":
        return self

    def __exit__(self, *a: Any) -> None:
        return None

    def cursor(self) -> _Cur:
        return _Cur(self.sink)


@pytest.mark.parametrize("days,expected", [(7, 7), (-3, 0)])
def test_fetch_passes_params(monkeypatch: pytest.MonkeyPatch, days: int, expected: int) -> None:
    sink: dict[str, Any] = {}
    monkeypatch.setattr(mod.psycopg2, "connect", lambda _url: _Conn(sink))
    monkeypatch.setattr(mod, "ensure_channel_checked_column", lambda _conn: None)
    rows = mod.fetch_missing_counties(
        "postgresql://x", "AL", data_center_jids=frozenset({"coffee_01031"}), recheck_after_days=days
    )
    assert sink["params"]["state"] == "AL"
    assert sink["params"]["recheck_days"] == expected
    assert sink["params"]["jids"] == ["coffee_01031"]
    assert rows[0]["jurisdiction_id"] == "coffee_01031"
    assert rows[0]["website_url"] == ""
