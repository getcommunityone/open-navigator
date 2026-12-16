"""#2327: a place's Commons photo and its credit, from cached Wikidata results and the Commons API. No network, no DB.

The API answer below is shaped like the Commons API's (formatversion 2); the files, people and places are made up.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from ingestion.wikidata import place_images as pi

FP = "https://commons.wikimedia.org/wiki/Special:FilePath/"


def test_file_name_from_url_decodes_and_drops_prefix() -> None:
    assert (
        pi.file_name_from_url(FP + "Main_Street%2C_Exampleville.jpg")
        == "Main Street, Exampleville.jpg"
    )
    assert pi.file_name_from_url(FP + "File:Banner_x.jpg") == "Banner x.jpg"
    assert pi.file_name_from_url(None) is None


def test_banner_first_then_main_image() -> None:
    both = {
        "wikidata_id": "Q1",
        "page_banner_image": FP + "B.jpg",
        "official_image_url": FP + "M.jpg",
    }
    only_main = {"wikidata_id": "Q2", "official_image_url": FP + "M.jpg"}
    assert (
        pi.pick_file(both).source_property == "P948"
        and pi.pick_file(both).file_name == "B.jpg"
    )
    assert pi.pick_file(only_main).source_property == "P18"
    assert pi.pick_file({"wikidata_id": "Q3"}) is None
    assert pi.pick_file({"official_image_url": FP + "M.jpg"}) is None  # no Wikidata id


def test_query_url_asks_for_credit_fields_and_a_1600px_thumb() -> None:
    q = parse_qs(urlparse(pi.query_url(["A b.jpg", "C.jpg"])).query)
    assert q["titles"] == ["File:A b.jpg|File:C.jpg"]
    assert q["iiurlwidth"] == ["1600"] and "extmetadata" in q["iiprop"][0]
    with pytest.raises(ValueError):
        pi.query_url([f"{i}.jpg" for i in range(51)])


API = {
    "query": {
        "normalized": [{"from": "File:A_b.jpg", "to": "File:A b.jpg"}],
        "pages": [
            {
                "title": "File:A b.jpg",
                "imageinfo": [
                    {
                        "thumburl": "https://upload.wikimedia.org/thumb/a/ab/A_b.jpg/1600px-A_b.jpg",
                        "url": "https://upload.wikimedia.org/a/ab/A_b.jpg",
                        "descriptionurl": "https://commons.wikimedia.org/wiki/File:A_b.jpg",
                        "width": 4000,
                        "height": 2000,
                        "extmetadata": {
                            "Artist": {
                                "value": '<a href="//commons.wikimedia.org/wiki/User:Ex">Ex Ample</a> &amp; co'
                            },
                            "LicenseShortName": {"value": "CC BY-SA 4.0"},
                            "LicenseUrl": {
                                "value": "https://creativecommons.org/licenses/by-sa/4.0"
                            },
                        },
                    }
                ],
            },
            {"title": "File:Gone.jpg", "missing": True},
            {
                "title": "File:Pd.jpg",
                "imageinfo": [
                    {
                        "url": "https://upload.wikimedia.org/p/pd/Pd.jpg",
                        "descriptionurl": "https://commons.wikimedia.org/wiki/File:Pd.jpg",
                        "width": 800,
                        "height": 600,
                        "extmetadata": {
                            "Credit": {"value": "Own work"},
                            "UsageTerms": {"value": "Public domain"},
                        },
                    }
                ],
            },
        ],
    }
}


def test_parse_imageinfo_reads_credit_licence_and_size() -> None:
    got = pi.parse_imageinfo(API)
    assert set(got) == {"A b.jpg", "Pd.jpg"}  # the missing file is left out
    a = got["A b.jpg"]
    assert a.credit_author == "Ex Ample & co"  # HTML link reduced to its words
    assert a.license == "CC BY-SA 4.0" and a.license_url.endswith("/by-sa/4.0")
    assert a.width == 4000 and a.image_url.endswith("1600px-A_b.jpg")
    pd = got["Pd.jpg"]
    assert (
        pd.credit_author == "Own work"
        and pd.license == "Public domain"
        and pd.license_url is None
    )


def test_resolve_batches_and_drops_files_commons_lacks() -> None:
    places = [
        pi.PlaceFile("Q1", "Exampleville", "AL", "city", None, "1", "P948", "A b.jpg"),
        pi.PlaceFile("Q2", "Sampleton", "AL", "city", None, "2", "P18", "Gone.jpg"),
    ]
    urls: list[str] = []

    def fake(url: str) -> Any:
        urls.append(url)
        return API

    pairs = pi.resolve(places, get_json=fake, sleep=lambda s: None)
    assert [p.wikidata_id for p, _ in pairs] == ["Q1"] and len(urls) == 1


def test_resolve_stops_on_a_block() -> None:
    def blocked(url: str) -> Any:
        raise pi.Blocked("Commons answered 429")

    with pytest.raises(pi.Blocked):
        pi.resolve(
            [pi.PlaceFile("Q1", None, None, None, None, None, "P18", "A.jpg")],
            get_json=blocked,
        )


def test_iter_cached_places_reads_the_downloader_cache(tmp_path) -> None:
    d = tmp_path / "AL"
    d.mkdir()
    (d / "wikidata_enrichment_city.json").write_text(
        json.dumps(
            {
                "jurisdiction_type": "city",
                "rows": [
                    {
                        "wikidata_id": "Q1",
                        "item_label": "Exampleville",
                        "gnis_id": "1",
                        "official_image_url": FP + "M.jpg",
                    },
                    {"wikidata_id": "Q2", "item_label": "No photo"},
                ],
            }
        ),
        encoding="utf-8",
    )
    got = list(pi.iter_cached_places(tmp_path, ["al"]))
    assert [
        (p.wikidata_id, p.state_code, p.jurisdiction_type, p.source_property)
        for p in got
    ] == [("Q1", "AL", "city", "P18")]
    assert list(pi.iter_cached_places(tmp_path, ["GA"])) == []


class _Conn:
    def __init__(self) -> None:
        self.executed: list[tuple[str, Any]] = []
        self.commits = 0

    def cursor(self):
        conn = self

        class _Cur:
            def __enter__(self):
                return self

            def __exit__(self, *a: object) -> None:
                return None

            def execute(self, sql: str, params: Any = None) -> None:
                conn.executed.append((sql, params))

        return _Cur()

    def commit(self) -> None:
        self.commits += 1


def test_upsert_writes_one_row_per_place() -> None:
    conn = _Conn()
    pairs = pi.resolve(
        [
            pi.PlaceFile(
                "Q1", "Exampleville", "AL", "city", None, "1", "P948", "A b.jpg"
            )
        ],
        get_json=lambda u: API,
    )
    assert pi.upsert(conn, pairs, fetched_at=datetime(2026, 12, 15, tzinfo=UTC)) == 1
    row = conn.executed[1][1]
    assert (
        row["wikidata_id"] == "Q1"
        and row["license"] == "CC BY-SA 4.0"
        and row["source_property"] == "P948"
    )
    assert "PRIMARY KEY (wikidata_id)" in conn.executed[0][0]
