"""Parks, bike paths and parking from bulk map files (#5847). DuckDB reads small local files; no network."""

import json
from datetime import UTC, datetime

import pytest
from ingestion.osm import outdoors as o

duckdb = pytest.importorskip("duckdb")
BOX = (-88.0, 33.0, -87.0, 34.0)
AT = datetime(2026, 12, 30, tzinfo=UTC)


@pytest.fixture
def con():
    c = duckdb.connect()
    try:
        c.execute("LOAD spatial")
    except duckdb.Error:
        pytest.skip("DuckDB's spatial extension isn't on this machine")
    return c


def _layer(name):
    return next(x for x in o.LAYERS if x.name == name)


def _infra(con, path):
    square = "POLYGON((-87.51 33.2,-87.5 33.2,-87.5 33.21,-87.51 33.21,-87.51 33.2))"
    con.execute(f"""COPY (
        SELECT id, {{'primary': name}} AS names, [{{'record_id': rec}}] AS sources, tags AS source_tags, class,
               {{'xmin': x, 'ymin': 33.2}} AS bbox, ST_GeomFromText('{square}') AS geometry
        FROM (VALUES
            ('a', 'River Deck', 'w1@4', MAP {{'capacity': '276', 'lit': 'yes'}}, 'parking', -87.51),
            ('b', NULL, 'n2@1', NULL::MAP(VARCHAR, VARCHAR), 'bicycle_parking', -87.51),
            ('c', NULL, 'w3@1', MAP {{'x': 'y'}}, 'bench', -87.51),
            ('d', NULL, 'w4@1', MAP {{'x': 'y'}}, 'parking', -70.0)
        ) t(id, name, rec, tags, class, x)) TO '{path}' (FORMAT parquet)""")


def test_parking_keeps_the_recorded_number_and_only_the_tags_used(con, tmp_path):
    _infra(con, tmp_path / "in.parquet")
    p = o.extract(
        con,
        _layer("parking"),
        "2026-12-16.0",
        tmp_path,
        url=str(tmp_path / "in.parquet"),
        box=BOX,
    )
    assert p.name == "outdoor-parking-2026-12-16.0.parquet"
    rows = o.bronze_rows(con.execute(f"SELECT * FROM read_parquet('{p}') ORDER BY source_id").fetchall(),
                         layer="parking", release="r", seen_at=AT)  # fmt: skip
    # the bench and the lot outside the box are not here
    assert [(r[1], r[2], r[4], r[5]) for r in rows] == [
        ("a", "parking", "River Deck", "w1"), ("b", "bike_parking", None, "n2"),
    ]  # fmt: skip
    assert (
        json.loads(rows[0][11]) == {"capacity": "276"} and json.loads(rows[1][11]) == {}
    )
    # 0.01 degree each way at 33.2 north: about 932 m by 1,109 m
    assert rows[0][8] == pytest.approx(1_034_000, rel=0.01)


def test_bike_paths_and_lanes(con, tmp_path):
    con.execute(f"""COPY (
        SELECT 'way' AS type, id, highway, NULL::VARCHAR AS name, NULL::VARCHAR AS access, bicycle, NULL::VARCHAR AS surface,
               cycleway, NULL::VARCHAR AS "cycleway:left", r AS "cycleway:right", {{'xmin': -87.5, 'ymin': 33.2}} AS bbox,
               ST_GeomFromText('LINESTRING(-87.5 33.2,-87.49 33.2)') AS geometry
        FROM (VALUES (1, 'cycleway', NULL, NULL, NULL), (2, 'path', 'designated', NULL, NULL), (3, 'path', 'yes', NULL, NULL),
                     (4, 'primary', NULL, NULL, 'lane'), (5, 'primary', NULL, 'shared_lane', NULL), (6, 'footway', NULL, NULL, NULL)
        ) t(id, highway, bicycle, cycleway, r)) TO '{tmp_path}/hw.parquet' (FORMAT parquet)""")
    p = o.extract(
        con, _layer("bikes"), "r", tmp_path, url=str(tmp_path / "hw.parquet"), box=BOX
    )
    rows = con.execute(
        f"SELECT source_id, kind, length_m, osm_ref FROM read_parquet('{p}') ORDER BY 1"
    ).fetchall()
    # a path bikes may only use, a painted arrow in a car lane and a sidewalk are not bike routes
    assert [r[:2] for r in rows] == [
        ("way/1", "bike_path"),
        ("way/2", "bike_path"),
        ("way/4", "bike_lane"),
    ]
    assert rows[0][2] == pytest.approx(932.4, abs=1) and rows[0][3] == "w1"


def test_a_finished_layer_is_not_read_again(tmp_path):
    done = tmp_path / "outdoor-parks-r.parquet"
    done.write_bytes(b"x")
    assert o.extract(None, _layer("parks"), "r", tmp_path) == done  # no connection used


def test_the_newest_release_is_read_from_the_listing():
    xml = "".join(
        f"<Prefix>release/{r}/</Prefix>"
        for r in ("2026-11-18.0", "2026-12-16.0", "2026-12-16.1")
    )
    assert o.newest_release(xml) == "2026-12-16.1"
    with pytest.raises(ValueError):
        o.newest_release("<ListBucketResult/>")


def test_a_place_with_no_point_is_left_out():
    row = ("overture", "a", "park", " ", None, None, None, None, None, None, None)
    assert o.bronze_rows([row], layer="parks", release="r", seen_at=AT) == []


def test_a_second_load_updates_and_never_removes():
    assert "ON CONFLICT (source, source_id, kind) DO UPDATE" in o.UPSERT_SQL
    assert "first_seen_at = " not in o.UPSERT_SQL
    assert "DELETE" not in (o.UPSERT_SQL + o.CREATE_SQL).upper().replace(
        "ON DELETE", ""
    )


class _Flaky:
    def __init__(self, errors):
        self.errors, self.calls = list(errors), 0

    def execute(self, sql):
        self.calls += 1
        if self.errors:
            raise RuntimeError(self.errors.pop(0))
        o.Path(sql.rsplit("TO '", 1)[1].split("'")[0]).write_bytes(b"x")


def test_a_passing_error_is_tried_again_and_a_refusal_is_not(tmp_path, monkeypatch):
    monkeypatch.setattr(o.time, "sleep", lambda s: None)
    con = _Flaky(["NoSuchBucket"])
    assert o.extract(con, _layer("parks"), "r", tmp_path).exists() and con.calls == 2
    refused = _Flaky(["HTTP 403 Forbidden", "x"])
    with pytest.raises(RuntimeError):
        o.extract(refused, _layer("parking"), "r", tmp_path)
    assert refused.calls == 1 and not (tmp_path / "outdoor-parking-r.parquet").exists()
