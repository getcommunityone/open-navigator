"""ingestion.shelters: personal fields never reach bronze; chunking and parsing (#2285)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from ingestion.shelters import directory as d
from ingestion.shelters import hrsa as h

RAW = {
    "listing_id": "2110",
    "title": "Example Shelter",
    "description": "Beds for women. Pets allowed.",
    "city": "Tuscaloosa",
    "state": "AL",
    "zip": "35401",
    "latitude": "33.1",
    "longitude": "-87.5",
    "slug": "al_example-shelter",
    "approved": "1",
    "womens": "1",
    "foodbank": "0",
    "contact": "Jane Doe",
    "email": "jane@example.com",
    "contacts": '{"data": []}',
    "user_id": "42",
    "session": "abc",
    "ip_address": "10.0.0.1",
    "fax": "555-0100",
}


def test_sanitize_drops_every_personal_field():
    out = d.sanitize(RAW)
    for f in d.PERSONAL_FIELDS:
        assert f not in out
    assert out["title"] == "Example Shelter"
    assert out["womens"] == "1"


def test_allowlist_and_personal_fields_do_not_overlap():
    assert not set(d.ALLOWED_FIELDS) & set(d.PERSONAL_FIELDS)


def test_parse_chunk_null_is_empty_and_rows_are_sanitized():
    assert d.parse_chunk("null") == []
    rows = d.parse_chunk(json.dumps([RAW, {"listing_id": "x"}]))
    assert len(rows) == 1
    assert "email" not in rows[0]


def test_parse_chunk_rejects_html():
    with pytest.raises(d.StopFetching):
        d.parse_chunk("<html>blocked</html>")


def test_id_chunks():
    chunks = d.id_chunks(1, 25)
    assert chunks[0] == list(range(1, 11))
    assert chunks[-1] == list(range(21, 26))


def test_bronze_rows_store_only_sanitized_json():
    rows = d.bronze_rows(d.parse_chunk(json.dumps([RAW])), seen_at=datetime.now(UTC))
    lid, url, record, *_ = rows[0]
    assert lid == 2110
    assert url.endswith("/shelter/al_example-shelter")
    assert "jane" not in record.lower()


def test_hrsa_parse_and_key():
    line = (
        ",".join(h.REQUIRED_COLUMNS)
        + "\nBPS-1,Clinic,1 Main,Town,AL,35401,-87.5,33.1\n"
    )
    rows = h.parse_rows(line.encode())
    assert h.site_key(rows[0]) == "BPS-1"
    with pytest.raises(h.FeedError):
        h.parse_rows(b"a,b\n1,2\n")
