"""ingestion.shelters.open_data: ArcGIS GeoJSON parsing and bronze rows (#2310)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from ingestion.shelters import open_data as od

SEED = (
    Path(__file__).resolve().parents[3]
    / "dbt_project/seeds/shelter_open_data_layer.csv"
)


def test_parse_features_and_transfer_limit():
    doc = {
        "type": "FeatureCollection",
        "features": [{"id": 1}, "junk"],
        "exceededTransferLimit": True,
    }
    feats, more = od.parse_features(json.dumps(doc))
    assert feats == [{"id": 1}] and more is True
    feats, more = od.parse_features(json.dumps({"features": [], "properties": {}}))
    assert feats == [] and more is False


def test_parse_rejects_errors_and_html():
    with pytest.raises(od.StopFetching):
        od.parse_features("<html>no</html>")
    with pytest.raises(od.StopFetching):
        od.parse_features(
            json.dumps({"error": {"code": 400, "message": "Invalid query"}})
        )
    with pytest.raises(od.StopFetching):
        od.parse_features(json.dumps({"type": "FeatureCollection"}))


def test_feature_id_prefers_geojson_id_then_objectid():
    assert od.feature_id({"id": 7, "properties": {"OBJECTID": 9}}, 0) == "7"
    assert od.feature_id({"properties": {"OBJECTID": 9}}, 0) == "9"
    assert od.feature_id({"properties": {"FID": 3}}, 0) == "3"
    assert od.feature_id({"properties": {}}, 4) == "pos-4"


def test_bronze_rows_keep_properties_and_geometry():
    now = datetime.now(UTC)
    feats = [
        {
            "id": 1,
            "properties": {"NAME": "Shelter A"},
            "geometry": {"type": "Point", "coordinates": [-76.6, 39.3]},
        },
        {"id": 2, "properties": {"NAME": "No point"}, "geometry": None},
    ]
    rows = od.bronze_rows("baltimore", feats, start=0, seen_at=now)
    assert [r[1] for r in rows] == ["1", "2"]
    assert json.loads(rows[0][2])["NAME"] == "Shelter A"
    assert json.loads(rows[0][3])["type"] == "Point"
    assert rows[1][3] is None


def test_query_params_ask_for_wgs84_geojson():
    p = od.query_params(2000)
    assert p["f"] == "geojson" and p["outSR"] == 4326 and p["resultOffset"] == 2000
    assert (
        od.query_url("https://x/FeatureServer/0/") == "https://x/FeatureServer/0/query"
    )


def test_seed_layers_are_well_formed():
    layers = od.read_layers(SEED)
    assert layers, "seed lists no arcgis layers"
    ids = [ly["layer_id"] for ly in layers]
    assert len(ids) == len(set(ids))
    for ly in layers:
        assert ly["layer_url"].startswith("https://")
        assert ly["withhold_location"] in ("true", "false")
        assert len(ly["state_code"]) == 2
