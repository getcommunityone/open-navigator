"""Offline tests of the free side-or-vote scorer (#3203): synthetic captions only, no database, no paid call."""

import json

import pytest
from llm.claude import side_vote_score as svs

DC = svs.topic_regex(["data center", "data centers", "hyperscale"])
# ~2,000 words of talk far from the topic
FILLER = " ".join(["the budget report was received"] * 400)

HEARING = (
    "we will now open the public hearing on the rezoning for the proposed data center please come to the podium "
    "and state your name and address for the record you have three minutes "
    "i live on county road nine and i oppose the data center because of the noise and the water "
    "i am concerned about my family "
    "motion to deny is there a second seconded all in favor aye any opposed the motion carries"
)
PASSING = "the mayor said the state is studying data centers in other counties"


def test_markers_are_counted_only_near_the_topic():
    mt = svs.MeetingText.from_text(
        HEARING + " " + FILLER + " " + "motion to adjourn second all in favor aye"
    )
    sig = svs.topic_signals(mt, DC)
    assert sig["topic_hits"] == 2
    # public hearing, podium, state your name, address for the record, three minutes
    assert sig["public_markers"] >= 5
    # motion, is there a second, seconded, all in favor, aye, any opposed, carries
    assert sig["vote_markers"] >= 6
    assert sig["stance_markers"] >= 3  # i live, oppose, concerned, my family
    # the adjournment vote is ~2,000 words after the last topic phrase: outside the window, not counted
    far = svs.MeetingText.from_text(
        PASSING + " " + FILLER + " motion to adjourn second all in favor aye"
    )
    assert svs.topic_signals(far, DC)["vote_markers"] == 0


def test_no_topic_phrase_means_no_markers():
    mt = svs.MeetingText.from_text(
        "public hearing motion second all in favor aye i oppose"
    )
    assert svs.topic_signals(mt, DC) == {
        "public_markers": 0,
        "vote_markers": 0,
        "stance_markers": 0,
        "topic_hits": 0,
        "agenda_hit": 0,
    }


def test_text_from_cues_joins_a_phrase_split_across_cues():
    cues = [(5.0, "a proposed data"), (0.0, "next item"), (9.0, "center on route nine")]
    mt = svs.MeetingText.from_text(svs.text_from_cues(cues))
    assert svs.topic_signals(mt, DC)["topic_hits"] == 1


def test_windows_merge_and_count_once():
    assert svs.windows([1000, 1100], before=100, after=200) == [(900, 1300)]
    assert svs.count_in([950, 1250, 1400], [(900, 1300)]) == 2


def test_score_orders_a_hearing_above_a_passing_mention():
    w = {
        "intercept": -3.0,
        "signals": {
            "public_markers": 0.5,
            "vote_markers": 0.5,
            "stance_markers": 0.2,
            "topic_hits": 0.8,
            "agenda_hit": 1.0,
        },
        "topic_base": dict.fromkeys(svs.TOPICS, 0.0),
        "cut": -1.5,
    }
    hearing = svs.topic_signals(svs.MeetingText.from_text(HEARING), DC)
    passing = svs.topic_signals(svs.MeetingText.from_text(PASSING + " " + FILLER), DC)
    assert (
        svs.score(hearing, "data-centers", w)
        > w["cut"]
        > svs.score(passing, "data-centers", w)
    )


def test_choose_cut_keeps_the_target_share_of_positives():
    scores = [5, 4, 3, 2, 1, 0, -1, -2, -3, -4]
    labels = [True, False, True, False, True, False, True, False, False, False]
    cut = svs.choose_cut(
        scores, labels, 0.75
    )  # 3 of the 4 positives: the third-highest positive
    assert cut == 1
    kept = sum(1 for s, y in zip(scores, labels, strict=True) if y and s >= cut)
    assert kept == 3


def test_precision_recall():
    pr = svs.precision_recall([True, True, False, False], [True, False, True, False])
    assert (pr["tp"], pr["fp"], pr["fn"], pr["tn"]) == (1, 1, 1, 1)
    assert pr["precision"] == 0.5 and pr["recall"] == 0.5
    assert svs.precision_recall([False], [False])["precision"] is None


def _synthetic_pairs(n=60):
    pairs, labels = [], {}
    for i in range(n):
        v = f"vid{i:03d}"
        good = i % 3 == 0
        sig = {
            "public_markers": 6 if good else i % 2,
            "vote_markers": 8 if good else 1,
            "stance_markers": 4 if good else 0,
            "topic_hits": 5 if good else 1,
            "agenda_hit": 0,
        }
        pairs.append(
            {"video_id": v, "topic": "traffic-safety", "signals": sig, "label": good}
        )
        labels[v] = good
    return pairs, labels


def test_cross_validation_scores_each_meeting_from_other_folds():
    pairs, labels = _synthetic_pairs()
    read, oof, cuts = svs.cross_validate(pairs, labels, folds=3, target=0.9)
    assert set(read) == set(labels) == set(oof)
    assert len(cuts) == 3
    # separable synthetic data: every good meeting is kept and most others skipped
    assert all(read[v] for v, y in labels.items() if y)
    assert sum(1 for v, y in labels.items() if not y and not read[v]) >= 30


def test_fold_of_is_stable_and_keeps_a_meeting_together():
    assert svs.fold_of("abc") == svs.fold_of("abc")
    assert 0 <= svs.fold_of("abc", 5) < 5
    assert svs.fold_of("abc", 5, salt="inner") in range(5)


def test_rare_side_topics_are_flagged():
    flagged = svs.rare_side_topics(
        {"data-centers": 12, "access-to-health-care": 0},
        {"data-centers": 51, "access-to-health-care": 28},
    )
    assert "access-to-health-care" in flagged and "data-centers" not in flagged
    assert "license-plate-readers" in flagged  # no read meeting with a side at all


def test_cost_per_hit():
    assert svs.cost_per_hit(10, 4) == 0.25
    assert svs.cost_per_hit(10, 0) is None
    assert svs.cost_per_hit(10, 4, screens=40) == pytest.approx(
        (1.0 + 0.1) / 4, abs=1e-3
    )


def test_score_pairs_marks_the_whole_meeting_read_when_one_topic_passes():
    w = {
        "intercept": -3.0,
        "signals": {
            "public_markers": 0.5,
            "vote_markers": 0.5,
            "stance_markers": 0.2,
            "topic_hits": 0.8,
            "agenda_hit": 1.0,
        },
        "topic_base": dict.fromkeys(svs.TOPICS, 0.0),
        "cut": -1.5,
    }
    phrases = {"data-centers": DC, "traffic-safety": svs.topic_regex(["speed bumps"])}
    texts = {
        "m1": ("captions", HEARING + " " + FILLER + " someone mentioned speed bumps"),
        "m2": ("localview", PASSING),
    }
    rows = svs.score_pairs(
        texts,
        [
            ("m1", "data-centers"),
            ("m1", "traffic-safety"),
            ("m2", "data-centers"),
            ("m3", "data-centers"),
        ],
        phrases,
        weights=w,
    )
    by = {(r["video_id"], r["topic_slug"]): r for r in rows}
    assert ("m3", "data-centers") not in by  # no transcript text: no row
    assert (
        by[("m1", "traffic-safety")]["score"]
        < w["cut"]
        <= by[("m1", "data-centers")]["score"]
    )
    assert (
        by[("m1", "traffic-safety")]["predicted"] == "read"
    )  # the read is per meeting
    assert by[("m2", "data-centers")]["predicted"] == "skip"
    r = by[("m1", "data-centers")]
    assert r["topic_id"] == 100001 and r["scorer_version"] == svs.SCORER_VERSION
    assert set(svs.SIGNALS) <= set(r)


def test_rank_meetings_highest_first_drops_skips_keeps_unscored_last(tmp_path):
    meetings = [{"video_id": v} for v in ("a", "b", "c", "d")]
    rows = [
        {"video_id": "a", "score": -0.5, "predicted": "read"},
        {"video_id": "b", "score": 1.5, "predicted": "read"},
        {"video_id": "b", "score": -4.0, "predicted": "read"},
        {"video_id": "c", "score": -3.0, "predicted": "skip"},
    ]
    p = tmp_path / "scores.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    ranked = svs.rank_meetings(meetings, svs.load_rows(p))
    assert [m["video_id"] for m in ranked] == ["b", "a", "d"]


def test_forecast_attributes_reads_and_costs():
    rep = {
        "topic_rates": {
            t: {"read_hit_rate": 0.5, "skip_hit_rate": 0.1, "base_rate": 0.25}
            for t in svs.TOPICS
        },
        "meeting_rates_at_shipped_cut": {"read_hit_rate": 0.5, "skip_hit_rate": 0.1},
        "meeting_base_rate": 0.3,
        "dont_pay": ["access-to-health-care"],
    }
    rows = [
        {
            "video_id": "m1",
            "topic_slug": "data-centers",
            "year": "2024",
            "predicted": "read",
        },
        {
            "video_id": "m1",
            "topic_slug": "access-to-health-care",
            "year": "2024",
            "predicted": "read",
        },
        {
            "video_id": "m2",
            "topic_slug": "data-centers",
            "year": "2025",
            "predicted": "skip",
        },
    ]
    fc = {(r["topic"], r["year"]): r for r in svs.forecast(rows, rep)["rows"]}
    dc = fc[("data-centers", "all")]
    assert (dc["candidates"], dc["predicted_reads"], dc["expected_hits"]) == (2, 1, 0.5)
    assert dc["usd_per_hit"] == 0.2 and dc["usd_per_hit_read_all"] == 0.4
    assert dc["expected_hits_skipped"] == 0.1
    assert (
        fc[("all", "all")]["predicted_reads"] == 1
        and fc[("all", "all")]["candidates"] == 2
    )
    assert fc[("access-to-health-care", "2024")]["dont_pay"] is True


def test_screen_report_counts_only_screened_and_read_meetings():
    lab = {k: set() for k in svs.LABEL_KINDS}
    lab["vote"].add(("m1", "traffic-safety"))
    lab["either"] = lab["either_any"] = lab["vote_any"] = set(lab["vote"])
    m_label = {k: {"m1": k != "side", "m2": False} for k in svs.LABEL_KINDS}
    screens = {
        "m1": {"decision": "read", "topics": [{"topic_id": "traffic-safety"}]},
        "m2": {"decision": "read", "topics": []},
        "m9": {"decision": "skip", "topics": []},
    }
    rep = svs.screen_report(
        screens,
        ["m1", "m2"],
        [("m1", "traffic-safety")],
        lab,
        m_label,
        {"m1": True, "m2": False},
    )
    assert rep["screened_and_read"] == 2 and rep["screen_skipped_not_read"] == 1
    assert rep["meeting"]["either"]["precision"] == 0.5
    assert rep["scorer_then_screen"]["either"]["recall"] == 1.0


def test_rank_meetings_reads_a_row_without_a_decision():
    meetings = [{"video_id": "a"}, {"video_id": "b"}]
    rows = [
        {"video_id": "a", "score": -5.0},
        {"video_id": "b", "score": 1.0, "predicted": "skip"},
    ]
    assert [m["video_id"] for m in svs.rank_meetings(meetings, rows)] == ["a"]


def test_fit_with_one_label_falls_back_to_the_base_rate():
    pairs = [
        {
            "video_id": f"v{i}",
            "topic": "traffic-safety",
            "signals": dict.fromkeys(svs.SIGNALS, i),
            "label": False,
        }
        for i in range(4)
    ]
    w = svs.fit(pairs)
    assert w["intercept"] < 0 and set(w["signals"].values()) == {0.0}
    with pytest.raises(ValueError):
        svs.fit([])


def test_fit_recovers_the_direction_of_a_signal():
    pairs, _ = _synthetic_pairs(90)
    w = svs.fit(pairs)
    assert w["signals"]["vote_markers"] > 0 and w["signals"]["topic_hits"] > 0


def test_candidates_read_one_copy_per_meeting() -> None:
    # #3218: a copy whose meeting (any copy with the same meeting_key) was read is skipped, and an Open Publica copy
    # gives way to its YouTube copy when both are candidates for the topic.
    from llm.claude import side_vote_score as svs

    sql = " ".join(svs.CANDIDATES_SQL.split())
    assert "left join gold.meeting_source_map k on k.source_id = l.video_id" in sql
    assert "where k2.meeting_key = l.meeting_key" in sql
    # #3272: "Part 2" holds words Part 1 doesn't, so neither part stands in for the other.
    assert "when k.match_rule = 'same_meeting_part' then l.video_id" in sql
    assert "k2.match_rule <> 'same_meeting_part'" in sql
    assert "y.video_id = l.meeting_key and y.topic_id = l.topic_id" in sql
    assert sql.count("%s") == 4


def test_screen_report_scores_v2_sides_and_votes_on_their_own_labels_3212():
    lab = {k: set() for k in svs.LABEL_KINDS}
    m_label = {
        "side": {"m1": True, "m2": False, "m3": False},
        "vote": {"m1": False, "m2": True, "m3": False},
        "either": {"m1": True, "m2": True, "m3": False},
    }
    m_label.update({k: dict(m_label["either"]) for k in ("vote_any", "either_any")})
    screens = {
        "m1": {
            "decision": "read",
            "prompt_version": "topic-screen-v2",
            "topics": [{"topic_id": "traffic-safety", "kind": "public_side"}],
        },
        "m2": {
            "decision": "read",
            "prompt_version": "topic-screen-v2",
            "topics": [{"topic_id": "traffic-safety", "kind": "public_side"}],
        },
        "m3": {"decision": "skip", "prompt_version": "topic-screen-v2", "topics": []},
    }
    rep = svs.screen_report(
        screens,
        ["m1", "m2", "m3"],
        [],
        lab,
        m_label,
        {"m1": True, "m2": True, "m3": True},
    )
    by = rep["meeting_by_kind"]
    assert by["side"]["precision"] == 0.5 and by["side"]["recall"] == 1.0
    assert by["vote"]["recall"] == 0.0
    assert by["either"]["precision"] == 1.0 and by["either"]["recall"] == 1.0


def test_load_screen_rows_reads_one_version_only_3212(tmp_path):
    for vid, ver, decision in [
        ("a", "topic-screen-v1", "read"),
        ("b", "topic-screen-v2", "skip"),
    ]:
        d = tmp_path / vid
        d.mkdir()
        (d / f"{ver}-claude-haiku-5-5-row.json").write_text(
            json.dumps({"video_id": vid, "decision": decision})
        )
    (tmp_path / "al2026-rest-screen.json").write_text(
        json.dumps([{"video_id": "c", "decision": "read"}])
    )
    assert set(svs.load_screen_rows(tmp_path)) == {"a", "c"}
    assert set(svs.load_screen_rows(tmp_path, "topic-screen-v2")) == {"b"}


def test_screen_report_gives_v1_rows_no_meeting_by_kind_3212():
    lab = {k: set() for k in svs.LABEL_KINDS}
    m_label = {k: {"m1": True} for k in svs.LABEL_KINDS}
    screens = {
        "m1": {
            "decision": "read",
            "prompt_version": "topic-screen-v1",
            "topics": [{"topic_id": "t", "kind": "vote"}],
        }
    }
    assert "meeting_by_kind" not in svs.screen_report(
        screens, ["m1"], [], lab, m_label, {"m1": True}
    )
