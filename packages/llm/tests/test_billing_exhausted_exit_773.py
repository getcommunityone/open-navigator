"""#773: prepaid Gemini credits gone → exit code 4, one line, no traceback. No network, no key, no billing."""

from __future__ import annotations

import sys

import pytest
from llm.gemini import genai_text_client as gtc
from llm.gemini import meeting_transcript_policy as mtp

BILLING_LINE = "Gemini prepaid credits depleted (402); add credits in AI Studio"


def test_the_contract_names() -> None:
    assert gtc.BILLING_EXHAUSTED_EXIT_CODE == 4
    assert gtc.BILLING_EXHAUSTED_MESSAGE == BILLING_LINE
    # Callers that catch SystemExit around the key check keep working.
    assert issubclass(gtc.GeminiBillingExhausted, SystemExit)


def test_key_check_raises_billing_exhausted_when_every_key_is_out_of_credits(monkeypatch, tmp_path) -> None:
    def probe(key: str, *, model: str | None = None) -> None:
        raise gtc.GeminiBillingExhausted("Gemini prepaid credits are depleted (402 RESOURCE_EXHAUSTED).")

    monkeypatch.setattr(gtc, "resolve_gemini_api_keys", lambda env_path=None: ["k1", "k2"])
    monkeypatch.setattr(gtc, "check_gemini_api_key", probe)
    with pytest.raises(gtc.GeminiBillingExhausted) as err:
        gtc.ensure_valid_gemini_api_key(env_path=tmp_path / "absent.env")
    assert "all 2 key(s)" in str(err.value)


def test_single_key_probe_raises_billing_exhausted_on_a_402(monkeypatch) -> None:
    class _Models:
        def generate_content(self, **_: object) -> None:
            raise RuntimeError("402 RESOURCE_EXHAUSTED. Your prepayment credits are depleted.")

    class _Client:
        def __init__(self, **_: object) -> None:
            self.models = _Models()

    from google import genai

    monkeypatch.setattr(genai, "Client", _Client)
    assert gtc.is_genai_billing_error(RuntimeError("402 RESOURCE_EXHAUSTED. Your prepayment credits are depleted."))
    with pytest.raises(gtc.GeminiBillingExhausted):
        gtc.check_gemini_api_key("not-a-real-key", model="gemini-flash-lite-latest")


def test_main_exits_4_with_one_line_when_credits_are_depleted(monkeypatch, capsys) -> None:
    def run(_args: object) -> None:
        raise gtc.GeminiBillingExhausted("Gemini prepaid credits depleted on all 1 key(s) (402).")

    monkeypatch.setattr(mtp, "run_pipeline", run)
    monkeypatch.setattr(sys, "argv", ["meeting_transcript_policy", "--jurisdiction-id", "spring_lake_3764180"])
    with pytest.raises(SystemExit) as err:
        mtp.main()
    assert err.value.code == 4
    assert not isinstance(err.value, gtc.GeminiBillingExhausted)
    captured = capsys.readouterr()
    assert captured.err.strip().splitlines() == [BILLING_LINE]
    assert "Traceback" not in captured.err + captured.out


def test_main_leaves_other_exits_alone(monkeypatch) -> None:
    """Exit 1 (no captions or analysis yet) still reaches the shell as 1, which prints the "skipped" warning."""

    def run(_args: object) -> None:
        raise SystemExit("No bronze videos for spring_lake_3764180")

    monkeypatch.setattr(mtp, "run_pipeline", run)
    monkeypatch.setattr(sys, "argv", ["meeting_transcript_policy", "--jurisdiction-id", "spring_lake_3764180"])
    with pytest.raises(SystemExit) as err:
        mtp.main()
    assert err.value.code == "No bronze videos for spring_lake_3764180"
