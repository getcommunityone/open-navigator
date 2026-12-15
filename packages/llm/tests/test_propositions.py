"""#1790: the proposition registry and v4 question builder. Jev is never called; nothing is sent."""

import csv
import re
from dataclasses import replace
from pathlib import Path

from llm.typesafe import propositions as pr

CURATED_CSV = (
    Path(__file__).resolve().parents[3] / "dbt_project" / "seeds" / "curated_topics.csv"
)
DOMESTIC_VIOLENCE_ID = 100013
VIRAL_TOPIC_ID = 100902
HEALTH_CARE_ACCESS_ID = 100144
JOBS_WORKFORCE_ID = 100145
ENTERTAINMENT_ID = 100146  # no Jev questions (#3770)

# The 75 CivicSearch themes, by group, from the design doc (Part C).
C1 = [
    "Homelessness issues", "Gun violence", "Drugs", "Fire department", "Emergency Medical Services",
    "Bicycle transportation", "Surveillance cameras", "Parks and Recreation", "Animal issues",
    "Traffic management", "Turf and grass", "Renewable energy",
]  # fmt: skip
C2 = [
    "Zoning regulations", "Land use", "Development projects", "Downtown development", "Annexation process",
    "Alcohol licensing", "Cannabis regulation", "Business licensing", "Building setbacks", "Fencing issues",
    "Signage regulations", "Airport operations", "Events and celebrations", "Public art", "Sports facilities",
    "Swimming pools",
]  # fmt: skip
C3 = [
    "Budget discussions", "Local taxation", "Municipal bonds", "Debt management", "Salary and compensation",
    "Water management", "Sewer infrastructure", "Stormwater management", "Waste management", "Affordable housing",
    "Tenant issues", "Public transit", "Sidewalk infrastructure", "Street lighting", "Tree management",
    "Climate sustainability", "Parking issues", "Public libraries", "Children, youth, childcare",
]  # fmt: skip
C4 = [
    "Local governance", "Language matters", "Insurance discussions", "Data analysis", "Food and dining",
    "Grant funding", "Equipment maintenance/replacement", "Non-profit fundraising", "Color references",
    "Bidding process", "Training and certification", "Financial audit", "Property ownership",
    "Roof, stairs, siding", "Building construction", "Contract negotiations", "Permit processes",
    "Planning process", "Vehicles and transportation", "Safety and security", "Police matters",
    "Boating and beaches", "Job applications", "Legal matters", "Education, schools, students",
    "Healthcare issues",
]  # fmt: skip
C_NONE = ["Racial issues", "Religion, prayer, church"]


def _curated() -> list[tuple[int, str]]:
    with CURATED_CSV.open(newline="") as fh:
        return [(int(r["topic_id"]), r["query_id"]) for r in csv.DictReader(fh)]


def test_every_proposition_is_well_formed() -> None:
    props = pr.all_propositions()
    assert props
    assert len({p.slug for p in props}) == len(props)
    for p in props:
        assert p.verb_phrase.strip()
        assert p.item.strip()
        assert p.kind in pr.KINDS
        assert p.slug.startswith(f"{p.topic_slug}.p")
        assert set(p.outcome_labels) <= set(pr.OUTCOME_LABELS)
        assert {"no_item", "unclear"} <= set(p.outcome_labels)
    for key, group in pr.PROPOSITIONS.items():
        assert all(p.topic_slug == key for p in group)
        assert len({p.topic_id for p in group}) == 1


def test_every_curated_topic_is_covered() -> None:
    ids = {p.topic_id for p in pr.all_propositions()}
    for topic_id, query_id in _curated():
        if topic_id in (DOMESTIC_VIOLENCE_ID, VIRAL_TOPIC_ID, HEALTH_CARE_ACCESS_ID, JOBS_WORKFORCE_ID, ENTERTAINMENT_ID):
            assert query_id in pr.DESCRIPTIVE_TOPICS
            assert query_id not in pr.PROPOSITIONS
        else:
            assert topic_id in ids, query_id
            assert query_id in pr.PROPOSITIONS


def test_the_75_themes_each_land_in_exactly_one_group() -> None:
    assert (len(C1), len(C2), len(C3), len(C4), len(C_NONE)) == (12, 16, 19, 26, 2)
    names = C1 + C2 + C3 + C4 + C_NONE
    assert len(names) == len(set(names)) == 75
    for name in names:
        homes = [
            name in pr.PROPOSITIONS or pr.theme_key(name) in pr.PROPOSITIONS,
            name in pr.REUSE,
            name in pr.DESCRIPTIVE_ONLY,
            name in pr.NO_READING,
        ]
        assert sum(homes) == 1, name
    assert set(C1) == set(pr.REUSE)
    assert set(C4) == pr.DESCRIPTIVE_ONLY
    assert set(C_NONE) == pr.NO_READING
    assert all(pr.theme_key(n) in pr.PROPOSITIONS for n in C2 + C3)


def test_reuse_targets_exist() -> None:
    slugs = {p.slug for p in pr.all_propositions()}
    for theme, targets in pr.REUSE.items():
        assert targets, theme
        assert set(targets) <= slugs, theme


def test_label_constants() -> None:
    assert len(pr.OUTCOME_LABELS) == 11
    assert (
        pr.PUBLIC_PRESENCE_LABELS[0] == "for_only"
        and "consent_vote" in pr.OFFICIALS_LABELS
    )
    assert pr.PUBLIC_BALANCE_LABELS == ("mostly_for", "mostly_against", "about_even")
    assert pr.ITEMS_LABELS == (
        "one_proposal",
        "several_different_proposals",
        "no_specific_proposal",
    )


def _two() -> tuple[pr.Proposition, ...]:
    return pr.PROPOSITIONS["homelessness-and-shelters"][:2]


def test_questions_for_full() -> None:
    qs, keys = pr.questions_for(_two(), balance=False)
    assert sorted(qs) == sorted(
        [
            "1.public_presence",
            "1.officials",
            "1.outcome",
            "2.public_presence",
            "2.officials",
            "2.outcome",
            "items",
        ]
    )
    assert keys == {"1": _two()[0].slug, "2": _two()[1].slug}
    assert list(qs["1.public_presence"]["criteria"]) == list(pr.PUBLIC_PRESENCE_LABELS)
    assert list(qs["1.officials"]["criteria"]) == list(pr.OFFICIALS_LABELS)
    assert list(qs["items"]["criteria"]) == list(pr.ITEMS_LABELS)
    assert list(qs["2.outcome"]["criteria"]) == list(_two()[1].outcome_labels)
    assert sum(1 for k in qs if k == "items") == 1


def test_balance_question_only_when_asked() -> None:
    without, _ = pr.questions_for(_two(), balance=False)
    with_balance, _ = pr.questions_for(_two(), balance=True)
    assert not any(k.endswith("public_balance") for k in without)
    assert [k for k in with_balance if k.endswith("public_balance")] == [
        "1.public_balance",
        "2.public_balance",
    ]
    assert list(with_balance["1.public_balance"]["criteria"]) == list(
        pr.PUBLIC_BALANCE_LABELS
    )


def test_prefilter_returns_reduced_set() -> None:
    qs, _ = pr.questions_for(_two(), balance=True, full=False)
    assert sorted(qs) == ["1.outcome", "2.outcome", "items"]
    assert list(qs["1.outcome"]["criteria"]) == list(pr.PREFILTER_OUTCOME_LABELS)


def test_item_name_is_in_the_verb_phrase() -> None:
    first, second = _two()
    qs, _ = pr.questions_for(
        (first, second),
        balance=False,
        item_names={first.slug: "the Oak Street warming center"},
    )
    assert "the Oak Street warming center" in qs["1.outcome"]["instructions"]
    assert "the Oak Street warming center" in qs["1.public_presence"]["instructions"]
    # Only the matching proposition names the item.
    assert "the Oak Street warming center" not in qs["2.outcome"]["instructions"]


def test_state_carries_each_propositions_exclusions_once() -> None:
    props = pr.PROPOSITIONS["guns"]
    state = pr.build_state("PASSAGE TEXT", props)
    assert state.startswith(pr.PREAMBLE)
    assert state.rstrip().endswith("PASSAGE TEXT")
    for n, prop in enumerate(props, start=1):
        assert f"Proposition {n}: {prop.verb_phrase}." in state
        if prop.excludes:
            assert state.count(prop.excludes) == 1
    # Exclusions travel in the state, not repeated in every question.
    qs, _ = pr.questions_for(props, balance=True)
    for prop in props:
        if prop.excludes:
            assert all(prop.excludes not in str(q) for q in qs.values())


def test_every_proposition_with_keyword_false_hits_has_exclusions() -> None:
    for topic, props in pr.PROPOSITIONS.items():
        assert any(p.excludes for p in props), topic


def test_question_version_is_stable_and_tracks_wording() -> None:
    p = _two()[0]
    v = pr.question_version(p)
    assert re.fullmatch(r"[0-9a-f]{12}", v)
    assert pr.question_version(p) == v
    assert (
        pr.question_version(replace(p, verb_phrase=p.verb_phrase + " in the downtown"))
        != v
    )
    assert pr.question_version(_two()[1]) != v


def test_question_version_tracks_the_preamble(monkeypatch) -> None:
    p = _two()[0]
    v = pr.question_version(p)
    monkeypatch.setattr(pr, "PREAMBLE", pr.PREAMBLE + " Extra rule.")
    assert pr.question_version(p) != v


def test_preamble_has_staff_summary_and_privacy_rules() -> None:
    text = pr.PREAMBLE.lower()
    assert (
        "not public comment" in text
        and "staff" in text
        and "residents told staff" in text
    )
    assert (
        "housing status" in text
        and "immigration status" in text
        and "sensitive trait" in text
    )
    assert "consent_vote" in text and "procedural_only" in text
    state = pr.build_state("PASSAGE TEXT")
    assert state.startswith(pr.PREAMBLE) and state.endswith("PASSAGE TEXT")


def test_label_text_never_names_a_sensitive_trait() -> None:
    dummy = pr.Proposition(
        slug="t.p1-x", topic_slug="t", topic_id=1, verb_phrase="approve the thing", item="thing",
        excludes="", notes="", outcome_labels=pr.OUTCOME_LABELS, kind="policy",
    )  # fmt: skip
    qs, _ = pr.questions_for([dummy], balance=True)
    banned = re.compile(
        r"race|racial|ethnic|religio|church|immigra|health|homeless|housing status|disab|patient",
        re.IGNORECASE,
    )
    for q in qs.values():
        for text in [q["instructions"], *q["criteria"].values()]:
            assert not banned.search(text), text


def test_headlines_keep_polarity() -> None:
    p = pr.PROPOSITIONS["bike-lanes"][1]
    qs, _ = pr.questions_for([p], balance=True)
    # The question line carries the fixed-direction verb phrase; labels say "for it" / "against it".
    for axis in ("public_presence", "public_balance", "officials", "outcome"):
        assert p.verb_phrase in qs[f"1.{axis}"]["instructions"]
    assert qs["1.public_presence"]["criteria"]["for_only"].startswith(
        "Public comment that took a side was for it"
    )
    assert qs["1.public_balance"]["criteria"]["mostly_for"].startswith(
        "Most public comment that took a side was for it"
    )


def test_mark_turns_marks_hand_overs_and_introductions() -> None:
    """#1995: Jev sees a speaker change where the chair hands over the floor or a speaker introduces themself."""
    from llm.typesafe.propositions import mark_turns

    assert (
        mark_turns("Chair: Next speaker. I support it.")
        == "Chair: Next speaker. >> I support it."
    )
    two = mark_turns(
        "Item 4 is open. My name is Bo and I support it. Thanks. My name is Cy and I oppose."
    )
    assert two.count(">>") == 2
    # A greeting right after a marked hand-over is the same speaker.
    one = mark_turns(
        "State your name and address for the record. Good evening. My name is Ann."
    )
    assert one.count(">>") == 1
    assert mark_turns("Next speaker. >> I oppose.") == "Next speaker. >> I oppose."
    assert mark_turns("No cues here.") == "No cues here."
    for t in (two, one):
        assert mark_turns(t) == t


def test_build_state_marks_turns_and_the_version_covers_it() -> None:
    from llm.typesafe import propositions as pr

    prop = pr.PROPOSITIONS["guns"][0]
    assert "Next speaker. >> I object." in pr.build_state(
        "Next speaker. I object.", [prop]
    )
    assert pr.PASSAGE_FORMAT == "turns-v1"


def test_homelessness_p6_is_added_without_moving_p1_to_p5_2102() -> None:
    """#2102: p6 joins the topic after p5; p1-p5 keep their question_versions, and encampments still reuse P3-P5 only."""
    props = pr.PROPOSITIONS["homelessness-and-shelters"]
    assert [p.slug.split(".", 1)[1] for p in props][-1] == "p6-relocate-out"
    p6 = props[-1]
    assert p6.kind == "policy" and p6.item == "homeless relocation program"
    assert "out of the jurisdiction" in p6.verb_phrase and "local residents" in p6.verb_phrase
    pinned = {
        "p1-continue-existing": "9bba3021e353",
        "p2-add-new-capacity": "b3511d226215",
        "p3-camping-rules": "cbe9a79b9e05",
        "p4-clear-encampment": "b98f65ec52d4",
        "p5-site": "15b56bfe5c52",
    }
    assert {p.slug.split(".", 1)[1]: pr.question_version(p) for p in props[:5]} == pinned
    assert [p.slug for p in pr.PROPOSITIONS["homeless-encampments"]] == [
        "homeless-encampments.p1-camping-rules",
        "homeless-encampments.p2-clear-encampment",
        "homeless-encampments.p3-site",
    ]
