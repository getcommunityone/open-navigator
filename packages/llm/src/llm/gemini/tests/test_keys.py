"""Free keys first each day, then paid (#3127). A faked HTTP client and fake SDK clients: no real API call."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from llm.gemini import audio_extract as ae
from llm.gemini import genai_text_client as gtc
from llm.gemini import keys

LA = ZoneInfo("America/Los_Angeles")
DAILY_BODY = json.dumps(
    {
        "error": {
            "code": 429,
            "status": "RESOURCE_EXHAUSTED",
            "message": "Quota exceeded for metric: "
            "generate_content_free_tier_requests, limit: 500, quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier",
        }
    }
)
MINUTE_BODY = json.dumps(
    {
        "error": {
            "code": 429,
            "status": "RESOURCE_EXHAUSTED",
            "message": "quotaId: "
            "GenerateRequestsPerMinutePerProjectPerModel-FreeTier. Please retry in 20s",
        }
    }
)
CREDIT_BODY = (
    '{"error": {"code": 402, "message": "Your prepayment credits are depleted"}}'
)


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    for i in range(1, 11):
        monkeypatch.delenv(f"GEMINI_API_KEY_{i}", raising=False)
        monkeypatch.delenv(f"GEMINI_KEY_TIER_{i}", raising=False)
    for var in (
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEYS",
        "GEMINI_USE_TIER",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("GEMINI_KEY_STATE_FILE", str(tmp_path / "state.json"))
    monkeypatch.setenv("LLM_USAGE_LOG_DIR", str(tmp_path / "usage"))
    # 1 paid, 2 untagged (paid), 3 free, 5 free.
    for i, (val, tier) in {
        1: ("v1", "paid"),
        2: ("v2", None),
        3: ("v3", "free"),
        5: ("v5", "free"),
    }.items():
        monkeypatch.setenv(f"GEMINI_API_KEY_{i}", val)
        if tier:
            monkeypatch.setenv(f"GEMINI_KEY_TIER_{i}", tier)
    keys.reset_for_tests()
    yield tmp_path
    keys.reset_for_tests()


def names(refs):
    return [r.name for r in refs]


# --------------------------------------------------------------------------- order and state
def test_free_keys_come_first_then_paid_each_in_number_order():
    refs = keys.ordered_keys()
    assert names(refs) == [
        "GEMINI_API_KEY_3",
        "GEMINI_API_KEY_5",
        "GEMINI_API_KEY_1",
        "GEMINI_API_KEY_2",
    ]
    assert [r.tier for r in refs] == [
        "free",
        "free",
        "paid",
        "paid",
    ]  # untagged counts as paid
    assert "v3" not in repr(refs) and refs[0].value == "v3"


def test_audio_extract_uses_the_same_order():
    assert [n for n, _ in ae._api_keys()][:2] == [
        "GEMINI_API_KEY_3",
        "GEMINI_API_KEY_5",
    ]


def test_set_aside_key_is_skipped_until_the_reset_and_persists(env):
    now = datetime(2026, 12, 10, 22, 0, tzinfo=LA)
    until = keys.next_reset(now)
    assert until == datetime(2026, 12, 11, 0, 0, tzinfo=LA)
    keys.mark_exhausted("GEMINI_API_KEY_3", until, keys.REASON_DAILY)
    assert names(keys.available_keys(now))[0] == "GEMINI_API_KEY_5"
    # A second process sees the file, not this process's memory.
    keys.reset_for_tests()
    assert "GEMINI_API_KEY_3" not in names(keys.available_keys(now))
    saved = json.loads((env / "state.json").read_text())
    assert saved == {
        "keys": {
            "GEMINI_API_KEY_3": {"reason": "daily_quota", "until": until.isoformat()}
        }
    }
    assert "v3" not in (env / "state.json").read_text()
    # After the reset the key is back, free first.
    assert (
        names(keys.available_keys(until + timedelta(minutes=1)))[0]
        == "GEMINI_API_KEY_3"
    )


def test_missing_or_corrupt_state_file_is_empty(env):
    assert len(keys.available_keys()) == 4
    (env / "state.json").write_text("{not json")
    assert len(keys.available_keys()) == 4
    (env / "state.json").write_text('{"keys": [1, 2]}')
    assert len(keys.available_keys()) == 4
    keys.mark_exhausted(
        "GEMINI_API_KEY_1", keys.next_reset(datetime.now(LA)), "no_credit"
    )  # rewrites a corrupt file
    assert "GEMINI_API_KEY_1" in json.loads((env / "state.json").read_text())["keys"]


def test_next_reset_is_midnight_pacific_across_daylight_saving():
    assert keys.next_reset(datetime(2026, 3, 7, 23, 0, tzinfo=LA)) == datetime(
        2026, 3, 8, 0, 0, tzinfo=LA
    )
    assert keys.next_reset(datetime(2026, 3, 8, 12, 0, tzinfo=LA)).hour == 0


@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (429, DAILY_BODY, "daily_quota"),
        (429, MINUTE_BODY, "per_minute"),  # names free tier but only per minute
        (429, "RESOURCE_EXHAUSTED: quota on the free_tier", "daily_quota"),
        (429, "RESOURCE_EXHAUSTED: 1500 requests per day", "daily_quota"),
        (429, "too many requests", "per_minute"),
        (402, CREDIT_BODY, "no_credit"),
        (429, "RESOURCE_EXHAUSTED: out of credit", "no_credit"),
        (200, "{}", None),
        (500, "boom", None),
    ],
)
def test_classify_failure(status, body, kind):
    assert keys.classify_failure(status, body) == kind


# --------------------------------------------------------------------------- audio_extract loop
class FakeHttp:
    """Answers ``httpx.post`` per key value from a script; records the order keys were tried."""

    def __init__(self, script):
        self.script = {k: list(v) for k, v in script.items()}
        self.tried = []

    def post(self, url, headers, json=None, timeout=None):
        key = headers["x-goog-api-key"]
        self.tried.append(key)
        status, text = self.script[key].pop(0)
        return SimpleNamespace(
            status_code=status,
            text=text,
            json=lambda: {"id": "int-1", "status": "completed", "outputs": []},
        )


class Pending:
    def sent(self):
        pass

    def settled(self, **kw):
        pass


def _run_audio(monkeypatch, fake):
    monkeypatch.setattr(ae.httpx, "post", fake.post)
    monkeypatch.setattr(ae.time, "sleep", lambda s: fake.tried.append(f"sleep{s}"))
    resp, name, _key, _t0 = ae.post_with_free_keys_first({}, Pending())
    return {"resp": resp, "used": name}


def test_http_loop_free_first_then_daily_moves_on_and_persists(monkeypatch, env):
    fake = FakeHttp(
        {"v3": [(429, DAILY_BODY)], "v5": [(402, CREDIT_BODY)], "v1": [(200, "{}")]}
    )
    assert _run_audio(monkeypatch, fake)["used"] == "GEMINI_API_KEY_1"
    assert fake.tried == ["v3", "v5", "v1"]  # free keys before the paid one
    saved = json.loads((env / "state.json").read_text())["keys"]
    assert saved["GEMINI_API_KEY_3"]["reason"] == "daily_quota"
    assert saved["GEMINI_API_KEY_5"]["reason"] == "no_credit"
    # A second pass (another process) does not touch the keys already set aside.
    keys.reset_for_tests()
    fake2 = FakeHttp({"v1": [(200, "{}")]})
    assert _run_audio(monkeypatch, fake2)["used"] == "GEMINI_API_KEY_1"
    assert fake2.tried == ["v1"]


def test_http_loop_per_minute_waits_and_retries_the_same_key(monkeypatch):
    fake = FakeHttp({"v3": [(429, MINUTE_BODY), (200, "{}")]})
    assert _run_audio(monkeypatch, fake)["used"] == "GEMINI_API_KEY_3"
    assert fake.tried == ["v3", f"sleep{ae.MINUTE_WAIT_SECONDS}", "v3"]
    assert keys.set_aside() == {}


def test_http_loop_all_keys_set_aside_stops_cleanly(monkeypatch):
    fake = FakeHttp({k: [(429, DAILY_BODY)] for k in ("v3", "v5", "v1", "v2")})
    out = _run_audio(monkeypatch, fake)
    assert out == {"resp": None, "used": None}
    assert fake.tried == ["v3", "v5", "v1", "v2"]
    assert keys.all_set_aside_message().startswith("Every Gemini key is set aside:")
    assert "v1" not in keys.all_set_aside_message()
    assert (
        _run_audio(monkeypatch, fake)["resp"] is None and len(fake.tried) == 4
    )  # nothing sent the second time


def test_http_loop_other_errors_are_returned_not_skipped(monkeypatch):
    fake = FakeHttp({"v3": [(500, "boom")]})
    out = _run_audio(monkeypatch, fake)
    assert out["resp"].status_code == 500 and out["used"] == "GEMINI_API_KEY_3"
    assert keys.set_aside() == {}


# --------------------------------------------------------------------------- text client (SDK fakes)
class FakeSdkError(Exception):
    def __init__(self, code, body):
        super().__init__(f"{code} {body}")
        self.code = code


def _sdk_fixture(monkeypatch, script):
    sent = []

    def client_for(value):
        def send(*a, **k):
            sent.append(value)
            step = script[value].pop(0)
            if isinstance(step, Exception):
                raise step
            return step

        return SimpleNamespace(models=SimpleNamespace(generate_content=send))

    monkeypatch.setattr(gtc, "_client_for", client_for)
    return sent


def _send(client):
    return client.models.generate_content(), None


def test_text_client_free_first_daily_429_moves_to_next_key_and_names_the_key(
    monkeypatch,
):
    sent = _sdk_fixture(
        monkeypatch,
        {
            "v3": [FakeSdkError(429, DAILY_BODY)],
            "v5": [("ok", None)],
            "v1": [],
            "v2": [],
        },
    )
    refs = keys.ordered_keys()
    used = {}
    out = gtc._generate_free_first(refs, _send, used)
    assert out == (("ok", None), None)
    assert sent == ["v3", "v5"]
    assert used == {"name": "GEMINI_API_KEY_5", "tier": "free"}
    assert "GEMINI_API_KEY_3" in keys.set_aside()


def test_text_client_402_skips_the_key_and_per_minute_raises_for_backoff(monkeypatch):
    _sdk_fixture(
        monkeypatch,
        {
            "v3": [FakeSdkError(402, CREDIT_BODY)],
            "v5": [FakeSdkError(429, MINUTE_BODY), ("ok", None)],
        },
    )
    refs = keys.ordered_keys()
    with pytest.raises(FakeSdkError):
        gtc._generate_free_first(refs, _send, {})
    assert list(keys.set_aside()) == [
        "GEMINI_API_KEY_3"
    ]  # 402 set aside; the per-minute key was not
    # The retry wrapper's next attempt goes to the same key, v5.
    assert gtc._generate_free_first(refs, _send, {})[0] == ("ok", None)


def test_text_client_all_keys_exhausted_stops_with_one_clear_message(monkeypatch):
    script = {r.value: [FakeSdkError(429, DAILY_BODY)] for r in keys.ordered_keys()}
    sent = _sdk_fixture(monkeypatch, script)
    with pytest.raises(gtc.GeminiKeysExhausted) as err:
        gtc._generate_free_first(keys.ordered_keys(), _send, {})
    assert sent == ["v3", "v5", "v1", "v2"]
    assert str(err.value).startswith("Every Gemini key is set aside:")
    assert "v3" not in str(err.value) and "GEMINI_API_KEY_3" in str(err.value)
    assert isinstance(err.value, gtc.GenAIDailyQuotaGiveUp)
    assert gtc.is_genai_retryable(err.value) is False
    with pytest.raises(
        gtc.GeminiKeysExhausted
    ):  # a later call stops straight away, no request sent
        gtc._generate_free_first(keys.ordered_keys(), _send, {})
    assert sent == ["v3", "v5", "v1", "v2"]


def test_resolve_gemini_api_key_skips_a_set_aside_key(env):
    assert gtc.resolve_gemini_api_key(env_path=env / "none.env") == "v3"
    keys.mark_exhausted(
        "GEMINI_API_KEY_3", keys.next_reset(datetime.now(LA)), keys.REASON_DAILY
    )
    assert gtc.resolve_gemini_api_key(env_path=env / "none.env") == "v5"


def test_pool_order_puts_untagged_numbered_keys_with_paid():
    assert gtc.resolve_gemini_api_keys(env_path="/nonexistent.env") == [
        "v3",
        "v5",
        "v1",
        "v2",
    ]


# --------------------------------------------------------------------------- usage rows
def test_usage_row_records_key_name_and_tier_never_the_value(env):
    from llm.usage.calls import record_llm_call

    row = record_llm_call(
        provider="gemini",
        model="m",
        usage=None,
        is_ok=True,
        api_key_name="GEMINI_API_KEY_3",
        api_key_tier="free",
    )
    assert (row["api_key_name"], row["api_key_tier"]) == ("GEMINI_API_KEY_3", "free")
    row = record_llm_call(provider="gemini", model="m", usage=None, is_ok=True)
    assert row["api_key_name"] is None and row["api_key_tier"] is None
    from llm.usage import load_bronze

    assert {"api_key_name", "api_key_tier"} <= set(load_bronze.LLM_CALL_COLUMNS)


def test_free_key_above_seven_is_read_and_goes_first(monkeypatch):
    """Key 8 is the owner's free key (2026-12-11): slots run to 10, and a free key 8 comes before paid key 1."""
    monkeypatch.setenv("GEMINI_API_KEY_8", "free-eight")
    monkeypatch.setenv("GEMINI_KEY_TIER_8", "free")
    monkeypatch.setenv("GEMINI_API_KEY_10", "paid-ten")
    names = [k.name for k in keys.ordered_keys()]
    # The fixture gives 1 paid, 2 untagged, 3 free, 5 free.
    assert names == [
        "GEMINI_API_KEY_3",
        "GEMINI_API_KEY_5",
        "GEMINI_API_KEY_8",
        "GEMINI_API_KEY_1",
        "GEMINI_API_KEY_2",
        "GEMINI_API_KEY_10",
    ]
