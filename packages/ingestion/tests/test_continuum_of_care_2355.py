"""HUD Continuum of Care loader (#2355): records, paging, and stopping rules."""

import httpx
import pytest
from ingestion.hud import continuum_of_care as coc

SQUARE = {"type": "Polygon", "coordinates": [[[0, 0], [0, 1], [1, 1], [0, 0]]]}


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_area_record_cleans_spaces_and_needs_a_code_and_a_shape():
    feature = {"properties": {"COCNUM": "AR-503 ", "COCNAME": "Arkansas Balance of State  CoC", "STATE_NAME": "Arkansas"},
               "geometry": SQUARE}
    row = coc.area_record(feature, 1755631411617)
    assert (row["coc_code"], row["coc_name"]) == ("AR-503", "Arkansas Balance of State CoC")
    assert coc.area_record({**feature, "geometry": None}, None) is None
    assert coc.area_record({"properties": {"COCNAME": "x"}, "geometry": SQUARE}, None) is None


def test_parts_with_no_area_are_dropped_and_real_ones_kept():
    square = SQUARE["coordinates"][0]
    dot = [[5, 5]] * 4
    shape = {"type": "MultiPolygon", "coordinates": [[dot], [square, dot]]}
    assert coc.real_polygons(shape) == {"type": "MultiPolygon", "coordinates": [[square]]}
    assert coc.real_polygons({"type": "Polygon", "coordinates": [dot]}) is None


def test_contact_record_keeps_the_year_and_blanks_become_null():
    row = coc.contact_record({"properties": {"COCNUM": "XX-500", "PRIMARY_PHONE": " ", "YEAR": "2021"}})
    assert row["contact_year"] == "2021"
    assert row["phone"] is None


def test_paging_reads_every_page(monkeypatch):
    monkeypatch.setattr(coc, "DELAY_S", 0)
    total = coc.PAGE + 7

    def handler(request):
        start = int(request.url.params["resultOffset"])
        return httpx.Response(200, json={"features": [{"n": i} for i in range(start, min(start + coc.PAGE, total))]})

    assert len(list(coc.iter_features(_client(handler), coc.AREA_LAYER))) == total


@pytest.mark.parametrize("response", [httpx.Response(403), httpx.Response(429),
                                      httpx.Response(200, json={"error": {"code": 429}})])
def test_a_refusal_stops_at_once(response):
    calls = []

    def handler(request):
        calls.append(request)
        return response

    with pytest.raises(coc.SourceRefusedError):
        coc.get_json(_client(handler), coc.AREA_LAYER, {})
    assert len(calls) == 1


def test_a_short_list_is_never_saved():
    with pytest.raises(RuntimeError, match="nothing was saved"):
        coc.check_complete([1] * 12, [1] * 385)
