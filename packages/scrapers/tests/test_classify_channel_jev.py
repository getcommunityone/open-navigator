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


def test_llm_run_keeps_existing_paid_verdicts(fake_jev, monkeypatch):
    monkeypatch.setattr(ccp, "load_seed_channels", lambda conn: set())
    monkeypatch.setattr(
        ccp, "load_channel_stats", lambda conn, sample_titles=30: [_stats("UC_old"), _stats("UC_new")]
    )
    monkeypatch.setattr(ccp, "classify_channel", lambda c: ccp.Verdict(None, None, "heuristic", 0.0, "u"))
    monkeypatch.setattr(ccp, "load_paid_verdicts", lambda conn: {"UC_old"})
    written = {}
    monkeypatch.setattr(
        ccp,
        "write_back",
        lambda conn, verdicts, preserve, dry_run: written.update(verdicts) or {"written": 0, "eligible": 0},
    )
    stats = ccp.classify(object(), dry_run=True, use_llm=True, llm_provider="jev")
    assert fake_jev.calls == 1  # only UC_new is asked
    assert stats["paid_kept"] == 1
    assert written["UC_new"].method == "jev"


def test_readjudicate_asks_again(fake_jev, monkeypatch):
    monkeypatch.setattr(ccp, "load_seed_channels", lambda conn: set())
    monkeypatch.setattr(ccp, "load_channel_stats", lambda conn, sample_titles=30: [_stats("UC_old")])
    monkeypatch.setattr(ccp, "classify_channel", lambda c: ccp.Verdict(None, None, "heuristic", 0.0, "u"))
    monkeypatch.setattr(ccp, "load_paid_verdicts", lambda conn: {"UC_old"})
    monkeypatch.setattr(ccp, "write_back", lambda conn, verdicts, preserve, dry_run: {"written": 0, "eligible": 0})
    ccp.classify(object(), dry_run=True, use_llm=True, readjudicate=True)
    assert fake_jev.calls == 1


def test_write_back_never_lets_heuristic_overwrite_paid_verdict():
    import inspect

    src = inspect.getsource(ccp.write_back)
    assert "EXCLUDED.classification_method IN ('jev', 'llm')" in src
    assert "NOT IN ('jev', 'llm')" in src


def test_recheck_junk_clears_only_confident_government(fake_jev, monkeypatch):
    chans = [_stats("UC_realgov", title="City of Boston"), _stats("UC_realjunk", title="Epic Horror")]
    monkeypatch.setattr(ccp, "load_seed_channels", lambda conn: set())
    monkeypatch.setattr(ccp, "load_channel_stats", lambda conn, sample_titles=30: chans)
    monkeypatch.setattr(ccp, "classify_channel", lambda c: ccp.Verdict(False, True, "heuristic", 0.8, "junk"))
    monkeypatch.setattr(ccp, "load_paid_verdicts", lambda conn: set())
    written = {}
    monkeypatch.setattr(
        ccp,
        "write_back",
        lambda conn, verdicts, preserve, dry_run: written.update(verdicts) or {"written": 0, "eligible": 0},
    )
    stats = ccp.classify(object(), dry_run=True, use_llm=True, recheck_junk=True)
    assert written["UC_realgov"].is_government is True and written["UC_realgov"].method == "jev"
    assert written["UC_realjunk"].is_junk is True and written["UC_realjunk"].method == "jev"
    assert stats["junk_cleared_gov"] == 1 and stats["junk_confirmed"] == 1


def test_no_recheck_without_flag(fake_jev, monkeypatch):
    monkeypatch.setattr(ccp, "load_seed_channels", lambda conn: set())
    monkeypatch.setattr(ccp, "load_channel_stats", lambda conn, sample_titles=30: [_stats("UC1")])
    monkeypatch.setattr(ccp, "classify_channel", lambda c: ccp.Verdict(False, True, "heuristic", 0.8, "junk"))
    monkeypatch.setattr(ccp, "load_paid_verdicts", lambda conn: set())
    monkeypatch.setattr(ccp, "write_back", lambda conn, verdicts, preserve, dry_run: {"written": 0, "eligible": 0})
    ccp.classify(object(), dry_run=True, use_llm=True)
    assert fake_jev.calls == 0


@pytest.mark.parametrize(
    "p, expected",
    [
        (0.92, (True, False)),
        (0.63, (None, None)),
        (0.50, (None, None)),
        (0.40, None),
        (0.10, (False, True)),
    ],
)
def test_recheck_junk_verdict_clear_band(p, expected):
    v = ccp.recheck_junk_verdict(p)
    if expected is None:
        assert v is None
    else:
        assert (v.is_government, v.is_junk) == expected
        assert v.method == "jev"
