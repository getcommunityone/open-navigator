"""#3978: OpenStreetMap venues and parks from a local extract, classified offline (no network, no database)."""

from __future__ import annotations

import json
import sys
import types
from datetime import UTC, datetime

import pytest
from ingestion.osm import entertainment_locations as el


@pytest.mark.parametrize(
    ("tags", "kind"),
    [
        ({"name": "X", "amenity": "music_venue"}, "music_venue"),
        ({"name": "X", "amenity": "concert_hall"}, "music_venue"),
        ({"name": "X", "amenity": "theatre", "theatre:type": "amphi"}, "music_venue"),
        (
            {"name": "X", "amenity": "theatre", "theatre:genre": "concert;opera"},
            "music_venue",
        ),
        (
            {"name": "X", "amenity": "theatre", "theatre:type": "live_music"},
            "music_venue",
        ),
        ({"name": "X", "amenity": "theatre"}, None),
        ({"name": "X", "amenity": "theatre", "theatre:genre": "drama"}, None),
        ({"name": "X", "leisure": "stadium"}, "arena_or_stadium"),
        ({"name": "X", "building": "stadium"}, "arena_or_stadium"),
        ({"name": "X", "amenity": "arena"}, "arena_or_stadium"),
        ({"name": "X", "leisure": "park"}, "park"),
        ({"name": "X", "amenity": "music_venue", "leisure": "stadium"}, "music_venue"),
        ({"leisure": "park"}, None),
        ({"name": "  ", "leisure": "park"}, None),
        ({"name": "X", "leisure": "park", "access": "private"}, None),
        ({"name": "X", "leisure": "playground"}, None),
    ],
)
def test_classify(tags, kind):
    assert el.classify(tags) == kind


SQUARE = [[0, 0], [2, 0], [2, 2], [0, 2], [0, 0]]


def feat(fid, tags, geometry):
    return {"type": "Feature", "id": fid, "properties": tags, "geometry": geometry}


def test_point_and_centroid():
    assert el.feature_point({"type": "Point", "coordinates": [-86.8, 33.5]}) == (
        -86.8,
        33.5,
    )
    lon, lat = el.feature_point({"type": "Polygon", "coordinates": [SQUARE]})
    assert (round(lon, 6), round(lat, 6)) == (1.0, 1.0)
    assert (
        el.feature_point({"type": "Polygon", "coordinates": [[[0, 0], [1, 1]]]}) is None
    )
    assert el.feature_point(None) is None


@pytest.mark.parametrize(
    ("fid", "ref"),
    [
        ("w123", ("way", 123)),
        ("n5", ("node", 5)),
        ("r9", ("relation", 9)),
        ("way/7", ("way", 7)),
        ("a246", ("way", 123)),
        ("a247", ("relation", 123)),
    ],
)
def test_id_forms(fid, ref):
    assert el._osm_ref({"id": fid}) == ref


def test_place_row_id_url_tags():
    row = el.place_row(
        feat(
            "w42",
            {
                "name": " Hall ",
                "amenity": "concert_hall",
                "junk": "x",
                "addr:state": "AL",
            },
            {"type": "Polygon", "coordinates": [SQUARE]},
        )
    )
    assert row["entertainment_location_id"] == "osm:way/42"
    assert row["source_url"] == "https://www.openstreetmap.org/way/42"
    assert row["name"] == "Hall"
    assert row["tags"] == {
        "name": " Hall ",
        "amenity": "concert_hall",
        "addr:state": "AL",
    }
    assert (row["latitude"], row["longitude"]) == (
        pytest.approx(1.0),
        pytest.approx(1.0),
    )


def test_unnamed_and_state_filter():
    pt = {"type": "Point", "coordinates": [1, 2]}
    assert el.place_row(feat("n1", {"leisure": "park"}, pt)) is None
    tags = {"name": "P", "leisure": "park", "addr:state": "AL"}
    assert el.place_row(feat("n1", tags, pt), state="al") is not None
    assert el.place_row(feat("n1", tags, pt), state="GA") is None


def _write_collection(tmp_path):
    pt = {"type": "Point", "coordinates": [-86.8, 33.5]}
    feats = [
        feat("n1", {"name": "A", "leisure": "park"}, pt),
        feat("n2", {"leisure": "park"}, pt),
        feat(
            "w3",
            {"name": "B", "amenity": "music_venue"},
            {"type": "Polygon", "coordinates": [SQUARE]},
        ),
        feat("n1", {"name": "A2", "leisure": "park"}, pt),
    ]
    p = tmp_path / "x.geojson"
    p.write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
    s = tmp_path / "x.geojsonseq"
    s.write_text("\n".join("\x1e" + json.dumps(f) for f in feats))
    return p, s


def test_readers_dedupe(tmp_path):
    for path in _write_collection(tmp_path):
        places = el.build_places(el.iter_features(path))
        assert sorted(p["entertainment_location_id"] for p in places) == [
            "osm:node/1",
            "osm:way/3",
        ]
        assert {p["name"] for p in places} == {"A2", "B"}


class FakeCursor:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, *a):
        self.log.append(("execute", sql))


class FakeConn:
    def __init__(self):
        self.log = []
        self.committed = False

    def cursor(self):
        return FakeCursor(self.log)

    def commit(self):
        self.committed = True


def test_writer_creates_table_and_upserts(monkeypatch):
    calls = []
    extras = types.ModuleType("psycopg2.extras")
    extras.execute_values = lambda cur, sql, rows, page_size=None: calls.append(
        (sql, rows)
    )
    monkeypatch.setitem(sys.modules, "psycopg2", types.ModuleType("psycopg2"))
    monkeypatch.setitem(sys.modules, "psycopg2.extras", extras)
    place = el.place_row(
        feat(
            "n1",
            {"name": "A", "leisure": "park"},
            {"type": "Point", "coordinates": [1, 2]},
        )
    )
    rows = el.bronze_rows(
        [place],
        extract_name="x",
        extract_sha256="h",
        seen_at=datetime(2026, 12, 16, tzinfo=UTC),
    )
    conn = FakeConn()
    assert el.write_rows(conn, rows) == 1
    assert (
        "CREATE TABLE IF NOT EXISTS bronze.bronze_osm_entertainment_location"
        in conn.log[0][1]
    )
    assert calls[0][0] == el.UPSERT_SQL
    assert conn.committed
    assert "ON CONFLICT (osm_type, osm_id)" in el.UPSERT_SQL


def test_dry_run_writes_nothing(tmp_path, monkeypatch):
    path, _ = _write_collection(tmp_path)

    def boom(*a, **k):
        raise AssertionError("dry run must not connect")

    monkeypatch.setitem(sys.modules, "psycopg2", types.SimpleNamespace(connect=boom))
    assert el.main(["--extract", str(path)]) == 0
    assert el.main(["--extract", str(tmp_path / "missing.geojson")]) == 2


def test_one_state_is_never_written(tmp_path, monkeypatch):
    """dbt shows only the newest load, so writing one state would take every other state off the map."""
    path = tmp_path / "x.geojsonseq"
    path.write_text("", encoding="utf-8")
    monkeypatch.setattr(
        el, "write_rows", lambda *a: pytest.fail("wrote a partial load")
    )
    assert el.main(["--extract", str(path), "--state", "AL", "--write"]) == 2
