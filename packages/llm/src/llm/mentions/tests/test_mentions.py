"""Tests for llm.mentions (#3264): rule patterns, fuzzy gazetteer spelling, turn numbering and the loader rows."""

from __future__ import annotations

import json
from pathlib import Path

from llm.mentions import extract, load
from llm.mentions.gazetteer import Entry, Gazetteer, norm
from llm.mentions.patterns import pattern_spans


def _gz() -> Gazetteer:
    gz = Gazetteer()
    gz.add(Entry("Northport", norm("Northport"), "place", "northport_0152", 50_000))
    gz.add(Entry("Tuscaloosa County", norm("Tuscaloosa County"), "place", "tuscaloosa_county", 50_000))
    gz.add(Entry("Randall Woodfin", norm("Randall Woodfin"), "official", "p-1", 1))
    gz.add(Entry("Polaris Forge 1", norm("Polaris Forge 1"), "project", "polaris-forge-1", 5))
    return gz


def _kinds(text: str, gz: Gazetteer | None = None) -> set[tuple[str, str]]:
    return {(s.kind, s.text) for s in extract.extract_turn_text(text, gz or _gz(), None)}


def test_river_run_park_and_hotel_brand_come_through() -> None:
    got = _kinds("So the plan is a Hampton Inn beside River Run Park on Bell Road.")
    assert ("place", "River Run Park") in got
    assert ("organization", "Hampton Inn") in got
    assert ("road_address", "Bell Road") in got


def test_address_company_and_project() -> None:
    got = _kinds("Saraton, LLC owns 101 Seraton Drive, called Project Marvel.")
    assert ("road_address", "101 Seraton Drive") in got
    assert ("project", "Project Marvel") in got
    assert any(k == "organization" and t.startswith("Saraton") for k, t in got)


def test_fuzzy_spelling_keeps_verbatim_and_corrects_matched_text() -> None:
    spans = extract.extract_turn_text("Mayor Woodfen opened the hearing in Northpoort.", _gz(), None)
    by_kind = {s.kind: s for s in spans}
    assert by_kind["official"].text == "Woodfen" or by_kind["official"].matched_text == "Randall Woodfin"
    place = by_kind["place"]
    assert place.text == "Northpoort" and place.matched_text == "Northport" and place.matched_id == "northport_0152"


def test_small_town_one_word_names_are_not_matched_loosely() -> None:
    gz = Gazetteer()
    gz.add(Entry("Webb", norm("Webb"), "place", "webb", 11_000))
    assert not _kinds("Reverend Webb led the invocation.", gz)


def test_project_term_from_gazetteer() -> None:
    got = {(s.kind, s.matched_id) for s in extract.extract_turn_text("We toured Polaris Forge 1 last week.", _gz(), None)}
    assert ("project", "polaris-forge-1") in got


def test_transcript_keeps_turn_id_and_second(tmp_path: Path) -> None:
    f = tmp_path / "transcribe-20260101T000000Z.txt"
    f.write_text(
        "10 | s1:S1 | official | - | Welcome to Northport.\n"
        "95 | s1:S2 | public | - | I live near River Run Park, thanks.\n",
        encoding="utf-8",
    )
    doc = extract.extract_transcript("vid1", f, _gz(), None)
    by = {m["mention_text"]: m for m in doc["mentions"]}
    assert (by["Northport"]["turn_id"], by["Northport"]["start_seconds"]) == ("T1", 10)
    assert (by["River Run Park"]["turn_id"], by["River Run Park"]["start_seconds"]) == ("T2", 95)


def test_loader_rows(tmp_path: Path) -> None:
    doc = {
        "video_id": "v", "transcript_id": "t", "extracted_at": "2026-12-12T00:00:00+00:00",
        "mentions": [{"turn_id": "T1", "start_seconds": 3, "mention_text": "Jane Roe", "mention_norm": "jane roe",
                      "mention_kind": "person", "matched_id": None, "matched_text": None, "match_method": "ner", "score": 0.6}],
    }
    p = tmp_path / "v" / "mentions.json"
    p.parent.mkdir()
    p.write_text(json.dumps(doc), encoding="utf-8")
    rows = load.collect(tmp_path)
    assert rows[0]["mention_text"] == "Jane Roe"  # bronze keeps the whole name
    assert set(rows[0]) == set(load.COLS)


def test_stored_al_transcript_lists_project_road_company() -> None:
    folder = Path("data/cache/gemini_audio/u2u5LVKGJPk")
    tfile = extract.latest_transcript(folder) if folder.exists() else None
    if tfile is None:
        import pytest

        pytest.skip("stored transcript not on this machine")
    doc = extract.extract_transcript("u2u5LVKGJPk", tfile, _gz(), None)
    kinds = {m["mention_kind"] for m in doc["mentions"]}
    texts = {m["mention_text"] for m in doc["mentions"]}
    assert {"road_address", "organization"} <= kinds
    assert "Colossus X" in texts or "OpenAI" in texts
