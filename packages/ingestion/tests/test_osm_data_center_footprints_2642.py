"""#2642: OpenStreetMap data center outlines from one Overpass response, parsed offline (no network)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from ingestion.osm.data_center_footprints import (
    CREATE_SQL,
    QUERY,
    UPSERT_SQL,
    OverpassError,
    bronze_rows,
    element_geometry,
    parse_response,
    ring_centroid,
)


def _pts(coords: list[tuple[float, float]]) -> list[dict]:
    return [{"lon": x, "lat": y} for x, y in coords]


SQUARE = [
    (-77.50, 39.00),
    (-77.49, 39.00),
    (-77.49, 39.01),
    (-77.50, 39.01),
    (-77.50, 39.00),
]
HOLE = [
    (-77.497, 39.003),
    (-77.493, 39.003),
    (-77.493, 39.007),
    (-77.497, 39.007),
    (-77.497, 39.003),
]
FAR = [(-80.0, 35.0), (-79.99, 35.0), (-79.99, 35.01), (-80.0, 35.01), (-80.0, 35.0)]

RESPONSE = {
    "version": 0.6,
    "elements": [
        {
            "type": "way",
            "id": 101,
            "tags": {
                "building": "data_center",
                "name": "Ashburn DC1",
                "operator": "ExampleCo",
            },
            "geometry": _pts(SQUARE),
        },
        {
            "type": "way",
            "id": 102,
            "tags": {"telecom": "data_center"},
            "geometry": _pts(SQUARE[:-1]),
        },  # open
        {
            "type": "node",
            "id": 5,
            "tags": {"telecom": "data_center"},
            "lat": 39.0,
            "lon": -77.5,
        },
        {
            "type": "way",
            "id": 103,
            "tags": {"building": "warehouse"},
            "geometry": _pts(SQUARE),
        },
        {
            "type": "relation",
            "id": 201,
            "tags": {"type": "multipolygon", "building": "data_center"},
            "members": [
                {"type": "way", "ref": 1, "role": "outer", "geometry": _pts(SQUARE)},
                {"type": "way", "ref": 2, "role": "inner", "geometry": _pts(HOLE)},
                {"type": "way", "ref": 3, "role": "outer", "geometry": _pts(FAR)},
            ],
        },
        {
            "type": "relation",
            "id": 202,
            "tags": {"type": "multipolygon", "telecom": "data_center"},
            "members": [
                {"type": "way", "ref": 4, "role": "outer", "geometry": _pts(SQUARE[:3])}
            ],
        },
    ],
}


def test_query_is_us_only_and_both_tags() -> None:
    assert '"ISO3166-1"="US"' in QUERY
    assert (
        'way["building"="data_center"]' in QUERY
        and 'relation["telecom"="data_center"]' in QUERY
    )
    assert "out tags geom" in QUERY


def test_keeps_closed_tagged_outlines_and_counts_skips() -> None:
    kept, skipped = parse_response(json.dumps(RESPONSE).encode())
    assert [(e["type"], e["id"]) for e in kept] == [("way", 101), ("relation", 201)]
    assert skipped == {
        "geometry_not_closed": 1,
        "not_way_or_relation": 1,
        "no_data_center_tag": 1,
        "relation_needs_ring_join": 1,
    }


def test_way_becomes_polygon_with_area_centroid() -> None:
    geom, (lon, lat) = element_geometry(RESPONSE["elements"][0])
    assert geom["type"] == "Polygon" and geom["coordinates"][0][0] == [-77.5, 39.0]
    assert lon == pytest.approx(-77.495) and lat == pytest.approx(39.005)


def test_relation_becomes_multipolygon_with_hole_in_the_right_outer() -> None:
    geom, _ = element_geometry(RESPONSE["elements"][4])
    assert geom["type"] == "MultiPolygon"
    first, second = geom["coordinates"]
    assert (
        len(first) == 2 and len(second) == 1
    )  # the hole sits inside the Ashburn square only


def test_ring_centroid_degenerate_ring_uses_vertex_mean() -> None:
    line = [[0.0, 0.0], [1.0, 0.0], [2.0, 0.0], [0.0, 0.0]]
    assert ring_centroid(line) == pytest.approx((1.0, 0.0))


def test_bronze_rows_shape_and_dedupe() -> None:
    kept, _ = parse_response(json.dumps(RESPONSE).encode())
    seen = datetime(2026, 12, 15, tzinfo=UTC)
    rows = bronze_rows(kept + kept[:1], response_sha256="abc", seen_at=seen)
    assert len(rows) == 2
    way = rows[0]
    assert way[:4] == ("way", 101, "Ashburn DC1", "ExampleCo")
    assert json.loads(way[4])["type"] == "Polygon"
    assert json.loads(way[7])["building"] == "data_center"
    assert way[10] == way[11] == seen
    assert UPSERT_SQL.count("%s") == 1
    assert "PRIMARY KEY (osm_type, osm_id)" in CREATE_SQL


@pytest.mark.parametrize(
    "data",
    [
        b"not json",
        b'{"foo": 1}',
        b'{"elements": [], "remark": "runtime error: Query timed out"}',
    ],
)
def test_bad_responses_are_refused(data: bytes) -> None:
    with pytest.raises(OverpassError):
        parse_response(data)
