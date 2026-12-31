"""erd: dbt schema.yml -> data-dictionary ERDs, a full view and an entity view in one arrangement."""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path

import pytest
from erd import build, build_model, read_models, write
from erd.dictionary import area_slug, area_summary, entity_columns, for_area

SCHEMA = """
version: 2
models:
  - name: jurisdictions
    description: One row per jurisdiction.
    columns:
      - name: jurisdiction_id
        data_type: text
        description: Primary key.
        constraints: [{type: not_null}, {type: primary_key}]
      - name: state_code
        data_type: text
        description: Two-letter state.
  - name: bills
    description: One row per bill.
    constraints:
      - type: foreign_key
        columns: [jurisdiction_id]
        to: ref('jurisdictions')
        to_columns: [jurisdiction_id]
    columns:
      - name: bill_uid
        data_type: text
        description: Primary key.
        constraints: [{type: primary_key}]
      - name: jurisdiction_id
        data_type: text
        description: The bill's jurisdiction.
      - name: title
        data_type: text
        description: The bill's title.
  - name: event_meeting
    description: One row per meeting.
    columns:
      - name: event_meeting_id
        data_type: text
        constraints: [{type: primary_key}]
      - name: jurisdiction_id
        data_type: text
        constraints:
          - type: foreign_key
            to: ref('jurisdictions')
            to_columns: [jurisdiction_id]
      - name: outside_id
        data_type: text
        constraints:
          - type: foreign_key
            to: ref('not_read_here')
            to_columns: [id]
  - name: browse_transcript_count
    description: One row per entity type.
    columns:
      - name: entity_type
        data_type: text
        constraints: [{type: primary_key}]
"""


@pytest.fixture()
def model(tmp_path: Path):
    (tmp_path / "_schema.yml").write_text(SCHEMA)
    return build_model(read_models([tmp_path]), page_columns=2)


def test_reads_keys_relationships_areas_and_kinds(model):
    assert set(model.TABLES) == {"jurisdictions", "bills", "event_meeting", "browse_transcript_count"}
    keys = {c.name: c.key for c in model.TABLES["bills"].columns}
    assert keys == {"bill_uid": "PK", "jurisdiction_id": "FK", "title": ""}
    meeting = {c.name: c.key for c in model.TABLES["event_meeting"].columns}
    assert meeting["jurisdiction_id"] == "FK" and meeting["outside_id"] == "", "a key to a model not read is left out"
    pairs = {(r.parent, r.child, r.child_cols) for r in model.RELATIONSHIPS}
    assert pairs == {("jurisdictions", "bills", ("jurisdiction_id",)),
                     ("jurisdictions", "event_meeting", ("jurisdiction_id",))}
    areas = {title: tables for title, _, tables in model.GROUPS}
    assert areas["Jurisdictions"] == ["jurisdictions"] and areas["Bills and policy"] == ["bills"]
    assert areas["Events and meetings"] == ["event_meeting"] and areas["Browse and reports"] == ["browse_transcript_count"]
    # this repo names tables by entity, never fact/dimension (CLAUDE.md)
    assert model.KINDS == {"jurisdictions": "entity", "bills": "event", "event_meeting": "event",
                           "browse_transcript_count": "summary"}


def test_the_entity_view_keeps_the_arrangement_and_drops_the_details(model):
    full, entity = build(model), build(model, entity=True)
    for title, _, tables in model.GROUPS:
        order = [sorted(tables, key=lambda t, d=d: (round(d.tables[t][1]), d.tables[t][0])) for d in (full, entity)]
        assert order[0] == order[1], title
    assert [a[0] < b[0] for a, b in pairwise(full.areas)] == [a[0] < b[0] for a, b in pairwise(entity.areas)]
    assert sum(w * h for *_, w, h in entity.areas) < sum(w * h for *_, w, h in full.areas)
    assert entity.columns["bills"] == [c.name for c in entity_columns(model, "bills")] == ["bill_uid", "jurisdiction_id"]
    xml = entity.xml("t")
    assert "EVENT table" in xml and "ENTITY table" in xml and "FACT" not in xml and "DIMENSION" not in xml
    assert "The bill's title" in full.xml("t") and "The bill's title" not in xml   # meanings only in the full view


def test_lines_are_right_angled_and_never_cross_a_table(model):
    for d in (build(model), build(model, entity=True)):
        assert len(d.routes) == len(model.RELATIONSHIPS)
        for route in d.routes:
            for (x1, y1), (x2, y2) in pairwise(route):
                assert x1 == x2 or y1 == y2
                lo_x, hi_x, lo_y, hi_y = min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)
                for rx, ry, rw, rh in d.obstacles:
                    assert not (lo_x < rx + rw - 1 and hi_x > rx + 1 and lo_y < ry + rh - 1 and hi_y > ry + 1)


def test_write_gives_a_full_and_an_entity_file(model, tmp_path):
    paths = write("marts", model, None, tmp_path / "out", per_area=False)
    assert [p.name for p in paths] == ["marts_full.drawio", "marts_entity.drawio"]
    assert all("<mxfile" in p.read_text() and "Legend" in p.read_text() for p in paths)


def test_write_per_area_one_pair_per_subject_area_and_drops_cross_area_lines(model, tmp_path):
    assert area_slug("People and organizations (MDM)") == "people_and_organizations_mdm"
    paths = write("marts", model, None, tmp_path / "out")
    names = {p.name for p in paths}
    assert "marts_jurisdictions_entity.drawio" in names and "marts_jurisdictions_full.drawio" in names
    assert "marts_bills_and_policy_entity.drawio" in names
    assert "marts_full.drawio" not in names
    bills = for_area(model, "Bills and policy")
    assert set(bills.TABLES) == {"bills"} and bills.RELATIONSHIPS == [], "FK to jurisdictions is another area"


def test_area_summary_counts_tables_rows_and_primary_keys(model):
    stats = {"jurisdictions": {"rows": 1200, "pk": True}, "bills": {"rows": 30, "pk": False}}
    assert area_summary(model, stats, ["jurisdictions"]) == (1, 1200, 1)
    assert area_summary(model, stats, ["bills"]) == (1, 30, 0), "Postgres's answer beats the dbt declaration"
    assert area_summary(model, stats, ["event_meeting"]) == (1, None, 1), "unmeasured: no total, declared PK"
    assert area_summary(model, {}, ["jurisdictions", "bills"]) == (2, None, 2)


def test_measured_counts_show_in_headers_and_area_titles_and_gaps_stay_gaps(model):
    stats = {"jurisdictions": {"rows": 1200, "pk": True}}
    model.STATS_NOTE = "row counts: exact count(*) of the gold tables, measured 2026-11-18 19:00 UTC"
    xml = build(model, stats).xml("t")
    assert "1,200 rows" in xml and "1 table · 1,200 rows · 1 of 1 with a primary key" in xml.replace("&lt;", "<")
    assert "measured 2026-11-18 19:00 UTC" in xml
    assert "rows not measured yet" in xml, "a table with no count says so; it is never shown as 0"
    assert "rows not measured yet" in build(model).xml("t") and "1,200 rows" not in build(model).xml("t")


def test_open_data_is_drawn_beside_the_gold_it_copies(tmp_path):
    """--select and --sources-of draw the open data picture (#5964)."""
    from erd.__main__ import main

    marts = Path(__file__).resolve().parents[3] / "dbt_project/models/marts"
    main(["--models", str(marts / "_schema_open_data.yml"), str(marts / "_schema_governing_body.yml"), "--out", str(tmp_path),
          "--name", "x", "--one-canvas", "--sources-of", "Open data",
          "--select", "governing_body", "us_local_jurisdictions_portals", "us_local_governing_bodies"])
    drawn = (tmp_path / "x_entity.drawio").read_text()
    assert ">Gold" in drawn or "Gold&lt;br" in drawn
    assert "Open data" in drawn and "body_membership" not in drawn
