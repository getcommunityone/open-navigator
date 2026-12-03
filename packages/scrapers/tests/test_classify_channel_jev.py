"""#1637: Jev as the default adjudicator for channel classification (offline)."""
from __future__ import annotations

import sys
import types

import pytest
from scrapers.youtube import classify_channel_purpose as ccp


def _stats(cid: str = "UC1", title: str = "City of Testville") -> ccp.ChannelStats:
    return ccp.ChannelStats(
        channel_id=cid,
        total_videos=40,
        civic_videos=5,
        max_views=900,
        avg_views=120.0,
        sample_titles=["City Council Meeting", "Planning Board"],
        channel_title=title,
    )


@pytest.mark.parametrize(
    "p, expected",
    [
        (0.95, (True, False)),
        (0.85, (True, False)),
        (0.50, None),
        (0.15, (False, True)),
        (0.02, (False, True)),
        (None, None),
    ],
)
def test_verdict_from_probability_thresholds(p, expected):
    v = ccp.verdict_from_probability(p)
    if expected is None:
        assert v is None
    else:
        assert (v.is_government, v.is_junk) == expected
        assert v.method == "jev"
        assert 0.0 <= v.confidence <= 1.0


def test_channel_state_includes_title_counts_and_titles():
    s = ccp.channel_state(_stats())
    assert "City of Testville" in s and "Total videos: 40" in s and "- Planning Board" in s


class _FakeAnswer:
    def __init__(self, p):
        self.noul = p


class _FakeResp:
    def __init__(self, p):
        self.answers = {"is_government": _FakeAnswer(p)}


class _FakeJevClient:
    calls = 0

    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def system_one(self, *, state, questions):
        _FakeJevClient.calls += 1
        assert "is_government" in questions
        return _FakeResp(0.97 if "City of" in state else 0.03)


@pytest.fixture()
def fake_jev(monkeypatch):
    mod = types.ModuleType("llm.typesafe.client")
    mod.JevClient = _FakeJevClient
    mod.noul = lambda instructions: {"type": "noul", "instructions": instructions}
    monkeypatch.setitem(sys.modules, "llm.typesafe.client", mod)
    _FakeJevClient.calls = 0
    return _FakeJevClient


def test_adjudicate_uses_jev_by_default(fake_jev, monkeypatch):
    monkeypatch.setattr(ccp, "_llm_verdict", lambda c: pytest.fail("gemini must not be called"))
    out = ccp._adjudicate(
        [_stats("UC_gov"), _stats("UC_junk", title="Epic Horror Stories")],
        provider="jev",
        gov_threshold=0.85,
        nongov_threshold=0.15,
    )
    assert out["UC_gov"].is_government is True
    assert out["UC_junk"].is_junk is True
    assert fake_jev.calls == 2


def test_adjudicate_gemini_option(monkeypatch):
    seen = []
    monkeypatch.setattr(
        ccp, "_llm_verdict", lambda c: seen.append(c.channel_id) or ccp.Verdict(True, False, "llm", 0.7, "x")
    )
    out = ccp._adjudicate([_stats("UC1")], provider="gemini", gov_threshold=0.85, nongov_threshold=0.15)
    assert seen == ["UC1"] and out["UC1"].method == "llm"


def test_unknown_provider_rejected():
    with pytest.raises(ValueError):
        ccp._adjudicate([_stats()], provider="other", gov_threshold=0.85, nongov_threshold=0.15)


def test_classify_without_llm_makes_no_paid_calls(fake_jev, monkeypatch):
    monkeypatch.setattr(ccp, "load_seed_channels", lambda conn: set())
    monkeypatch.setattr(ccp, "load_channel_stats", lambda conn, sample_titles=30: [_stats()])
    monkeypatch.setattr(ccp, "write_back", lambda conn, verdicts, preserve, dry_run: {"written": 0, "eligible": 1})
    monkeypatch.setattr(ccp, "_llm_verdict", lambda c: pytest.fail("no paid call without --llm"))
    ccp.classify(object(), dry_run=True, use_llm=False)
    assert fake_jev.calls == 0
