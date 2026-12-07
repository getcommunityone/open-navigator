"""ingestion.shelters.hsds: HSDS 3.0 page parsing and bronze rows (#2309)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from ingestion.shelters import hsds as h


def test_parse_paged_response():
    page = {
        "total_pages": 3,
        "page_number": 1,
        "contents": [{"id": "svc-1", "name": "Pantry"}, {"name": "no id"}],
    }
    rows, total = h.parse_page(json.dumps(page))
    assert [r["id"] for r in rows] == ["svc-1"]
    assert total == 3


def test_parse_plain_list():
    rows, total = h.parse_page(json.dumps([{"id": "t1"}, {"id": "t2"}]))
    assert len(rows) == 2 and total is None


def test_parse_rejects_html_and_wrong_shape():
    with pytest.raises(h.StopFetching):
        h.parse_page("<html>blocked</html>")
    with pytest.raises(h.StopFetching):
        h.parse_page(json.dumps({"items": []}))


def test_bronze_rows_keyed_by_source_resource_id():
    now = datetime.now(UTC)
    rows = h.bronze_rows(
        "feedam",
        "services",
        [{"id": "svc-1"}, {"id": "svc-1", "name": "later"}],
        seen_at=now,
    )
    assert len(rows) == 1
    source, resource, rid, record, *_ = rows[0]
    assert (source, resource, rid) == ("feedam", "services", "svc-1")
    assert json.loads(record)["name"] == "later"


def test_contacts_are_never_fetched():
    assert "contacts" not in h.RESOURCES


def test_every_source_names_licence_and_credit():
    for src in h.SOURCES.values():
        assert (
            src["license"]
            and src["attribution"]
            and src["base_url"].startswith("https://")
        )
