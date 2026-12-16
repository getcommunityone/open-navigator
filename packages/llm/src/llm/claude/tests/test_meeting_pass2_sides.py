"""Offline tests for the windowed sides pass (#3255): windows, merge, recall, the report. No network, no model."""

import argparse
import json

from llm.claude import meeting_pass2 as p2
from llm.gemini import audio_extract as ae
from llm.gemini.audio_extract import Turn

SLUG = ae.tier1_subquestions()[0][1]
SLUGS = {slug for _, slug, _ in ae.tier1_subquestions()}


def turn(t, speaker, role, text):
    return Turn(t, speaker, role, "-", text)


LINES = [
    turn(1, "s1:S1", "official", "We now open the public hearing on the data center ordinance."),
    turn(10, "s1:S2", "public", "I am against the data center because the noise would keep us awake at night."),
    turn(20, "s1:S3", "public", "I support the data center because it brings jobs and tax money to town."),
    turn(30, "s1:S4", "public", "I live near the proposed data center and have a question about the water."),
    turn(40, "s1:S5", "public", "I wanted to thank the council for the new park on Main Street."),
]
TURNS = p2.number_turns(LINES)


def side(label, kind, turn_id, quote="", slug=SLUG):
    return {"proposition_slug": slug, "speaker_label": label, "side": kind, "turn_id": turn_id, "quote": quote}


S2 = side("s1:S2", "against", "T2", "the noise would keep us awake at night")
S3 = side("s1:S3", "for", "T3", "it brings jobs and tax money to town")
S4 = side("s1:S4", "no_side", "T4")


def test_windows_split_at_turn_boundaries_and_cover_every_turn():
    windows = p2.window_turns(TURNS, max_tokens=40)
    assert len(windows) > 1
    assert [t.turn_id for w in windows for t in w] == [t.turn_id for t in TURNS]
    assert all(w for w in windows)


def test_one_turn_longer_than_a_window_is_its_own_window():
    windows = p2.window_turns(TURNS, max_tokens=1)
    assert [len(w) for w in windows] == [1] * len(TURNS)


def test_a_transcript_of_a_long_hearing_is_windowed_near_the_target():
    long = p2.number_turns([turn(i, f"s1:S{i % 40}", "public", "word " * 60) for i in range(1, 700)])
    windows = p2.window_turns(long)
    sizes = [p2.estimate_tokens(p2.render_transcript(w)) for w in windows]
    assert len(windows) > 1
    assert max(sizes) <= p2.WINDOW_TOKENS
    assert min(sizes[:-1]) > p2.WINDOW_TOKENS * 0.9


def test_merge_keeps_the_clearest_side_per_speaker_and_subquestion():
    weak = {**side("s1:S2", "no_side", "T2"), "role": "public"}
    unclear = {**side("s1:S2", "unclear", "T2"), "role": "public"}
    strong = {**S2, "role": "public"}
    other = {**side("s1:S2", "for", "T2", "x y z a b c", slug="other.slug")}
    merged = p2.merge_sides([weak, unclear, strong, other])
    assert len(merged) == 2
    assert [m["side"] for m in merged if m["proposition_slug"] == SLUG] == ["against"]
    assert [m["side"] for m in p2.merge_sides([strong, weak])] == ["against"]


def test_merge_between_equals_keeps_the_first_and_keeps_a_flag():
    a = side("s1:S2", "for", "T2", "one two three four five")
    b = {**side("s1:S2", "against", "T9", "six seven eight nine ten"), "flagged": "individual_case"}
    (only,) = p2.merge_sides([a, b])
    assert only["side"] == "for"
    assert only["flagged"] == "individual_case"


def test_recall_counts_residents_who_mention_a_keyword():
    rx = p2.topic_regex()
    kept, _ = p2.check_sides({"sides": [S2, S3, S4]}, TURNS, SLUGS)
    recall = p2.sides_recall(TURNS, kept, rx)
    assert recall["topic_speakers"] == 3  # S2, S3, S4; S1 is an official and S5 never says a keyword
    assert recall["side_speakers"] == 3
    assert recall["sides_recall"] == 1.0
    missing = p2.sides_recall(TURNS, [k for k in kept if k["speaker_label"] != "s1:S4"], rx)
    assert missing["sides_recall"] == round(2 / 3, 4)
    assert missing["sides_missing"] == ["s1:S4"]


def test_recall_is_one_when_no_resident_mentions_a_topic():
    quiet = p2.number_turns([turn(1, "s1:S2", "public", "Thank you for the park.")])
    assert p2.sides_recall(quiet, [], p2.topic_regex())["sides_recall"] == 1.0


def test_sides_answer_needs_a_sides_list():
    assert not p2.check_sides_answer("not json", TURNS, SLUGS).parsed
    assert p2.check_sides_answer("not json", TURNS, SLUGS).unparseable
    assert not p2.check_sides_answer('{"sides": "x"}', TURNS, SLUGS).parsed
    ok = p2.check_sides_answer(json.dumps({"sides": [S2]}), TURNS, SLUGS)
    assert ok.parsed and len(ok.sides_kept) == 1 and not ok.needs_escalation()


def test_the_quote_check_still_drops_an_invented_quote():
    bad = side("s1:S2", "against", "T2", "this data center will ruin everything we love here")
    check = p2.check_sides_answer(json.dumps({"sides": [bad]}), TURNS, SLUGS)
    assert check.sides_kept == [] and len(check.sides_dropped) == 1


def test_sides_prompt_names_every_subquestion_and_is_the_cached_block():
    subqs = ae.tier1_subquestions()
    (block,) = p2.build_sides_system_blocks(subqs)
    assert block["cache_control"] == {"type": "ephemeral"}
    assert all(slug in block["text"] for _, slug, _ in subqs)
    assert "EVERY speaker" in block["text"]
    assert block["text"] == p2.build_sides_system(subqs)  # the same bytes for every window


# #3581: reason_words, the speaker's own words that give the reason for a side (pass2-v4).
def test_sides_prompt_asks_for_the_reason_words_and_no_reason_codes():
    text = p2.build_sides_system(ae.tier1_subquestions())
    assert '"reason_words": str|null' in text
    assert "reason_words is null" in text
    assert "no_reason_given" not in text  # a reason-code list change must never mean re-reading a meeting


def test_verbatim_reason_words_are_kept_on_the_side():
    s2 = {**S2, "quote": "I am against the data center", "reason_words": "the noise would keep us awake at night"}
    (kept,) = p2.check_sides({"sides": [s2]}, TURNS, SLUGS)[0]
    assert kept["reason_words"] == "the noise would keep us awake at night"
    assert "reason_words_dropped" not in kept


def test_reason_words_not_in_the_turn_are_dropped_but_the_side_stays():
    s3 = {**S3, "reason_words": "it will lower everyone's property taxes a lot"}
    (kept,), dropped = p2.check_sides({"sides": [s3]}, TURNS, SLUGS)
    assert dropped == []
    assert kept["side"] == "for" and kept["reason_words"] is None
    assert kept["reason_words_dropped"] == "reason_words not found in that turn"


def test_reason_words_too_short_or_on_a_side_without_a_position_are_dropped():
    short = {**S2, "reason_words": "the noise"}
    no_side = {**S4, "reason_words": "have a question about the water"}
    kept, _ = p2.check_sides({"sides": [short, no_side]}, TURNS, SLUGS)
    assert [k["reason_words"] for k in kept] == [None, None]
    assert kept[0]["reason_words_dropped"].startswith("reason_words not 5 to 30 words")
    assert kept[1]["reason_words_dropped"] == "reason_words on a side that takes no position"


def test_null_or_missing_reason_words_leave_older_reads_as_they_were():
    (with_null,) = p2.check_sides({"sides": [{**S2, "reason_words": None}]}, TURNS, SLUGS)[0]
    assert with_null["reason_words"] is None and "reason_words_dropped" not in with_null
    (older,) = p2.check_sides({"sides": [S2]}, TURNS, SLUGS)[0]
    assert "reason_words" not in older


def test_keep_short_finds_an_older_v3_sides_report(tmp_path):
    d = tmp_path / "vid1"
    d.mkdir()
    (d / "pass2-v3-20261211T000000Z-report.json").write_text(json.dumps({"passed": True}))

    class NS:
        video_id = "vid1"

    assert p2.run_keep_short(NS(), audio_root=tmp_path) == 0


class FakeAsk:
    """Returns the next canned reply per call and records the calls."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def __call__(self, model, system, user, reply, tokens, prefix):
        self.calls.append((model, user))
        text = self.replies.pop(0)
        if isinstance(text, dict):
            return {"text": None, "error": "boom", "api_error": text["api_error"], "cost_usd": 0.0}
        return {"text": text, "error": None, "api_error": None, "cost_usd": 0.001, "retry_reason": None}


def reply(*sides, flags=()):
    return json.dumps({"sides": list(sides), "flags": list(flags)})


def read(ask, model="claude-haiku-5-5", max_tokens=40):
    windows = p2.window_turns(TURNS, max_tokens=max_tokens)
    return windows, p2.read_windows(
        model, windows, TURNS, SLUGS, video_id="vid", system=[], ask=ask,
        reply_stem=lambda m, n, r: None, prefix_tokens=0,
    )


def test_each_window_is_sent_with_its_own_turns_and_sides_are_merged():
    windows = p2.window_turns(TURNS, max_tokens=60)
    assert len(windows) >= 2
    ask = FakeAsk([reply(S2, S3)] + [reply(S4)] * (len(windows) - 1))
    _, got = read(ask, max_tokens=60)
    assert got.windows == len(ask.calls) == len(windows)
    assert "Window 1 of" in ask.calls[0][1] and "T1" in ask.calls[0][1]
    assert "T5" not in ask.calls[0][1]
    result = p2.assess_sides(got, TURNS, SLUGS, p2.topic_regex())
    assert {s["speaker_label"] for s in result.check.sides_kept} == {"s1:S2", "s1:S3", "s1:S4"}
    assert result.recall["sides_recall"] == 1.0
    assert result.problems == []


def test_an_unparseable_window_is_retried_once_then_failed():
    ask = FakeAsk(["oops", "still not json", reply(S4)])
    windows = p2.window_turns(TURNS, max_tokens=10_000)
    assert len(windows) == 1
    got = p2.read_windows(
        "claude-haiku-5-5", windows, TURNS, SLUGS, video_id="v", system=[], ask=ask,
        reply_stem=lambda *a: None,
    )
    assert len(ask.calls) == 2 and got.failed_windows == [1]
    result = p2.assess_sides(got, TURNS, SLUGS, p2.topic_regex())
    assert any("were not read" in p for p in result.problems)


def test_an_unparseable_window_that_recovers_on_the_retry_is_kept():
    ask = FakeAsk(["oops", reply(S2, S3, S4)])
    _, got = read(ask, max_tokens=10_000)
    assert got.failed_windows == [] and len(got.raw_sides) == 3


def test_an_api_error_stops_the_read():
    ask = FakeAsk([{"api_error": "AuthenticationError: bad key"}])
    _, got = read(ask, max_tokens=40)
    assert got.api_error and len(ask.calls) == 1
    assert got.failed_windows == list(range(1, got.windows + 1))


def test_recall_under_eighty_percent_fails_the_meeting():
    ask = FakeAsk([reply(S2)])
    _, got = read(ask, max_tokens=10_000)
    result = p2.assess_sides(got, TURNS, SLUGS, p2.topic_regex())
    assert result.recall["sides_recall"] == round(1 / 3, 4)
    assert any("sides recall 33%" in p for p in result.problems)


def test_a_flag_in_one_window_flags_the_speaker_in_every_window():
    flag = {"turn_id": "T2", "reason": "individual_case"}
    later = side("s1:S2", "for", "T2", "I am against the data center because the noise")
    got = p2.SidesRead(model="m", windows=2, raw_sides=[S3, later], flags=[flag])
    result = p2.assess_sides(got, TURNS, SLUGS, None)
    flagged = {s["speaker_label"]: s.get("flagged") for s in result.check.sides_kept}
    assert flagged["s1:S2"] == "individual_case" and flagged["s1:S3"] is None


def test_cost_bound_adds_sonnet_only_when_escalating():
    tokens = [20_000, 20_000, 5_000]
    haiku = p2.sides_cost_bound("claude-haiku-5-5", tokens, 1_500, escalate=False)
    both = p2.sides_cost_bound("claude-haiku-5-5", tokens, 1_500, escalate=True)
    assert 0 < haiku < both
    assert p2.sides_cost_bound(p2.ESCALATION_MODEL, tokens, 1_500, escalate=True) > haiku


# --- the CLI end to end, against a folder of stored files -------------------------------------------------------

PREVIOUS = {
    "video_id": "vid",
    "prompt_version": "pass2-v1",
    "transcript": "/elsewhere/checkout/transcribe-20261210T100000Z.txt",
    "turns": 5,
    "cost_usd": 0.01,
    "passed": True,
    "problems": [],
    "summary": {"title": "T", "text": "Text.", "stated_outcomes": []},
    "meeting": {"body_heard": "Council"},
    "items": [{"item_id": "I1"}],
    "votes": [],
    "outcomes": {"I1": "passed"},
    "outcome_notes": [],
    "sides_kept": [],
    "sides_dropped": [],
    "flags": [{"turn_id": "T40", "reason": "possible_minor"}],
    "missed_items_audit": [],
}


def stored(tmp_path):
    folder = tmp_path / "vid"
    folder.mkdir()
    (folder / "transcribe-20261210T100000Z.txt").write_text(
        "\n".join(f"{t.t0_sec} | {t.speaker} | {t.role} | {t.name} | {t.text}" for t in LINES)
    )
    (folder / "pass2-v1-20261210T110000Z-report.json").write_text(json.dumps(PREVIOUS))
    return folder


def ns(**over):
    base = {
        "video_id": "vid", "transcript": None, "model": "claude-haiku-5-5", "effort": "low",
        "window_tokens": p2.WINDOW_TOKENS, "no_escalate": False, "cap_usd": 5.0, "from_stored": True,
    }
    return argparse.Namespace(**{**base, **over})


def test_sides_cli_writes_a_loadable_report_that_keeps_items_and_votes(tmp_path):
    folder = stored(tmp_path)
    ask = FakeAsk([reply(S2, S3, S4)])
    args = ns()
    assert p2.run_sides(args, ask=ask, audio_root=tmp_path) == 0
    (path,) = folder.glob(f"{p2.SIDES_PROMPT_VERSION}-*-report.json")
    report = json.loads(path.read_text())
    assert report["prompt_version"] == p2.SIDES_PROMPT_VERSION == "pass2-v4"
    assert report["passed"] and report["problems"] == []
    assert report["items"] == PREVIOUS["items"] and report["summary"] == PREVIOUS["summary"]
    assert report["outcomes"] == PREVIOUS["outcomes"]
    assert (report["sides_recall"], report["topic_speakers"], report["side_speakers"]) == (1.0, 3, 3)
    assert len(report["sides_kept"]) == 3
    assert {"turn_id": "T40", "reason": "possible_minor"} in report["flags"]
    assert report["cost_usd"] == 0.001  # this pass only
    assert report["sides_from"].endswith("pass2-v1-20261210T110000Z-report.json")
    assert report["transcript"].endswith("transcribe-20261210T100000Z.txt")
    # the loader accepts it: run_at is in the name, the report carries its transcript
    from llm.claude import load_pass2 as lp

    row = lp.report_row(path, report)
    assert row["prompt_version"] == "pass2-v4" and row["passed"] and row["transcript_id"] == "transcribe-20261210T100000Z"


def test_a_failed_recall_reads_again_on_sonnet_and_keeps_its_answer(tmp_path):
    stored(tmp_path)
    ask = FakeAsk([reply(S2), reply(S2, S3, S4)])
    args = ns()
    assert p2.run_sides(args, ask=ask, audio_root=tmp_path) == 0
    assert [m for m, _ in ask.calls] == ["claude-haiku-5-5", p2.ESCALATION_MODEL]
    report = args.result
    assert report["model_used"] == p2.ESCALATION_MODEL and report["sides_recall"] == 1.0
    assert report["escalation_reasons"] and report["cost_usd"] == 0.002


def test_a_failed_recall_with_no_escalate_fails_and_is_not_loadable(tmp_path):
    # The stored read already gave this resident a side, so the short read adds no one (#3266) and still fails.
    folder = stored(tmp_path)
    before = {**PREVIOUS, "sides_kept": [{"speaker_label": "s1:S2", "side": "against", "role": "public"}]}
    (folder / "pass2-v1-20261210T110000Z-report.json").write_text(json.dumps(before))
    args = ns(no_escalate=True)
    assert p2.run_sides(args, ask=FakeAsk([reply(S2)]), audio_root=tmp_path) == 1
    assert args.result["passed"] is False and args.result["sides_recall"] < 0.8


def test_a_short_recall_that_adds_residents_is_kept(tmp_path):
    # #3266: the stored read gave no resident a side; the short read gives one, so it is kept and says why.
    stored(tmp_path)
    args = ns(no_escalate=True)
    assert p2.run_sides(args, ask=FakeAsk([reply(S2)]), audio_root=tmp_path) == 0
    assert args.result["passed"] is True and args.result["recall_short"] is True
    assert args.result["sides_recall"] < 0.8


def test_nothing_is_sent_over_the_cap(tmp_path):
    stored(tmp_path)
    ask = FakeAsk([])
    assert p2.run_sides(ns(cap_usd=0.0001), ask=ask, audio_root=tmp_path) == 2
    assert ask.calls == []


def test_nothing_is_sent_without_stored_files(tmp_path):
    (tmp_path / "vid").mkdir()
    ask = FakeAsk([])
    assert p2.run_sides(ns(), ask=ask, audio_root=tmp_path) == 2
    assert ask.calls == []


def test_a_gone_transcript_falls_back_to_the_newest_stored_one(tmp_path):
    folder = stored(tmp_path)
    (folder / "transcribe-20261210T100000Z.txt").rename(folder / "transcribe-20261210T120000Z-snapped.txt")
    path, _, _ = p2.stored_inputs(folder)
    assert path.name == "transcribe-20261210T120000Z-snapped.txt"
