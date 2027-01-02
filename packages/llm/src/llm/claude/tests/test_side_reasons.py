"""The side-reason classifier's checks, loader and agreement score (#3566). No paid call: the client is a stand-in, and
the turns and sides below are test stand-ins, not warehouse rows."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from llm.claude import load_side_reasons as loader
from llm.claude import side_reasons as sr
from llm.claude import side_reasons_agreement as agree

REPO = Path(__file__).resolve().parents[6]
SEED = REPO / "dbt_project" / "seeds" / "question_reason.csv"
Q = "license-plate-readers.q-cameras"


def _lists():
    return sr.load_reason_lists(SEED)


def _turns() -> list[sr.Turn]:
    return [
        sr.Turn("T1", 1, "S1", "Thank you, next speaker please.", 10),
        sr.Turn(
            "T2", 2, "S2", "I live on Elm Street and I am against these cameras.", 20
        ),
        sr.Turn(
            "T3",
            3,
            "S2",
            "They track everyone who drives by, not just people who did something wrong.",
            30,
        ),
        sr.Turn("T4", 4, "S2", None, 40),  # held back by the name filter
        sr.Turn("T5", 5, "S2", "And nobody ever voted on this contract.", 50),
        sr.Turn("T6", 6, "S1", "Thank you.", 60),
    ]


CURATED = {
    "data-centers.p2-siting",
    "data-centers.p1-approve-project",
    "license-plate-readers.q-cameras",
    "short-term-rentals.q-restrict",
    "short-term-rentals.p1-permit",
    "homelessness-and-shelters.p5-site",
    "local-taxation.abatement",
    "jobs-and-workforce.q-project-site",
    "traffic-safety.q-lanes",
}


def test_seed_lists_cover_the_both_sided_questions() -> None:
    lists = _lists()
    questions = {q for q, _ in lists}
    # One reason list (#3566): 9 curated questions plus the meeting digest's 14 starter lists, every pass2 question;
    # plus the 3 entertainment questions (#3770).
    assert len(questions) == 26
    assert CURATED <= questions
    for (q, side), rl in lists.items():
        assert side in ("for", "against")
        assert 2 <= len(rl.reasons) <= 8, (q, side)
        for r in rl.reasons:
            assert r.reason_id == f"{q}:{side}:{r.reason_slug}"
            assert len(r.label.split()) <= 6, r.label


def test_seed_families_and_check_set_slugs_are_known() -> None:
    families = {
        r["family_slug"]
        for r in csv.DictReader((SEED.parent / "reason_family.csv").open())
    }
    with SEED.open() as fh:
        assert {r["family_slug"] for r in csv.DictReader(fh)} <= families
    lists = _lists()
    rows = agree.load_check_set()
    assert len(rows) >= 120
    for row in rows:
        for g in (row["gold_reason_1"], row["gold_reason_2"]):
            if g:
                assert g in lists[(row["proposition_slug"], row["side"])].slugs, (
                    row["proposition_slug"],
                    g,
                )


def test_speech_window_is_the_speakers_run_only() -> None:
    w = sr.speech_window(_turns(), "T3", "S2")
    assert [t.turn_id for t in w] == [
        "T2",
        "T3",
        "T5",
    ]  # T4 has no served text; S1 is someone else
    short = sr.speech_window(_turns(), "T3", "S2", max_chars=80)
    assert [t.turn_id for t in short] == ["T3"]
    assert sr.speech_window(_turns(), "T9", "S2") == []


def test_find_verbatim_returns_the_turns_own_text() -> None:
    w = sr.speech_window(_turns(), "T3", "S2")
    found = sr.find_verbatim("they TRACK everyone who drives by not just people", w)
    assert found is not None
    text, turn = found
    assert text == "They track everyone who drives by, not just people"
    assert turn.turn_id == "T3"
    assert sr.find_verbatim("they track everyone who walks by", w) is None
    assert sr.find_verbatim("too short", w) is None


def test_check_answer_rejects_off_list_slugs_and_unverified_quotes() -> None:
    rl = _lists()[(Q, "against")]
    w = sr.speech_window(_turns(), "T3", "S2")
    tag = sr.check_answer(
        {
            "reasons": [
                {
                    "kind": "reason",
                    "slug": "records-everyone",
                    "evidence_quote": "They track everyone who drives by",
                    "evidence_turn_id": "T3",
                },
                {
                    "kind": "reason",
                    "slug": "mass-surveillance",
                    "other_text": None,
                    "evidence_quote": "words the speaker never said at all",
                },
                {"kind": "reason", "slug": "no-oversight"},
            ],
            "speaker_check": "resident",
        },
        rl,
        w,
    )
    assert [r["rank"] for r in tag["reasons"]] == [1, 2]
    first, second = tag["reasons"]
    assert first["reason_id"] == f"{Q}:against:records-everyone"
    assert (
        first["evidence_quote"] == "They track everyone who drives by"
        and first["evidence_start_seconds"] == 30
    )
    assert (
        second["kind"] == "other"
        and second["reason_id"] is None
        and second["other_text"] == "mass surveillance"
    )
    assert second["evidence_quote"] is None
    whys = [d["why"] for d in tag["dropped"]]
    assert (
        "slug not on the list" in whys and "evidence not verbatim in the turns" in whys
    )
    assert tag["speaker_check"] == "resident"


def test_cause_and_judgment_kept_with_verbatim_main_evidence() -> None:
    """#3595: cause and moral_evaluation are kept when the main reason's evidence is verbatim in the turns."""
    rl = _lists()[(Q, "against")]
    w = sr.speech_window(_turns(), "T3", "S2")
    tag = sr.check_answer(
        {
            "reasons": [
                {
                    "kind": "reason",
                    "slug": "records-everyone",
                    "evidence_quote": "They track everyone who drives by",
                    "evidence_turn_id": "T3",
                }
            ],
            "cause": "  The cameras keep a record of everyone,\n not just suspects. ",
            "moral_evaluation": "Tracking everyone who drives through town is wrong.",
            "speaker_check": "resident",
        },
        rl,
        w,
    )
    assert tag["cause"] == "The cameras keep a record of everyone, not just suspects."
    assert (
        tag["moral_evaluation"] == "Tracking everyone who drives through town is wrong."
    )
    assert not tag["dropped"]


def test_cause_and_judgment_dropped_when_evidence_fails() -> None:
    """#3595: a quote the speaker never said drops the cause and the judgment with it; none given stays None."""
    rl = _lists()[(Q, "against")]
    w = sr.speech_window(_turns(), "T3", "S2")
    tag = sr.check_answer(
        {
            "reasons": [
                {
                    "kind": "reason",
                    "slug": "records-everyone",
                    "evidence_quote": "words the speaker never said at all",
                }
            ],
            "cause": "The cameras keep a record of everyone.",
            "moral_evaluation": "That is wrong.",
            "speaker_check": "resident",
        },
        rl,
        w,
    )
    assert tag["cause"] is None and tag["moral_evaluation"] is None
    assert "cause and judgment without a verbatim evidence quote" in [
        d["why"] for d in tag["dropped"]
    ]
    none_given = sr.check_answer(
        {"reasons": [{"kind": "no_reason_given"}], "moral_evaluation": "Cameras are bad.", "speaker_check": "resident"},
        rl,
        w,
    )  # fmt: skip
    assert none_given["moral_evaluation"] is None and none_given["cause"] is None
    missing = sr.check_answer(
        {"reasons": [{"kind": "reason", "slug": "records-everyone", "evidence_quote": "They track everyone who drives by"}],
         "speaker_check": "resident"},
        rl,
        w,
    )  # fmt: skip
    assert missing["cause"] is None and missing["moral_evaluation"] is None
    assert not missing["dropped"]


def test_frame_text_is_short_one_line_and_never_shows_a_redaction() -> None:
    assert sr.frame_text(None) is None and sr.frame_text("   ") is None
    assert sr.frame_text(42) is None
    assert sr.frame_text("[name] says the cameras are wrong.") is None
    long = " ".join(f"w{i}" for i in range(30))
    out = sr.frame_text(long)
    assert out is not None and out.endswith("...")
    assert len(out.split()) == sr.FRAME_TEXT_MAX_WORDS


def test_system_prompt_asks_for_cause_and_judgment_never_invented() -> None:
    lists = _lists()
    text = sr.build_system(
        "keep the cameras", "Wants the cameras", "Against the cameras",
        [lists[(Q, "for")], lists[(Q, "against")]],
    )  # fmt: skip
    assert '"cause": str|null' in text and '"moral_evaluation": str|null' in text
    assert '"representing_organization": str|null' in text
    assert '"representative_role": str|null' in text
    assert '"org_evidence_quote": str|null' in text
    assert "Never add a judgment, cause or fact the speaker did not give" in text
    assert sr.CLASSIFIER_VERSION == "side-reasons-v3"


def test_check_answer_never_uses_the_other_sides_list() -> None:
    rl = _lists()[(Q, "against")]
    tag = sr.check_answer(
        {"reasons": [{"kind": "reason", "slug": "fights-crime"}]}, rl, []
    )
    assert tag["reasons"][0]["kind"] == "other"


def test_check_answer_no_reason_only_when_none_given() -> None:
    rl = _lists()[(Q, "against")]
    tag = sr.check_answer(
        {
            "reasons": [
                {"kind": "no_reason_given"},
                {"kind": "reason", "slug": "cost"},
            ],
            "speaker_check": "boss",
        },
        rl,
        [],
    )
    assert [r["kind"] for r in tag["reasons"]] == ["reason"]
    assert tag["speaker_check"] == "unclear"
    empty = sr.check_answer({"reasons": []}, rl, [])
    assert [r["kind"] for r in empty["reasons"]] == ["no_reason_given"]
    off = sr.check_answer(
        {"reasons": [{"kind": "off_topic", "off_topic": "procedure"}]}, rl, []
    )
    assert off["reasons"][0]["off_topic_slug"] == "procedure"


def test_parse_reply_needs_a_reasons_list() -> None:
    assert (
        sr.parse_reply('```json\n{"reasons": [], "speaker_check": "resident"}\n```')[
            "reasons"
        ]
        == []
    )
    with pytest.raises(ValueError):
        sr.parse_reply('{"topics": []}')


def test_system_prompt_lists_both_sides_and_no_traits() -> None:
    lists = _lists()
    text = sr.build_system(
        "buy the cameras",
        "Wants the cameras",
        "Against the cameras",
        [lists[(Q, "for")], lists[(Q, "against")]],
    )
    assert "records-everyone" in text and "fights-crime" in text
    assert "Never guess a person's traits" in text


class _Counter:
    def __init__(self) -> None:
        self.messages = SimpleNamespace(
            count_tokens=lambda **_: SimpleNamespace(input_tokens=900)
        )


class _NoPaidCalls:
    """A client whose paid call fails the test if anything tries it."""

    def __init__(self) -> None:
        self.messages = SimpleNamespace(
            stream=self._fail,
            create=self._fail,
            count_tokens=lambda **_: SimpleNamespace(input_tokens=900),
        )

    def _fail(self, **_):
        raise AssertionError("a paid call was made")


def _ns(tmp_path: Path, **kw) -> argparse.Namespace:
    base = {
        "question": [Q], "all": False, "check_set": False, "check_set_file": str(agree.CHECK_SET), "cap_usd": 0.0, "dry_run": True, "limit": 0,
        "model": sr.DEFAULT_MODEL, "reasons": str(SEED), "out_dir": str(tmp_path / "out"), "out": "", "database_url": None,
    }  # fmt: skip
    base.update(kw)
    return argparse.Namespace(**base)


def _data():
    side = sr.Side(
        "sid-1",
        "vid-1",
        Q,
        "against",
        "T3",
        "S2",
        "They track everyone",
        "buy the cameras",
        "Against the cameras",
    )
    labels = {Q: ("buy the cameras", "Wants the cameras", "Against the cameras")}
    return [side], {"vid-1": _turns()}, labels


def test_dry_run_counts_tokens_and_sends_nothing(tmp_path: Path) -> None:
    assert (
        sr.run(
            _ns(tmp_path), client=_NoPaidCalls(), count_client=_Counter(), data=_data()
        )
        == 0
    )
    assert not (tmp_path / "out").exists()


def test_cap_stops_before_the_first_call(tmp_path: Path) -> None:
    assert (
        sr.run(
            _ns(tmp_path, dry_run=False, cap_usd=1e-9),
            client=_NoPaidCalls(),
            count_client=_Counter(),
            data=_data(),
        )
        == 2
    )


def test_a_tagged_side_is_never_sent_again(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / "old.jsonl").write_text(
        json.dumps(
            {
                "meeting_reading_side_id": "sid-1",
                "list_version": 1,
                "classifier_version": sr.CLASSIFIER_VERSION,
                "cost_usd": 0.0001,
            }
        )
        + "\n"
    )
    assert (
        sr.run(
            _ns(tmp_path, dry_run=False, cap_usd=1.0),
            client=_NoPaidCalls(),
            count_client=_Counter(),
            data=_data(),
        )
        == 0
    )


def test_a_paid_answer_is_checked_and_written(tmp_path: Path, monkeypatch) -> None:
    reply = json.dumps(
        {"reasons": [{"kind": "reason", "slug": "no-oversight", "evidence_quote": "nobody ever voted on this contract", "evidence_turn_id": "T5"}],
         "cause": "The contract was signed without a vote.", "moral_evaluation": "Spying without a vote is unfair.",
         "speaker_check": "resident"}
    )  # fmt: skip
    monkeypatch.setattr(
        sr,
        "call_tagger",
        lambda *a, **k: {"text": reply, "cost_usd": 0.0002, "error": None},
    )
    assert (
        sr.run(
            _ns(tmp_path, dry_run=False, cap_usd=1.0),
            client=object(),
            count_client=_Counter(),
            data=_data(),
        )
        == 0
    )
    files = list((tmp_path / "out").glob("*.jsonl"))
    row = json.loads(files[0].read_text().splitlines()[0])
    assert (
        row["classifier_version"] == sr.CLASSIFIER_VERSION and row["list_version"] == 1
    )
    assert row["tag"]["reasons"][0]["reason_id"] == f"{Q}:against:no-oversight"
    assert (
        row["tag"]["reasons"][0]["evidence_quote"]
        == "nobody ever voted on this contract"
    )
    # the loader takes the line as written
    assert row["tag"]["moral_evaluation"] == "Spying without a vote is unfair."
    loaded = loader.row_from_line(json.dumps(row), files[0].name)
    assert json.loads(loaded["tag"])["speaker_check"] == "resident"
    assert (
        json.loads(loaded["tag"])["cause"] == "The contract was signed without a vote."
    )


def test_cli_needs_a_cap_unless_dry_run() -> None:
    with pytest.raises(SystemExit):
        sr.main(["--question", Q])


def test_loader_rejects_a_bad_line() -> None:
    with pytest.raises(ValueError):
        loader.row_from_line(json.dumps({"meeting_reading_side_id": "x"}), "f.jsonl")
    with pytest.raises(ValueError):
        loader.row_from_line(
            json.dumps({"meeting_reading_side_id": "x", "video_id": "v", "proposition_slug": Q, "side": "asked_question",
                        "list_version": 1, "classifier_version": "c", "tagged_at": "2026-12-14T00:00:00+00:00", "tag": {"reasons": []}}),
            "f.jsonl",
        )  # fmt: skip


def test_agreement_scores_main_reason_and_skips_quote_only_no_reason() -> None:
    check = [
        {"meeting_reading_side_id": "a", "proposition_slug": Q, "gold_kind": "reason", "gold_reason_1": "cost", "gold_reason_2": "records-everyone", "label_basis": "quote"},
        {"meeting_reading_side_id": "b", "proposition_slug": Q, "gold_kind": "reason", "gold_reason_1": "cost", "gold_reason_2": "", "label_basis": "quote"},
        {"meeting_reading_side_id": "c", "proposition_slug": Q, "gold_kind": "no_reason_given", "gold_reason_1": "", "gold_reason_2": "", "label_basis": "quote"},
        {"meeting_reading_side_id": "d", "proposition_slug": Q, "gold_kind": "no_reason_given", "gold_reason_1": "", "gold_reason_2": "", "label_basis": "speech"},
        {"meeting_reading_side_id": "e", "proposition_slug": Q, "gold_kind": "unlabelled", "gold_reason_1": "", "gold_reason_2": "", "label_basis": "quote"},
    ]  # fmt: skip

    def tag(slug=None, kind="reason"):
        return {"tag": {"reasons": [{"rank": 1, "kind": kind, "reason_slug": slug}]}}

    tags = {
        "a": tag("records-everyone"),
        "b": tag("no-oversight"),
        "c": tag("cost"),
        "d": tag(kind="no_reason_given"),
    }
    total, per = agree.score(check, tags)
    assert (total.agree, total.scored) == (
        2,
        3,
    )  # a and d agree; b does not; c is quote-only no-reason, not scored
    assert total.quote_only_no_reason == 1 and total.quote_only_tag_found_reason == 1
    assert not agree.report(total, per, gate=0.85, min_rows=1)
    assert agree.report(total, per, gate=0.6, min_rows=1)


def test_official_speaker_group_prompt_and_check_answer() -> None:
    side = sr.Side(
        meeting_reading_side_id="s-off-1",
        video_id="v1",
        proposition_slug=Q,
        side="against",
        turn_id="T3",
        speaker_label="S2",
        quote="They track everyone who drives by",
        question_label="buy or keep cameras",
        side_label="Against the cameras",
        speaker_group="official",
    )
    user_text = sr.build_user(side, _turns())
    assert user_text.startswith("Speaker group: official\n")
    system_text = sr.build_system("buy or keep cameras", "For", "Against", [_lists()[(Q, "against")]])
    assert "a member of the public or a local official" in system_text
    parsed = {
        "reasons": [
            {
                "kind": "reason",
                "slug": "records-everyone",
                "evidence_quote": "They track everyone who drives by",
                "evidence_turn_id": "T3",
            }
        ],
        "cause": "Cameras record every car that passes.",
        "moral_evaluation": "Tracking everyone is wrong.",
        "speaker_check": "official_or_staff",
    }
    tag = sr.check_answer(parsed, _lists()[(Q, "against")], _turns())
    assert tag["speaker_check"] == "official_or_staff"
    assert tag["reasons"][0]["kind"] == "reason"
    assert tag["reasons"][0]["reason_slug"] == "records-everyone"


def test_parser_default_speaker_groups_includes_official() -> None:
    ns = sr.build_parser().parse_args(["--all", "--dry-run"])
    assert ns.speaker_groups == "public,official"
    assert ns.workers == 8
    with pytest.raises(SystemExit):
        sr.main(["--question", Q, "--dry-run", "--workers", "0"])


def test_parallel_workers_tag_all_and_enforce_hard_cap(tmp_path: Path, monkeypatch) -> None:
    """#6077: --workers runs concurrently, clears per-side pending files, and never breaches --cap-usd."""
    import threading

    sides = [
        sr.Side(f"sid-{i}", "vid-1", Q, "against", "T3", "S2", "They track everyone", "buy the cameras", "Against the cameras")
        for i in range(4)
    ]
    labels = {Q: ("buy the cameras", "Wants the cameras", "Against the cameras")}
    reply = json.dumps(
        {
            "reasons": [
                {
                    "kind": "reason",
                    "slug": "no-oversight",
                    "evidence_quote": "nobody ever voted on this contract",
                    "evidence_turn_id": "T5",
                }
            ],
            "speaker_check": "resident",
        }
    )

    barrier = threading.Barrier(2, timeout=2.0)
    use_barrier = True
    waited = 0
    active = 0
    max_active = 0
    guard = threading.Lock()
    call_cost = 0.0002

    def fake_call_tagger(*a, **k):
        nonlocal active, max_active, waited
        should_wait = False
        with guard:
            active += 1
            max_active = max(max_active, active)
            if use_barrier and waited < 2:
                waited += 1
                should_wait = True
        if should_wait:
            barrier.wait()
        with guard:
            active -= 1
        return {"text": reply, "cost_usd": call_cost, "error": None}

    monkeypatch.setattr(sr, "call_tagger", fake_call_tagger)

    # Full run with 4 workers writes all 4 unique rows concurrently and leaves zero pending files.
    out_all = tmp_path / "all"
    rc = sr.run(
        _ns(tmp_path, out_dir=str(out_all), dry_run=False, cap_usd=1.0, workers=4),
        client=object(),
        count_client=_Counter(),
        data=(sides, {"vid-1": _turns()}, labels),
    )
    assert rc == 0
    assert max_active >= 2
    rows = [json.loads(line) for line in next(out_all.glob("*.jsonl")).read_text().splitlines()]
    assert {r["meeting_reading_side_id"] for r in rows} == {f"sid-{i}" for i in range(4)}
    assert list(out_all.glob("*-pending.json")) == []

    # Tight cap where each settled call costs one full reserve fits at most 2 of 4 -> stops with exit code 2.
    use_barrier = False
    one_reserve = sr.worst_case_usd(sr.DEFAULT_MODEL, 900, 900)
    call_cost = one_reserve
    out_cap = tmp_path / "cap"
    rc_cap = sr.run(
        _ns(tmp_path, out_dir=str(out_cap), dry_run=False, cap_usd=one_reserve * 2.1, workers=4),
        client=object(),
        count_client=_Counter(),
        data=(sides, {"vid-1": _turns()}, labels),
    )
    assert rc_cap == 2
    rows_cap = [json.loads(line) for line in next(out_cap.glob("*.jsonl")).read_text().splitlines()]
    assert len(rows_cap) == 2
    assert list(out_cap.glob("*-pending.json")) == []


def test_call_tagger_retries_rate_limit_error_and_records_cost(tmp_path: Path, monkeypatch) -> None:
    """#6077: HTTP 429 / RateLimitError retries once with backoff and counts both attempts."""
    import sys

    from llm.claude import text_client
    from llm.gemini.audio_extract import PendingRequests
    from llm.usage import calls as usage_calls

    class _FakeAPIError(Exception):
        def __init__(self, message: str, status_code: int | None = None) -> None:
            super().__init__(message)
            self.message = message
            self.status_code = status_code

    class _FakeRateLimitError(_FakeAPIError):
        pass

    monkeypatch.setitem(
        sys.modules,
        "anthropic",
        SimpleNamespace(APIError=_FakeAPIError, RateLimitError=_FakeRateLimitError),
    )

    calls = {"n": 0}
    sleeps: list[float] = []
    reply = json.dumps({"reasons": [{"kind": "no_reason_given"}], "speaker_check": "resident"})

    def fake_call(**_kw):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _FakeRateLimitError("rate limited", status_code=429)
        return SimpleNamespace(
            text=reply,
            usage=SimpleNamespace(
                input_token_count=100,
                output_token_count=50,
                cached_input_token_count=0,
                cache_write_token_count=0,
            ),
        )

    monkeypatch.setattr(text_client, "call_claude_analysis", fake_call)
    monkeypatch.setattr(usage_calls, "record_llm_call", lambda **_: None)
    monkeypatch.setattr(sr.time, "sleep", sleeps.append)

    pending = PendingRequests(tmp_path / "p.json", 0.01)
    res = sr.call_tagger(object(), sr.DEFAULT_MODEL, [{"type": "text", "text": "sys"}], "usr", 100, 50, pending, "sid-1")
    assert res["error"] is None
    assert calls["n"] == 2
    assert len(sleeps) == 1 and 2.0 <= sleeps[0] <= 3.0
    assert res["cost_usd"] > 0


def test_max_output_tokens_leaves_room_for_haiku_thinking() -> None:
    # Haiku 5.5 adaptive thinking + JSON truncated 453/527 calls at 600 tokens (#5974).
    assert sr.MAX_OUTPUT_TOKENS >= 1200


def test_representing_organization_verified_verbatim_and_safe() -> None:
    rl = _lists()[(Q, "for")]
    turns = [
        sr.Turn(
            "T1",
            1,
            "S2",
            "I own Joe's Hardware downtown and we support these cameras for safety.",
            10,
        ),
        sr.Turn(
            "T2",
            2,
            "S2",
            "Our store sees break-ins and cameras help police respond.",
            20,
        ),
    ]
    kept = sr.check_answer(
        {
            "reasons": [
                {
                    "kind": "reason",
                    "slug": "fights-crime",
                    "evidence_quote": "cameras help police respond",
                }
            ],
            "speaker_check": "resident",
            "representing_organization": "Joe's Hardware",
            "representative_role": "Owner",
            "org_evidence_quote": "I own Joe's Hardware downtown",
        },
        rl,
        turns,
    )
    assert kept["representing_organization"] == "Joe's Hardware"
    assert kept["representative_role"] == "owner"
    assert kept["org_evidence_quote"] == "I own Joe's Hardware downtown"
    assert kept["org_evidence_turn_id"] == "T1"

    # Unverified org evidence quote drops all org fields.
    dropped_unverified = sr.check_answer(
        {
            "reasons": [{"kind": "no_reason_given"}],
            "speaker_check": "applicant_or_agent",
            "representing_organization": "Acme Builders LLC",
            "representative_role": "attorney",
            "org_evidence_quote": "I represent Acme Builders LLC tonight",
        },
        rl,
        turns,
    )
    assert dropped_unverified["representing_organization"] is None
    assert dropped_unverified["representative_role"] is None
    assert dropped_unverified["org_evidence_quote"] is None
    assert "organization without verbatim evidence quote" in [
        d["why"] for d in dropped_unverified["dropped"]
    ]

    # Generic org labels, officials, [name] redactions, and unsafe content are rejected.
    for bad_data, bad_turns in (
        (
            {
                "reasons": [{"kind": "no_reason_given"}],
                "speaker_check": "applicant_or_agent",
                "representing_organization": "The applicant",
                "representative_role": "representative",
                "org_evidence_quote": "I own Joe's Hardware downtown",
            },
            turns,
        ),
        (
            {
                "reasons": [{"kind": "no_reason_given"}],
                "speaker_check": "official_or_staff",
                "representing_organization": "Joe's Hardware",
                "representative_role": "owner",
                "org_evidence_quote": "I own Joe's Hardware downtown",
            },
            turns,
        ),
        (
            {
                "reasons": [{"kind": "no_reason_given"}],
                "speaker_check": "applicant_or_agent",
                "representing_organization": "Joe's Hardware",
                "representative_role": "owner",
                "org_evidence_quote": "I represent [name] Hardware downtown today",
            },
            [sr.Turn("T1", 1, "S2", "I represent [name] Hardware downtown today.", 10)],
        ),
        (
            {
                "reasons": [{"kind": "no_reason_given"}],
                "speaker_check": "applicant_or_agent",
                "representing_organization": "free crypto scam LLC",
                "representative_role": "owner",
                "org_evidence_quote": "I own Joe's Hardware downtown",
            },
            turns,
        ),
        (
            {
                "reasons": [{"kind": "no_reason_given"}],
                "speaker_check": "applicant_or_agent",
                "representing_organization": "Joe's Hardware",
                "representative_role": "owner",
                "org_evidence_quote": "I own Joe's Hardware and bullshit downtown",
            },
            [sr.Turn("T1", 1, "S2", "I own Joe's Hardware and bullshit downtown.", 10)],
        ),
    ):
        res = sr.check_answer(bad_data, rl, bad_turns)
        assert res["representing_organization"] is None
        assert res["representative_role"] is None
        assert res["org_evidence_quote"] is None

    # Private residents speaking for themselves stay None.
    resident = sr.check_answer(
        {"reasons": [{"kind": "no_reason_given"}], "speaker_check": "resident"},
        rl,
        _turns(),
    )
    assert resident["representing_organization"] is None
