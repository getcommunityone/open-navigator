"""Parcel boundaries, PMTiles, licence tracking and the statewide source list (#2612). No network."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from scrapers.parcels import gaps, geometry, sources, tiles


class _Resp:
    def __init__(self, status: int, payload: dict | None = None):
        self.status_code = status
        self._payload = payload or {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class _Session:
    def __init__(self, responses: list[_Resp]):
        self.responses = list(responses)
        self.calls: list[dict] = []

    def get(self, url, params=None, timeout=None, headers=None):
        self.calls.append(
            {"url": url, "params": dict(params or {}), "headers": headers or {}}
        )
        return self.responses.pop(0)


def _feature(fid: int, **props) -> dict:
    return {
        "type": "Feature",
        "id": fid,
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[0, 0], [0, 1], [1, 1], [0, 0]]],
        },
        "properties": props,
    }


def test_bbox_around_is_centered_and_sized():
    xmin, ymin, xmax, ymax = geometry.bbox_around(33.0, -87.0, 1113.2)
    assert (xmin + xmax) / 2 == pytest.approx(-87.0)
    assert (ymin + ymax) / 2 == pytest.approx(33.0)
    assert ymax - ymin == pytest.approx(0.02, rel=1e-3)
    assert (
        xmax - xmin > ymax - ymin
    )  # longitude degrees are shorter away from the equator


def test_bbox_rejects_bad_points():
    with pytest.raises(ValueError):
        geometry.bbox_around(95, 0, 100)
    with pytest.raises(ValueError):
        geometry.bbox_around(33, -87, 0)


def test_fetch_pages_with_geometry_in_wgs84_and_identifies_itself():
    session = _Session(
        [
            _Resp(
                200,
                {"features": [_feature(1), _feature(2)], "exceededTransferLimit": True},
            ),
            _Resp(200, {"features": [_feature(3)]}),
        ]
    )
    feats = geometry.fetch_parcel_features(
        "https://gis.example.gov/arcgis/rest/services/Parcels/FeatureServer/0",
        bbox=(-87.1, 32.9, -86.9, 33.1),
        chunk_size=2,
        throttle_sec=0,
        session=session,
    )
    assert [f["id"] for f in feats] == [1, 2, 3]
    first = session.calls[0]
    assert first["url"].endswith("/FeatureServer/0/query")
    assert first["params"]["returnGeometry"] == "true"
    assert first["params"]["outSR"] == 4326
    assert first["params"]["f"] == "geojson"
    assert first["params"]["geometryType"] == "esriGeometryEnvelope"
    assert "open-navigator" in first["headers"]["User-Agent"]
    assert session.calls[1]["params"]["resultOffset"] == 2


@pytest.mark.parametrize("status", [403, 429])
def test_403_and_429_stop_without_retry(status):
    session = _Session([_Resp(status)])
    with pytest.raises(geometry.SourceRefusedError):
        geometry.fetch_parcel_features(
            "https://x.gov/FeatureServer/0", throttle_sec=0, session=session
        )
    assert len(session.calls) == 1


def test_download_dedupes_overlapping_sites_and_writes_sidecar(tmp_path: Path):
    session = _Session(
        [
            _Resp(200, {"features": [_feature(1), _feature(2)]}),
            _Resp(200, {"features": [_feature(2), _feature(3)]}),
        ]
    )
    out = tmp_path / "sites.geojson"
    n = geometry.download_boundaries(
        "https://x.gov/FeatureServer/0",
        out,
        points=[(33.0, -87.0), (33.001, -87.0)],
        radius_m=500,
        throttle_sec=0,
        session=session,
    )
    assert n == 3
    assert json.loads(out.read_text())["type"] == "FeatureCollection"
    side = json.loads(geometry.sidecar_path(out).read_text())
    assert side["feature_count"] == 3
    assert side["esri_endpoint"] == "https://x.gov/FeatureServer/0"
    assert side["republish_allowed"] == "unknown"
    assert side["license_status"] == "unknown"
    assert len(side["bbox"]) == 2


def test_points_csv_reads_lat_lon(tmp_path: Path):
    p = tmp_path / "pts.csv"
    p.write_text("name,latitude,longitude\na,33.1,-87.5\nb,,\nc,34,-86\n")
    assert geometry.read_points_csv(p) == [(33.1, -87.5), (34.0, -86.0)]


def test_cli_refuses_unfiltered_whole_layer(tmp_path: Path):
    with pytest.raises(SystemExit):
        geometry.main(
            [
                "--url",
                "https://x.gov/FeatureServer/0",
                "-o",
                str(tmp_path / "a.geojson"),
            ]
        )


def test_public_properties_keep_only_safe_fields():
    props = {
        "PARCELID": "12-3",
        "SITUS_ADDR": "1 Main St",
        "ACRES": 2.5,
        "OWNER_NAME": "Jane Doe",
        "TOTAL_VAL": 9,
    }
    assert tiles.public_properties(props) == {
        "parcel_id": "12-3",
        "situs_address": "1 Main St",
        "acreage": 2.5,
    }


def _write_input(tmp_path: Path, name: str, republish: str | None) -> Path:
    path = tmp_path / name
    geometry.write_geojson(
        [_feature(1, OWNER_NAME="Jane Doe", PARCELID="9")],
        path,
        source={
            "esri_endpoint": "https://x.gov/FeatureServer/0",
            "republish_allowed": republish or "unknown",
        },
    )
    return path


def test_public_build_refuses_sources_not_cleared(tmp_path: Path):
    ok = _write_input(tmp_path, "ok.geojson", "yes")
    bad = _write_input(tmp_path, "bad.geojson", "unknown")
    tiles.check_publishable([ok])
    with pytest.raises(tiles.NotPublishableError, match="bad.geojson"):
        tiles.check_publishable([ok, bad])
    nosidecar = tmp_path / "raw.geojson"
    nosidecar.write_text(json.dumps({"type": "FeatureCollection", "features": []}))
    with pytest.raises(tiles.NotPublishableError, match="raw.geojson"):
        tiles.check_publishable([nosidecar])


def test_public_copy_drops_owner(tmp_path: Path):
    path = _write_input(tmp_path, "ok.geojson", "yes")
    copy = tiles.write_public_copy([path], tmp_path)
    props = json.loads(copy.read_text())["features"][0]["properties"]
    assert props == {"parcel_id": "9"}


def test_tippecanoe_command_shape(tmp_path: Path):
    cmd = tiles.tippecanoe_command(
        [tmp_path / "a.geojson"], tmp_path / "out.pmtiles", min_zoom=11, max_zoom=15
    )
    assert cmd[:3] == ["tippecanoe", "-o", str(tmp_path / "out.pmtiles")]
    assert ["-l", "parcels"] == cmd[3:5]
    assert "-Z" in cmd and "11" in cmd and "-z" in cmd and "15" in cmd
    assert cmd[-1] == str(tmp_path / "a.geojson")


def test_state_source_list_covers_every_state_once():
    rows = sources.load_state_sources()
    codes = [r["state_code"] for r in rows]
    assert len(codes) == 51 and len(set(codes)) == 51
    assert all(r["license_status"] and r["republish_allowed"] for r in rows)
    by = {r["state_code"]: r for r in rows}
    assert by["AL"]["statewide_status"] == "no"
    assert by["WI"]["statewide_status"] == "yes"
    county_only = {r["state_code"] for r in sources.county_by_county_states(rows)}
    assert "AL" in county_only and "WI" not in county_only
    assert all(r["statewide_url"] for r in rows if r["statewide_status"] == "yes")


def test_gaps_lists_counties_without_endpoints(tmp_path: Path):
    oa = tmp_path / "oa" / "al"
    oa.mkdir(parents=True)
    (oa / "jefferson.json").write_text(
        json.dumps(
            {
                "coverage": {"county": "Jefferson"},
                "layers": {"parcels": [{"data": "u"}]},
            }
        )
    )
    (oa / "mobile.json").write_text(
        json.dumps(
            {"coverage": {"county": "Mobile"}, "layers": {"addresses": [{"data": "u"}]}}
        )
    )
    seeds = tmp_path / "seeds"
    seeds.mkdir()
    (seeds / "al_manual_overrides.json").write_text(
        json.dumps([{"county": "Tuscaloosa", "esri_endpoint": "u"}])
    )
    gaz = tmp_path / "counties.csv"
    with gaz.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["USPS", "GEOID", "NAME"])
        for geoid, name in [
            ("01073", "Jefferson County"),
            ("01097", "Mobile County"),
            ("01125", "Tuscaloosa County"),
            ("01001", "Autauga County"),
        ]:
            w.writerow(["AL", geoid, name])
        w.writerow(["GA", "13121", "Fulton County"])
    missing = gaps.missing_counties(
        "AL", oa_root=tmp_path / "oa", gazetteer=gaz, seeds_dir=seeds
    )
    assert [m["county"] for m in missing] == ["Mobile County", "Autauga County"]
