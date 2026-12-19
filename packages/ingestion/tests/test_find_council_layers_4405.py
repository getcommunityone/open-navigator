"""Unit tests for the read-only council district layer finder (#4405)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from ingestion.law_areas import find_council_layers as fcl


def test_build_search_query_includes_city_state_and_feature_service() -> None:
    q = fcl.build_search_query("Tuscaloosa", "AL")
    assert "Tuscaloosa" in q
    assert "council district" in q
    assert 'type:"Feature Service"' in q


def test_pick_field_prefers_council_district_sql_names() -> None:
    assert fcl.pick_field(["OBJECTID", "NAME", "DISTRICT_ID", "Shape__Area"], fcl.DISTRICT_FIELD_PRIORITY) == "DISTRICT_ID"
    assert fcl.pick_field(["OBJECTID", "COUNCILMEMBER", "REP_NAME"], fcl.MEMBER_FIELD_PRIORITY) == "REP_NAME"
    assert fcl.pick_field(["OBJECTID", "WARD"], fcl.DISTRICT_FIELD_PRIORITY) == "WARD"
    assert fcl.pick_field(["OBJECTID", "OTHER"], fcl.MEMBER_FIELD_PRIORITY) is None


def test_matches_city_owner_requires_city_and_government_signal() -> None:
    assert fcl.matches_city_owner(
        place_name="Tuscaloosa",
        state_code="AL",
        website_url="https://www.tuscaloosa.com/",
        owner="cityoftuscaloosa",
        access_info="City of Tuscaloosa",
        copyright_text="",
        title="Tuscaloosa Council Districts",
        service_url="https://services1.arcgis.com/abc/arcgis/rest/services/Tuscaloosa_Admin/FeatureServer/0",
    )
    assert not fcl.matches_city_owner(
        place_name="Mobile",
        state_code="AL",
        website_url="https://www.cityofmobile.org/",
        owner="random_hobbyist",
        access_info="",
        copyright_text="",
        title="Council Districts Map",
        service_url="https://services.arcgis.com/xyz/FeatureServer/0",
    )


def test_is_council_layer_name_filters_out_non_council_layers() -> None:
    assert fcl.is_council_layer_name("Tuscaloosa Administrative Areas", "City Council Districts")
    assert fcl.is_council_layer_name("City Wards", "Wards")
    assert not fcl.is_council_layer_name("Tuscaloosa Administrative Areas", "School Board Districts")
    assert not fcl.is_council_layer_name("Tuscaloosa Administrative Areas", "Historic District")
    assert not fcl.is_council_layer_name("Tuscaloosa Administrative Areas", "Zoning")


def test_find_for_place_inspects_polygon_layer_and_counts_features() -> None:
    svc = "https://services1.arcgis.com/DADy/arcgis/rest/services/Tuscaloosa_Admin/FeatureServer"

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "sharing/rest/search" in url:
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": "item1",
                            "title": "Tuscaloosa Council Districts",
                            "owner": "CityOfTuscaloosa",
                            "accessInformation": "City of Tuscaloosa",
                            "url": svc,
                        },
                        {
                            "id": "item2",
                            "title": "Tuscaloosa School Districts",
                            "owner": "other",
                            "url": f"{svc}_School",
                        },
                    ]
                },
            )
        if url.startswith(f"{svc}/0/query"):
            return httpx.Response(200, json={"count": 7})
        if url.startswith(f"{svc}/0"):
            return httpx.Response(
                200,
                json={
                    "name": "City Council Districts",
                    "geometryType": "esriGeometryPolygon",
                    "copyrightText": "City of Tuscaloosa, AL",
                    "fields": [
                        {"name": "OBJECTID"},
                        {"name": "district_id"},
                        {"name": "rep_name"},
                        {"name": "district_email"},
                    ],
                },
            )
        if url.startswith(svc):
            return httpx.Response(
                200,
                json={
                    "layers": [
                        {"id": 0, "name": "City Council Districts"},
                        {"id": 1, "name": "City Limits"},
                    ]
                },
            )
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        hits = fcl.find_for_place(
            client,
            jurisdiction_id="tuscaloosa_0177256",
            place_name="Tuscaloosa",
            state_code="AL",
            website_url="https://www.tuscaloosa.com/",
            already_seeded=True,
            delay=0.0,
        )
    assert len(hits) == 1
    c = hits[0]
    assert c.layer_url == f"{svc}/0"
    assert c.feature_count == 7
    assert c.district_field == "district_id"
    assert c.member_field == "rep_name"
    assert c.email_field == "district_email"
    assert c.owner_match is True
    assert c.already_seeded is True
    table = fcl.format_candidates(hits)
    assert "Tuscaloosa, AL [seeded]" in table
    assert "7" in table
    assert json.loads(json.dumps({"url": c.layer_url}))["url"] == f"{svc}/0"


def test_seeded_council_jurisdictions_reads_repo_seed() -> None:
    seed = Path(__file__).resolve().parents[3] / "dbt_project" / "seeds" / "law_area_boundary_layer.csv"
    assert "tuscaloosa_0177256" in fcl.seeded_council_jurisdictions(seed)
