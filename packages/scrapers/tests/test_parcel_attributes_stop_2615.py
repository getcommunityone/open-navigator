"""The attribute harvester stops on 403/429 and names itself (#2615). No network."""

from __future__ import annotations

import pytest
from scrapers.parcels import extract_parcel_attributes as epa
from scrapers.parcels.geometry import SourceRefusedError


class _Resp:
    def __init__(self, status: int, payload: dict | None = None):
        self.status_code = status
        self._payload = payload or {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError(f"HTTP {self.status_code}")


class _Session:
    def __init__(self, responses: list[_Resp]):
        self.responses = list(responses)
        self.calls: list[dict] = []

    def get(self, url, params=None, timeout=None, headers=None):
        self.calls.append(
            {"url": url, "params": dict(params or {}), "headers": headers or {}}
        )
        return self.responses.pop(0)


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    monkeypatch.setattr(epa.time, "sleep", lambda _s: None)


LAYER = "https://gis.example.gov/arcgis/rest/services/Parcels/FeatureServer/0"


@pytest.mark.parametrize("status", [403, 429])
def test_refusal_stops_after_one_request(status):
    session = _Session([_Resp(status)] * 5)
    with pytest.raises(SourceRefusedError, match=str(status)):
        epa.extract_parcel_attributes(LAYER, session=session)
    assert len(session.calls) == 1


def test_requests_name_open_navigator():
    session = _Session([_Resp(200, {"features": [{"attributes": {"PIN": "1"}}]})])
    df = epa.extract_parcel_attributes(LAYER, session=session, chunk_size=10)
    assert list(df["PIN"]) == ["1"]
    assert "open-navigator" in session.calls[0]["headers"]["User-Agent"]


def test_server_error_still_retries_then_succeeds():
    session = _Session([_Resp(503), _Resp(200, {"features": []})])
    df = epa.extract_parcel_attributes(LAYER, session=session)
    assert df.empty
    assert len(session.calls) == 2


@pytest.mark.parametrize("status", [403, 429])
def test_field_listing_stops_on_refusal(status):
    session = _Session([_Resp(status)])
    with pytest.raises(SourceRefusedError):
        epa.fetch_layer_field_names(LAYER + "/query", session=session)
    assert len(session.calls) == 1
    assert "open-navigator" in session.calls[0]["headers"]["User-Agent"]
