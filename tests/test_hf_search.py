"""Offline tests for api.routes.hf_search pooling, validation, and TTL caching."""
from __future__ import annotations

import httpx
import pytest

from api.routes import hf_search


@pytest.fixture(autouse=True)
def _reset_hf_search():
    hf_search.clear_caches()
    hf_search.close_http_client()
    yield
    hf_search.clear_caches()
    hf_search.close_http_client()


def _install_mock_transport(monkeypatch, handler):
    calls: list[httpx.Request] = []

    def _wrapped(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        return handler(req)

    client = httpx.Client(transport=httpx.MockTransport(_wrapped))
    monkeypatch.setattr(hf_search, "_get_http_client", lambda: client)
    return calls


def test_http_client_is_reused_across_calls():
    c1 = hf_search._get_http_client()
    c2 = hf_search._get_http_client()
    assert c1 is c2
    hf_search.close_http_client()
    c3 = hf_search._get_http_client()
    assert c3 is not c1


@pytest.mark.parametrize("bad_limit", [0, -5, 101, True, False])
def test_limit_validation_rejects_out_of_bounds(bad_limit):
    with pytest.raises(ValueError, match="limit"):
        hf_search.search_hf_dataset("CommunityOne/ds", "water", limit=bad_limit)
    with pytest.raises(ValueError, match="limit"):
        hf_search.search_contacts_hf("mayor", state="MA", limit=bad_limit)
    with pytest.raises(ValueError, match="limit"):
        hf_search.search_organizations_hf("clinic", state="MA", limit=bad_limit)
    with pytest.raises(ValueError, match="limit"):
        hf_search.search_jurisdictions_hf("boston", limit=bad_limit)


@pytest.mark.parametrize("bad_state", ["", "M", "MASS", "M1", "../etc"])
def test_state_validation_rejects_invalid_codes(bad_state: str):
    with pytest.raises(ValueError, match="state"):
        hf_search.search_contacts_hf("mayor", state=bad_state)
    with pytest.raises(ValueError, match="state"):
        hf_search.search_organizations_hf("clinic", state=bad_state)


def test_jurisdiction_type_validation():
    with pytest.raises(ValueError, match="jurisdiction_type"):
        hf_search.search_jurisdictions_hf("boston", jurisdiction_type="planets")


def test_is_dataset_indexed_caches_and_does_not_poison_on_error(monkeypatch):
    calls = {"n": 0}

    def _handler(_req: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"search": True})

    _install_mock_transport(monkeypatch, _handler)

    assert hf_search.is_dataset_indexed("CommunityOne/test-ds") is False
    assert hf_search.is_dataset_indexed("CommunityOne/test-ds") is True
    assert hf_search.is_dataset_indexed("CommunityOne/test-ds") is True
    assert calls["n"] == 2


def test_search_hf_dataset_caches_until_ttl_expires(monkeypatch):
    clock = {"t": 100.0}
    monkeypatch.setattr(hf_search.time, "monotonic", lambda: clock["t"])

    requests = _install_mock_transport(
        monkeypatch,
        lambda _req: httpx.Response(200, json={"rows": [{"row": {"name": "Alice"}}]}),
    )

    r1 = hf_search.search_hf_dataset("CommunityOne/ds", "alice", limit=5)
    r2 = hf_search.search_hf_dataset("CommunityOne/ds", "alice", limit=5)
    assert r1 == [{"name": "Alice"}]
    assert r2 == [{"name": "Alice"}]
    assert len(requests) == 1

    clock["t"] += hf_search._SEARCH_CACHE_TTL_S + 1.0
    r3 = hf_search.search_hf_dataset("CommunityOne/ds", "alice", limit=5)
    assert r3 == [{"name": "Alice"}]
    assert len(requests) == 2


def test_search_contacts_hf_does_not_mutate_cached_rows(monkeypatch):
    def _handler(req: httpx.Request) -> httpx.Response:
        ds = req.url.params["dataset"]
        if "local-officials" in ds:
            return httpx.Response(200, json={"rows": [{"row": {"name": "Mayor Bob"}}]})
        return httpx.Response(200, json={"rows": [{"row": {"name": "Officer Sue"}}]})

    _install_mock_transport(monkeypatch, _handler)

    contacts = hf_search.search_contacts_hf("bob", state=" MA ", limit=5)
    assert contacts == [
        {"name": "Mayor Bob", "source": "local_officials"},
        {"name": "Officer Sue", "source": "nonprofit_officers"},
    ]

    raw = hf_search.search_hf_dataset(
        f"{hf_search.HF_ORGANIZATION}/states-ma-contacts-local-officials",
        "bob",
        limit=5,
    )
    assert raw == [{"name": "Mayor Bob"}]
    assert "source" not in raw[0]


def test_search_cache_evicts_oldest_when_full(monkeypatch):
    monkeypatch.setattr(hf_search, "_SEARCH_CACHE_MAX_ENTRIES", 2)
    requests = _install_mock_transport(
        monkeypatch,
        lambda req: httpx.Response(200, json={"rows": [{"row": {"q": req.url.params["query"]}}]}),
    )

    hf_search.search_hf_dataset("CommunityOne/ds", "q1", limit=1)
    hf_search.search_hf_dataset("CommunityOne/ds", "q2", limit=1)
    hf_search.search_hf_dataset("CommunityOne/ds", "q3", limit=1)
    assert len(requests) == 3

    # q1 was evicted; q3 is still cached
    hf_search.search_hf_dataset("CommunityOne/ds", "q3", limit=1)
    assert len(requests) == 3
    hf_search.search_hf_dataset("CommunityOne/ds", "q1", limit=1)
    assert len(requests) == 4
