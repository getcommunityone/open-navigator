"""CDC PLACES ZIP-area level (#3117): the zcta level fetches the ZCTA release into its own bronze table. No network."""

from __future__ import annotations

from datetime import UTC, datetime

from ingestion.cdc import places

ZCTA_SAMPLE = (
    '"year","locationname","datasource","category","measure","data_value_unit","data_value_type","data_value",'
    '"low_confidence_limit","high_confidence_limit","totalpop18plus","totalpopulation","geolocation","locationid",'
    '"categoryid","measureid","datavaluetypeid","short_question_text"\n'
    '"2023","01001","BRFSS","Prevention","Current lack of health insurance among adults aged 18-64 years","%",'
    '"Crude prevalence","4.5","3.8","5.3","14019","16984","POINT (-72.6 42.1)","01001","PREVENT","ACCESS2","CrdPrv",'
    '"Health Insurance"\n'
)
NOW = datetime(2026, 12, 18, tzinfo=UTC)


def test_zcta_url_uses_the_zcta_release():
    url = places.source_url("ACCESS2", "CrdPrv", "zcta")
    assert (
        "qnzd-25i4" in url
        and "measureid=ACCESS2" in url
        and "datavaluetypeid=CrdPrv" in url
    )
    assert "swc5-untb" in places.source_url(
        "ACCESS2", "CrdPrv"
    )  # county stays the default


def test_zcta_rows_parse_without_a_state():
    recs = places.parse_csv(ZCTA_SAMPLE, "u", NOW)
    assert len(recs) == 1
    r = recs[0]
    assert (r["location_id"], r["data_value"], r["low_confidence_limit"]) == (
        "01001",
        "4.5",
        "3.8",
    )
    assert r["state_abbr"] is None and r["state_desc"] is None


def test_zcta_has_its_own_table_and_cache():
    assert places.LEVELS["zcta"]["table"] == "bronze.bronze_cdc_places_zcta"
    assert (
        places.cache_path("ACCESS2", "CrdPrv", "zcta").name
        == "places_zcta_2025_access2_crude.csv"
    )
    assert (
        places.cache_path("ACCESS2", "CrdPrv").name
        == "places_county_2025_access2_crude.csv"
    )
    assert (
        "bronze.bronze_cdc_places_zcta"
        in places.ddl("bronze.bronze_cdc_places_zcta")[1]
    )
    assert places.DDL == places.ddl()
