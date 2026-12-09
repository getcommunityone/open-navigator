"""#2709: the Nominatim client follows the usage policy; no live calls."""

import httpx
import pytest
from ingestion.geocode.nominatim import NominatimBlocked, NominatimGeocoder


def _geocoder(handler, sleeps=None):
    sleeps = sleeps if sleeps is not None else []
    return NominatimGeocoder(
        transport=httpx.MockTransport(handler), sleep=sleeps.append, clock=lambda: 0.0
    )


def test_match_returns_point_and_sends_policy_params():
    seen = []

    def handler(req: httpx.Request):
        seen.append(req)
        return httpx.Response(
            200,
            json=[
                {
                    "lat": "33.5",
                    "lon": "-86.8",
                    "display_name": "1 A St",
                    "address": {"state": "Alabama"},
                }
            ],
        )

    g = _geocoder(handler)
    r = g.geocode("1 A St, Birmingham, AL")
    assert (r.latitude, r.longitude, r.display_name, r.state) == (
        33.5,
        -86.8,
        "1 A St",
        "Alabama",
    )
    q = seen[0].url.params
    assert q["format"] == "jsonv2" and q["countrycodes"] == "us" and q["limit"] == "1"
    assert "open-navigator" in seen[0].headers["user-agent"]


def test_no_match_is_none():
    assert (
        _geocoder(lambda req: httpx.Response(200, json=[])).geocode("nowhere") is None
    )


@pytest.mark.parametrize("code", [403, 429])
def test_block_stops_the_pass(code):
    with pytest.raises(NominatimBlocked):
        _geocoder(lambda req: httpx.Response(code)).geocode("x")


def test_requests_are_spaced_at_least_a_second():
    sleeps: list[float] = []
    g = _geocoder(lambda req: httpx.Response(200, json=[]), sleeps)
    g.geocode("a")
    g.geocode("b")
    assert len(sleeps) == 1 and sleeps[0] >= 1.0
