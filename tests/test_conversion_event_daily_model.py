"""The conversion_event_daily mart reads only the identity-free bronze columns (#2297, step 6)."""

from pathlib import Path

import yaml

from api.routes.conversion_events import EVENT_ATTRIBUTES

ROOT = Path(__file__).resolve().parents[1] / "dbt_project" / "models"
IDENTITY_WORDS = ("name", "email", "phone", "address", "ip", "letter", "stance")


def _model() -> dict:
    doc = yaml.safe_load((ROOT / "marts" / "_schema_conversion_event_daily.yml").read_text())
    return doc["models"][0]


def test_source_is_declared():
    doc = yaml.safe_load((ROOT / "staging" / "_sources_conversion_event.yml").read_text())
    assert doc["sources"][0]["tables"][0]["name"] == "bronze_conversion_event"


def test_grain_columns_come_from_the_closed_attribute_list():
    cols = {c["name"] for c in _model()["columns"]}
    grain = cols - {"conversion_event_daily_id", "event_date", "state", "event_count"}
    assert grain <= set(EVENT_ATTRIBUTES)


def test_no_identity_column_and_primary_key_declared():
    model = _model()
    for c in model["columns"]:
        assert c["name"] not in IDENTITY_WORDS
    pk = [c for c in model["columns"] if any(k["type"] == "primary_key" for k in c.get("constraints", []))]
    assert [c["name"] for c in pk] == ["conversion_event_daily_id"]
    assert model["constraints"][0]["to"] == "ref('jurisdictions')"
