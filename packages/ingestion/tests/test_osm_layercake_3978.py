"""The U.S. extract from OpenStreetMap US's bulk file (#3978): no network, no DuckDB."""

import json
from datetime import UTC, datetime

from ingestion.osm import entertainment_locations as el
from ingestion.osm import layercake as lc

TS = datetime(2026, 12, 3, tzinfo=UTC)


def _row(osm_type, osm_id, name, lon, lat, ts=TS, **tags):
    return (osm_type, osm_id, name, lon, lat, *(tags.get(t) for t in lc.TAGS), ts)


class _Con:
    def __init__(self, rows):
        self.rows, self.calls = rows, []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        return self

    def fetchall(self):
        return self.rows


ROWS = [
    _row("way", 1, "Piedmont Park", -84.3738, 33.7851, leisure="park"),
    _row("node", 2, "Andrews Amphitheater", -157.8, 21.3, amenity="theatre"),
    _row("way", 3, "Fox Theatre", -84.3857, 33.7726, amenity="theatre"),
    _row("way", 4, "No point", None, None, leisure="park"),
]


def test_the_extract_reads_as_the_loader_expects(tmp_path):
    con = _Con(ROWS)
    path, count = lc.extract(tmp_path, url="x.parquet", con=con)
    assert path.name == "entertainment-us-20261203.geojsonseq" and count == 3
    assert con.calls[0][1] == ["x.parquet", -180.0, -64.0, 17.5, 72.0]
    places = el.build_places(el.iter_features(path))
    assert [(p["entertainment_location_id"], p["location_kind"]) for p in places] == [
        ("osm:way/1", "park"),
        (
            "osm:node/2",
            "music_venue",
        ),  # its name says amphitheater; the plain theatre is left out
    ]
    assert places[0]["longitude"] == -84.3738 and places[0]["latitude"] == 33.7851


def test_an_empty_tag_is_left_out():
    props = json.loads(json.dumps(lc.to_feature(ROWS[0])))["properties"]
    assert props == {"name": "Piedmont Park", "leisure": "park"}


def test_an_empty_answer_writes_nothing(tmp_path):
    class Empty(_Con):
        pass

    import pytest

    with pytest.raises(ValueError):
        lc.extract(tmp_path, con=Empty([]))
    assert list(tmp_path.iterdir()) == []
