"""USA Structures loader for data center building outlines (#2557)."""

from __future__ import annotations

import json

import httpx
from ingestion.data_centers import structures as st


def _feature(uuid: str | None = "u-1", geom_type: str = "Polygon", **props) -> dict:
    p = {
        "UUID": uuid,
        "BUILD_ID": 42,
        "OCC_CLS": "Industrial",
        "PRIM_OCC": "High Technology",
        "SQFEET": 54660.2,
        "HEIGHT": 12.5,
        "PROP_ST": "OH",
        "IMAGE_DATE": 1609459200000,  # 2021-01-01 UTC
        "PROP_ADDR": "  ",
    } | props
    ring = [[-83.0, 40.1], [-83.0, 40.2], [-82.9, 40.2], [-83.0, 40.1]]
    return {
        "type": "Feature",
        "properties": p,
        "geometry": {"type": geom_type, "coordinates": [ring]},
    }


def test_structure_rows_types_dates_and_blanks() -> None:
    rows = st.structure_rows([_feature()])
    assert len(rows) == 1
    r = rows[0]
    assert (
        r[0] == "u-1"
        and r[1] == 42
        and r[2] == "Industrial"
        and r[3] == "High Technology"
    )
    assert r[5] == 54660.2 and r[6] == 12.5 and r[9] == "OH"
    assert r[7] is None  # blank address becomes null
    assert r[13] == "2021-01-01"
    assert json.loads(r[17])["UUID"] == "u-1"
    assert json.loads(r[18])["type"] == "Polygon"


def test_features_without_uuid_or_polygon_are_skipped() -> None:
    feats = [
        _feature(uuid=None),
        _feature(uuid="u-2", geom_type="Point"),
        {"properties": {"UUID": "u-3"}},
    ]
    assert st.structure_rows(feats) == []


def test_query_asks_for_buildings_near_the_point_as_geojson() -> None:
    q = st.query_params(40.1164586, -83.0017691, 150)
    assert q["geometry"] == "-83.0017691,40.1164586"
    assert q["distance"] == "150" and q["units"] == "esriSRUnit_Meter"
    assert q["inSR"] == "4326" and q["outSR"] == "4326" and q["f"] == "geojson"
    assert "UUID" in q["outFields"] and "OCC_CLS" in q["outFields"]


class _Fetcher:
    """Answers queued responses; records sleeps instead of sleeping."""

    def __init__(self, responses: list[httpx.Response]) -> None:
        self.responses = responses
        self.slept: list[float] = []

    def get_api(self, url: str, *, params=None, headers=None) -> httpx.Response:
        r = self.responses.pop(0)
        r.request = httpx.Request("GET", url)
        return r

    def sleep(self, s: float) -> None:
        self.slept.append(s)


def test_fetch_near_backs_off_on_a_rate_limit_then_returns_features() -> None:
    ok = httpx.Response(
        200, json={"type": "FeatureCollection", "features": [_feature()]}
    )
    f = _Fetcher([httpx.Response(429), ok])
    feats = st.fetch_near(f, 40.1, -83.0, 150)  # type: ignore[arg-type]
    assert len(feats) == 1 and f.slept == [30]


def test_fetch_near_raises_an_arcgis_error_after_retries() -> None:
    err = {"error": {"code": 400, "message": "Invalid query"}}
    f = _Fetcher([httpx.Response(200, json=err) for _ in range(2)])
    try:
        st.fetch_near(f, 40.1, -83.0, 150, retries=1)  # type: ignore[arg-type]
    except RuntimeError as e:
        assert "Invalid query" in str(e)
    else:
        raise AssertionError("expected RuntimeError")
