"""CDC PLACES county CSV parser (#3112): a tiny inline sample, no network."""

from __future__ import annotations

from datetime import datetime, timezone

from ingestion.cdc import places

SAMPLE = (
    '"year","stateabbr","statedesc","locationname","datasource","category","measure","data_value_unit",'
    '"data_value_type","data_value","data_value_footnote_symbol","data_value_footnote","low_confidence_limit",'
    '"high_confidence_limit","totalpopulation","totalpop18plus","locationid","categoryid","measureid",'
    '"datavaluetypeid","short_question_text","geolocation"\n'
    '"2023","AL","Alabama","Autauga","BRFSS","Prevention","Current lack of health insurance among adults aged 18-64 years",'
    '"%","Crude prevalence","8.8",,,"6.9","11.2","60342","46253","01001","PREVENT","ACCESS2","CrdPrv","Health Insurance","POINT (-86.6 32.5)"\n'
    '"2023","XX","Nowhere","Empty","BRFSS","Prevention","m","%","Crude prevalence",,"*","Suppressed",,,"10","8","99999",'
    '"PREVENT","ACCESS2","CrdPrv","Health Insurance",\n'
    '"2023","XX","Nowhere","NoId","BRFSS","Prevention","m","%","Crude prevalence","1",,,,,"10","8",,"PREVENT","ACCESS2","CrdPrv","H",\n'
)
NOW = datetime(2026, 12, 10, tzinfo=timezone.utc)


def test_parse_csv_keeps_text_and_nulls():
    recs = places.parse_csv(SAMPLE, "u", NOW)
    assert len(recs) == 2  # the row with no locationid is dropped
    a = recs[0]
    assert (a["location_id"], a["measure_id"], a["data_value_type_id"]) == ("01001", "ACCESS2", "CrdPrv")
    assert (a["data_value"], a["low_confidence_limit"], a["high_confidence_limit"]) == ("8.8", "6.9", "11.2")
    assert a["release"] == "places-2025" and a["source_url"] == "u" and a["fetched_at"] == NOW
    b = recs[1]
    assert b["data_value"] is None and b["data_value_footnote_symbol"] == "*"


def test_source_url_is_filtered_to_one_measure():
    url = places.source_url("ACCESS2", "CrdPrv")
    assert "measureid=ACCESS2" in url and "datavaluetypeid=CrdPrv" in url and "swc5-untb" in url
