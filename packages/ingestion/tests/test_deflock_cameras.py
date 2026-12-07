"""#2225: parsing DeFlock's ALPR camera GeoJSON for bronze."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from ingestion.deflock.cameras import (
    CREATE_SQL,
    FEED_URL,
    UPSERT_SQL,
    FeedError,
    bronze_rows,
    parse_features,
    too_short_ok,
)


def _feature(osm_id: int, osm_type: str = "node", **props) -> dict:
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [-87.5, 33.2]},
        "properties": {
            "osmId": osm_id,
            "osmType": osm_type,
            "osmVersion": 3,
            "osmTimestamp": "2026-05-26T03:54:51Z",
            **props,
        },
    }


def _doc(*features: dict) -> bytes:
    return json.dumps(
        {"type": "FeatureCollection", "features": list(features)}
    ).encode()


def test_parse_keeps_points_with_osm_ids() -> None:
    feats = parse_features(
        _doc(*[_feature(i, brand="Flock Safety") for i in range(20)])
    )
    assert len(feats) == 20 and feats[0]["properties"]["brand"] == "Flock Safety"


def test_parse_refuses_a_changed_file() -> None:
    with pytest.raises(FeedError):
        parse_features(b"Not found")
    with pytest.raises(FeedError):
        parse_features(
            json.dumps({"type": "FeatureCollection", "features": []}).encode()
        )
    renamed = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [0, 0]},
        "properties": {"id": 1},
    }
    with pytest.raises(FeedError) as e:
        parse_features(_doc(renamed, renamed, _feature(1)))
    assert "osmType" in str(e.value)


def test_bronze_rows_keep_the_feature_and_dedupe_on_osm_key() -> None:
    seen = datetime(2026, 12, 6, tzinfo=UTC)
    rows = bronze_rows(
        [
            _feature(7, operator="X PD"),
            _feature(7, operator="Y PD"),
            _feature(7, "way"),
        ],
        file_sha256="abc",
        seen_at=seen,
    )
    assert len(rows) == 2
    node = next(r for r in rows if r[0] == "node")
    _osm_type, osm_id, version, _ts, lon, lat, url, sha, record, first, last = node
    assert (osm_id, version, lon, lat, url, sha, first, last) == (
        7,
        3,
        -87.5,
        33.2,
        FEED_URL,
        "abc",
        seen,
        seen,
    )
    assert json.loads(record)["properties"]["operator"] == "Y PD"


def test_upsert_keeps_first_seen_and_moves_last_seen() -> None:
    assert "PRIMARY KEY (osm_type, osm_id)" in CREATE_SQL
    assert "ON CONFLICT (osm_type, osm_id) DO UPDATE" in UPSERT_SQL
    assert "last_seen_at = EXCLUDED.last_seen_at" in UPSERT_SQL
    assert "first_seen_at = EXCLUDED" not in UPSERT_SQL


def test_truncated_file_is_refused_unless_forced() -> None:
    assert too_short_ok(100, 0, 0.5)
    assert too_short_ok(148_000, 148_183, 0.5)
    assert not too_short_ok(1_000, 148_183, 0.5)
    assert too_short_ok(1_000, 148_183, 0.5, force=True)


def test_dsn_never_reads_neon_urls(monkeypatch) -> None:
    from ingestion.deflock import cameras

    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://u:p@ep-prod.neon.tech/db")
    monkeypatch.delenv("OPEN_NAVIGATOR_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError):
        cameras._dsn()
