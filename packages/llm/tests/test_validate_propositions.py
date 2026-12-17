"""#1792: the known-answer harness and the written fixtures for the nine pilot topics. Jev is never called."""

import pytest
from llm.typesafe import validate_propositions as vp
from llm.typesafe.propositions import PROPOSITIONS, mark_turns

PILOT = [
    "homelessness-and-shelters", "traffic-safety", "parks-funding", "bike-lanes", "guns",
    "short-term-rentals", "pickleball", "license-plate-readers", "water-fluoridation",
]  # fmt: skip


@pytest.fixture(scope="module")
def files():
    return {t: vp.load_topic(t) for t in PILOT}


@pytest.mark.parametrize("topic", PILOT)
def test_fixtures_load_and_pass_every_check(files, topic) -> None:
    ff = files[topic]
    assert ff.topic == topic
    assert vp.check_fixtures(ff) == []


@pytest.mark.parametrize("topic", PILOT)
def test_every_proposition_has_the_minimums_and_cases(files, topic) -> None:
    rows = vp.group(files[topic].items)
    for prop in PROPOSITIONS[topic]:
        group = rows[(prop.slug, "public_presence")]
        assert (
            sum(r.expected_label in vp.DIRECTIONAL["public_presence"] for r in group)
            >= 25
        )
        assert (
            sum(r.expected_label in vp.NEGATIVE["public_presence"] for r in group) >= 20
        )
        assert vp.required_cases(prop) <= {r.case for r in group}


def test_check_fixtures_flags_bad_label_unknown_proposition_and_stale_version(
    files,
) -> None:
    ff = files["guns"]
    bad = vp.FixtureFile(
        ff.topic,
        {**ff.question_versions, "guns.p1-gun-measure": "000000000000"},
        [
            vp.FixtureItem(
                "a",
                "x",
                "guns.p1-gun-measure",
                "public_presence",
                "mostly_for",
                "plain_for",
            ),
            vp.FixtureItem(
                "b", "x", "guns.nope", "public_presence", "for_only", "plain_for"
            ),
        ],
    )
    text = "\n".join(vp.check_fixtures(bad))
    assert "not a public_presence label" in text
    assert "unknown proposition guns.nope" in text
    assert "question_version" in text


def test_requests_carry_the_state_and_only_the_axis_question(files) -> None:
    item = files["guns"].items[0]
    state, q = vp.build_request(item)
    assert mark_turns(item.passage) in state and list(q) == [f"1.{item.axis}"]
    _, shuffled = vp.build_request(item, "shuffle")
    assert list(shuffled["1.public_presence"]["criteria"]) == list(
        reversed(list(q["1.public_presence"]["criteria"]))
    )
    _, para = vp.build_request(item, "paraphrase")
    assert (
        para["1.public_presence"]["instructions"]
        != q["1.public_presence"]["instructions"]
    )
    assert para["1.public_presence"]["criteria"] == q["1.public_presence"]["criteria"]


def test_estimate_counts_four_requests_per_item(files) -> None:
    est = vp.estimate(files["pickleball"].items, 0.042)
    assert est["requests"] == 4 * len(files["pickleball"].items)
    assert est["usd"] == pytest.approx(est["input_tokens"] * 0.042 / 1_000_000)


def _items(labels: list[tuple[str, str]]) -> list[vp.FixtureItem]:
    return [
        vp.FixtureItem(
            f"i{n}", "p", "guns.p1-gun-measure", "public_presence", exp, case
        )
        for n, (exp, case) in enumerate(labels)
    ]


def test_score_bars() -> None:
    labels = [("for_only", "plain_for")] * 25 + [("did_not_speak", "wrong_topic")] * 20
    items = _items(labels)
    perfect = {i.id: i.expected_label for i in items}
    assert vp.score_axis(items, perfect, "public_presence")["written_passed"]
    one_false = {**perfect, items[-1].id: "for_only"}
    assert vp.score_axis(items, one_false, "public_presence")["written_passed"]
    two_false = {**one_false, items[-2].id: "against_only"}
    s = vp.score_axis(items, two_false, "public_presence")
    assert not s["written_passed"] and s["false_directional"] == 2
    low = {i.id: "unclear" for i in items[:6]} | {
        i.id: i.expected_label for i in items[6:]
    }
    assert not vp.score_axis(items, low, "public_presence")[
        "written_passed"
    ]  # 39/45 = 0.867
    assert not vp.score_axis(items[:30], perfect, "public_presence")[
        "written_passed"
    ]  # too few


def test_consistency_checks() -> None:
    items = _items(
        [("did_not_speak", "wrong_topic")] * 4 + [("for_only", "plain_for")] * 16
    )
    base = {i.id: i.expected_label for i in items}
    assert vp.stability(base, dict(base)) == 1.0
    flipped = {**base, items[5].id: "against_only"}
    assert vp.stability(base, flipped) == pytest.approx(19 / 20)
    assert vp.wrong_topic_rate(items, base) == 1.0
    assert vp.wrong_topic_rate(items, {**base, items[0].id: "for_only"}) == 0.75
    runs = {"base": base, "rerun": base, "shuffle": flipped, "paraphrase": base}
    assert vp.score_consistency(items, runs)["shuffle"] == pytest.approx(0.95)


def test_report_marks_validation_passed(files) -> None:
    ff = files["guns"]
    runs = {v: {i.id: i.expected_label for i in ff.items} for v in vp.VARIANTS}
    doc = vp.report(ff, runs)
    ax = doc["propositions"]["guns.p1-gun-measure"]["axes"]["public_presence"]
    assert ax["validation_passed"] and doc["schema_version"] == 1
    runs["base"][ff.items[0].id] = "unclear"
    ax = vp.report(ff, runs)["propositions"]["guns.p1-gun-measure"]["axes"][
        "public_presence"
    ]
    assert ax["consistency"]["rerun"] < 1.0


def test_dry_run_sends_nothing_and_live_run_needs_max_usd(monkeypatch, capsys) -> None:
    def boom(*a, **k):
        raise AssertionError("Jev must not be called")

    monkeypatch.setattr(vp, "run_live", boom)
    assert vp.main(["--topic", "water-fluoridation", "--dry-run"]) == 0
    with pytest.raises(SystemExit) as exc:
        vp.main(["--topic", "water-fluoridation"])
    assert exc.value.code == 2  # argparse error: --max-usd missing


def test_live_run_refuses_above_max_usd(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(
        vp,
        "run_live",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not run")),
    )
    with pytest.raises(SystemExit, match="refusing to run"):
        vp.main(
            [
                "--topic",
                "water-fluoridation",
                "--max-usd",
                "0.0001",
                "--out-dir",
                str(tmp_path),
            ]
        )
    assert list(tmp_path.iterdir()) == []


def test_score_axis_lists_every_miss() -> None:
    """#1991: the results file names each item the base run got wrong, with what Jev answered."""
    items = [
        vp.FixtureItem("a", "p", "x.p1", "public_presence", "for_only", "plain_for"),
        vp.FixtureItem(
            "b", "p", "x.p1", "public_presence", "did_not_speak", "officials_only"
        ),
    ]
    sc = vp.score_axis(items, {"a": "for_only", "b": "no_stance"}, "public_presence")
    assert sc["misses"] == [
        {
            "id": "b",
            "case": "officials_only",
            "expected": "did_not_speak",
            "got": "no_stance",
        }
    ]


def test_wrong_topic_on_the_officials_axis_accepts_no_stance_or_unclear() -> None:
    items = [
        vp.FixtureItem(
            f"o{n}", "p", "guns.p1-gun-measure", "officials", "no_stance", "wrong_topic"
        )
        for n in range(4)
    ]
    answers = {"o0": "no_stance", "o1": "unclear", "o2": "no_stance", "o3": "for_only"}
    assert vp.wrong_topic_rate(items, answers) == 0.75


def test_officials_no_side_labels_score_as_one_answer() -> None:
    """#2039 owner decision: no_stance / consent_vote / procedural_only / unclear are one answer on officials."""
    assert (
        vp.scored_label("officials", "unclear")
        == vp.scored_label("officials", "no_stance")
        == "no_side"
    )
    assert vp.scored_label("officials", "procedural_only") == "no_side"
    assert vp.scored_label("officials", "for_only") == "for_only"
    assert (
        vp.scored_label("public_presence", "unclear") == "unclear"
    )  # public axis unchanged


def test_stability_merges_officials_no_side_only() -> None:
    a = {"x": "no_stance", "y": "unclear"}
    b = {"x": "unclear", "y": "no_stance"}
    assert vp.stability(a, b, {"x": "officials", "y": "public_presence"}) == 0.5


# --- prefilter items (#1982) --------------------------------------------------------------------------------------


@pytest.mark.parametrize("topic", PILOT)
def test_every_proposition_gets_prefilter_items_from_its_officials_passages(files, topic) -> None:
    ff = files[topic]
    pre = vp.prefilter_items(ff)
    assert pre and {i.axis for i in pre} == {vp.PREFILTER_AXIS}
    officials = {i.id: i for i in ff.items if i.axis == "officials"}
    for it in pre:
        src = officials[it.id.removesuffix(":prefilter")]
        assert it.passage == src.passage and it.case == src.case
        assert it.expected_label == ("no_item" if src.case in vp.PREFILTER_ABSENT_CASES else "item_present")
    for slug in {p.slug for p in PROPOSITIONS[topic]}:
        rows = [i for i in pre if i.proposition == slug]
        assert sum(i.expected_label == "item_present" for i in rows) >= vp.MIN_DIRECTIONAL
        assert any(i.expected_label == "no_item" for i in rows)
    assert set(pre) <= set(vp.asked_items(ff).items)


def test_prefilter_request_is_exactly_the_screens_cheap_question(files) -> None:
    from llm.typesafe.propositions import questions_for

    it = vp.prefilter_items(files["pickleball"])[0]
    state, q = vp.build_request(it)
    prop = vp._registry()[it.proposition]
    cheap, _ = questions_for([prop], balance=False, full=False, public=False)
    assert q == {"1.outcome": cheap["1.outcome"]} and vp.question_key(it) == "1.outcome"
    assert tuple(q["1.outcome"]["criteria"]) == vp.PREFILTER_LABELS
    assert it.passage[:40] in state


def test_a_false_no_item_fails_the_prefilter() -> None:
    present = [
        vp.FixtureItem(f"p{n}", "x", "pickleball.p1", vp.PREFILTER_AXIS, "item_present", "plain_for") for n in range(30)
    ]
    absent = [vp.FixtureItem(f"a{n}", "x", "pickleball.p1", vp.PREFILTER_AXIS, "no_item", "wrong_topic") for n in range(3)]
    items = present + absent
    perfect = {i.id: i.expected_label for i in items}
    s = vp.score_axis(items, perfect, vp.PREFILTER_AXIS)
    assert s["written_passed"] and s["false_no_item"] == 0
    assert vp.score_axis(items, {**perfect, "p0": "no_item"}, vp.PREFILTER_AXIS)["written_passed"]  # one allowed
    two = vp.score_axis(items, {**perfect, "p0": "no_item", "p1": "no_item"}, vp.PREFILTER_AXIS)
    assert not two["written_passed"] and two["false_no_item"] == 2
    # a false item_present only costs money: the cheap pass sends it on to the full questions
    assert vp.score_axis(items, {**perfect, "a0": "item_present"}, vp.PREFILTER_AXIS)["false_no_item"] == 0


def test_budget_outcome_fixtures_meet_the_bars_and_cover_every_case() -> None:
    """#1792 outcome axis: budget is the first topic with written outcome passages (2026-12-16)."""
    ff = vp.load_topic("budget")
    assert vp.check_fixtures(ff) == []
    rows = vp.group(ff.items)
    for prop in PROPOSITIONS["budget"]:
        group = rows[(prop.slug, "outcome")]
        labels = {r.expected_label for r in group}
        assert labels <= set(prop.outcome_labels)
        directional = sum(r.expected_label in vp.DIRECTIONAL["outcome"] for r in group)
        negatives = sum(r.expected_label in vp.NEGATIVE["outcome"] for r in group)
        assert directional >= vp.MIN_DIRECTIONAL
        assert negatives >= vp.MIN_NEGATIVE
        assert vp.required_cases(prop) <= {r.case for r in group}
        # wrong-topic passages expect a label the wrong-topic check accepts
        assert {r.expected_label for r in group if r.case == "wrong_topic"} <= vp.WRONG_TOPIC_OK
        # every outcome a budget item can reach, except unclear, is exercised
        assert {"adopted", "adopted_with_changes", "rejected", "referred_or_studied", "continued"} <= labels
        assert {"discussed_no_action", "no_item"} <= labels


def test_pickleball_outcome_fixtures_meet_the_bars_and_cover_every_case() -> None:
    """#1792 outcome axis: pickleball is the second topic with written outcome passages (2026-12-16)."""
    ff = vp.load_topic("pickleball")
    assert vp.check_fixtures(ff) == []
    rows = vp.group(ff.items)
    for prop in PROPOSITIONS["pickleball"]:
        group = rows[(prop.slug, "outcome")]
        labels = {r.expected_label for r in group}
        assert labels <= set(prop.outcome_labels)
        assert sum(r.expected_label in vp.DIRECTIONAL["outcome"] for r in group) >= vp.MIN_DIRECTIONAL
        assert sum(r.expected_label in vp.NEGATIVE["outcome"] for r in group) >= vp.MIN_NEGATIVE
        assert vp.required_cases(prop) <= {r.case for r in group}
        assert {r.expected_label for r in group if r.case == "wrong_topic"} <= vp.WRONG_TOPIC_OK
        assert {"adopted", "adopted_with_changes", "rejected", "referred_or_studied", "continued"} <= labels
        assert {"discussed_no_action", "no_item"} <= labels
        # The passages are pickleball's own: no budget wording carried over from the templates.
        assert not any("budget" in r.passage.lower() for r in group)


def test_bike_lanes_outcome_fixtures_meet_the_bars_and_cover_every_case() -> None:
    """#1792 outcome axis: bike lanes is the third topic with written outcome passages (2026-12-16)."""
    ff = vp.load_topic("bike-lanes")
    assert vp.check_fixtures(ff) == []
    rows = vp.group(ff.items)
    for prop in PROPOSITIONS["bike-lanes"]:
        group = rows[(prop.slug, "outcome")]
        labels = {r.expected_label for r in group}
        assert labels <= set(prop.outcome_labels)
        assert sum(r.expected_label in vp.DIRECTIONAL["outcome"] for r in group) >= vp.MIN_DIRECTIONAL
        assert sum(r.expected_label in vp.NEGATIVE["outcome"] for r in group) >= vp.MIN_NEGATIVE
        assert vp.required_cases(prop) <= {r.case for r in group}
        assert {r.expected_label for r in group if r.case == "wrong_topic"} <= vp.WRONG_TOPIC_OK
        assert {"rejected", "referred_or_studied", "continued", "discussed_no_action", "no_item"} <= labels
        # A removal is read against removing the lane: passing it is a removal, never "adopted".
        if prop.kind == "repeal":
            assert "repealed_or_removed" in labels and "adopted" not in labels
        else:
            assert {"adopted", "adopted_with_changes"} <= labels
        # The passages are bike lanes' own: no pickleball or budget wording carried over from the templates.
        assert not any(w in r.passage.lower() for r in group for w in ("pickleball", "budget"))


def test_water_fluoridation_outcome_fixtures_meet_the_bars_and_cover_every_case() -> None:
    """#1792 outcome axis: water fluoridation is the fourth topic with written outcome passages (2026-12-16)."""
    ff = vp.load_topic("water-fluoridation")
    assert vp.check_fixtures(ff) == []
    rows = vp.group(ff.items)
    for prop in PROPOSITIONS["water-fluoridation"]:
        group = rows[(prop.slug, "outcome")]
        labels = {r.expected_label for r in group}
        assert labels <= set(prop.outcome_labels)
        assert sum(r.expected_label in vp.DIRECTIONAL["outcome"] for r in group) >= vp.MIN_DIRECTIONAL
        assert sum(r.expected_label in vp.NEGATIVE["outcome"] for r in group) >= vp.MIN_NEGATIVE
        assert vp.required_cases(prop) <= {r.case for r in group}
        assert {r.expected_label for r in group if r.case == "wrong_topic"} <= vp.WRONG_TOPIC_OK
        assert {"rejected", "referred_or_studied", "continued", "discussed_no_action", "no_item"} <= labels
        # A passed referral is its own outcome, placed_on_ballot: never "adopted", even when amended.
        if "placed_on_ballot" in prop.outcome_labels:
            assert "placed_on_ballot" in labels
            assert not labels & {"adopted", "adopted_with_changes"}
        else:
            assert {"adopted", "adopted_with_changes"} <= labels
        # The passages are fluoridation's own: no wording carried over from the other topics' templates.
        assert not any(w in r.passage.lower() for r in group for w in ("pickleball", "budget", "bike"))


def test_license_plate_readers_outcome_fixtures_meet_the_bars_and_cover_every_case() -> None:
    """#1792 outcome axis: license plate readers is the fifth topic with written outcome passages (2026-12-16)."""
    ff = vp.load_topic("license-plate-readers")
    assert vp.check_fixtures(ff) == []
    rows = vp.group(ff.items)
    for prop in PROPOSITIONS["license-plate-readers"]:
        group = rows[(prop.slug, "outcome")]
        assert len(group) == 53
        labels = {r.expected_label for r in group}
        assert labels <= set(prop.outcome_labels)
        assert sum(r.expected_label in vp.DIRECTIONAL["outcome"] for r in group) >= vp.MIN_DIRECTIONAL
        assert sum(r.expected_label in vp.NEGATIVE["outcome"] for r in group) >= vp.MIN_NEGATIVE
        assert vp.required_cases(prop) <= {r.case for r in group}
        assert {r.expected_label for r in group if r.case == "wrong_topic"} <= vp.WRONG_TOPIC_OK
        assert {"rejected", "referred_or_studied", "continued", "discussed_no_action", "no_item"} <= labels
        # Removing the readers is a repeal: a passed removal, even as amended, is repealed_or_removed, never adopted.
        if "repealed_or_removed" in prop.outcome_labels:
            assert "repealed_or_removed" in labels
            assert not labels & {"adopted", "adopted_with_changes"}
            assert {r.expected_label for r in group if r.case == "amendment_request"} == {"repealed_or_removed"}
        else:
            assert {"adopted", "adopted_with_changes"} <= labels
        # The passages are the readers' own: no wording carried over from the other topics' templates.
        assert not any(
            w in r.passage.lower() for r in group for w in ("pickleball", "budget", "bike", "fluorid", "water")
        )
