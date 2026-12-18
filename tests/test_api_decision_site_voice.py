"""Release review v1.0.0-rc.1: "Why it matters" and "The big picture" never state a goal or judgement in our voice.

The decision page shows the AI summary's why_it_matters and big_picture as callouts. The API drops a sentence that
states an aim or verdict in our own voice (AGENTS.md #4493), trims a trailing ", ensuring ..." clause so the fact before
it stays, and keeps quotes, attributed speech and plain statements of what a measure does.
"""

from __future__ import annotations

from datetime import datetime

from api.neutral_voice import drop_site_voice_sentences, neutral_sentences
from tests.test_api_decision_provenance import DECISION, _Conn, _get

# Real values served for /api/decision/23d36f7eb2c419aab2bf164910e0269c (Hancock County, 2026-05-18).
HANCOCK_WHY = (
    "This process aims to balance economic development opportunities with community and environmental concerns, "
    "ensuring data centers are integrated thoughtfully into the county's landscape."
)
HANCOCK_BIG = (
    "As data center development accelerates, local governments are grappling with how to regulate this industry "
    "to maximize benefits and minimize potential drawbacks."
)


def test_hancock_why_it_matters_is_dropped() -> None:
    assert neutral_sentences(HANCOCK_WHY) is None


def test_hancock_big_picture_is_dropped() -> None:
    assert neutral_sentences(HANCOCK_BIG) is None


def test_plain_fact_is_kept() -> None:
    assert neutral_sentences("Residents will pay $12 more a month.") == "Residents will pay $12 more a month."


def test_quote_is_kept() -> None:
    s = '"We want this done thoughtfully," the chair said.'
    assert neutral_sentences(s) == s


def test_attributed_aim_is_kept() -> None:
    s = "The planning director said the goal is to ensure homes are protected."
    assert neutral_sentences(s) == s


def test_what_a_measure_does_is_kept() -> None:
    s = "The ordinance seeks to limit data centers to industrial zones."
    assert neutral_sentences(s) == s


def test_responsible_for_is_a_fact() -> None:
    s = "Public Works is responsible for road repairs."
    assert neutral_sentences(s) == s


def test_balanced_budget_is_kept() -> None:
    s = "The council approved a balanced budget of $4.2 million."
    assert neutral_sentences(s) == s


def test_trailing_ensuring_clause_is_trimmed() -> None:
    assert (
        neutral_sentences("The ordinance sets a 500-foot buffer, ensuring homes are protected.")
        == "The ordinance sets a 500-foot buffer."
    )


def test_only_the_judgement_sentence_is_dropped() -> None:
    s = "Residents will pay $12 more a month. The plan responsibly manages county growth."
    assert neutral_sentences(s) == "Residents will pay $12 more a month."


def test_empty_and_non_dict_pass_through() -> None:
    assert neutral_sentences("") is None
    assert neutral_sentences(None) is None
    assert drop_site_voice_sentences(None) is None
    assert drop_site_voice_sentences("not json") == "not json"


def test_only_site_voice_fields_change() -> None:
    sb = {"one_big_thing": "Hancock County is forming a committee.", "why_it_matters": HANCOCK_WHY,
          "big_picture": HANCOCK_BIG, "whats_next": "The committee will meet again."}
    out = drop_site_voice_sentences(sb)
    assert out["why_it_matters"] is None and out["big_picture"] is None
    assert out["one_big_thing"] == sb["one_big_thing"] and out["whats_next"] == sb["whats_next"]
    assert sb["why_it_matters"] == HANCOCK_WHY  # input not mutated


def test_route_serves_the_filtered_smart_brevity(monkeypatch) -> None:
    decision = {
        **DECISION,
        "extracted_at": datetime(2026, 5, 19, 8, 0),
        "smart_brevity": {
            "one_big_thing": "Hancock County is forming a committee on data center rules.",
            "why_it_matters": "Residents will pay $12 more a month. " + HANCOCK_WHY,
            "big_picture": HANCOCK_BIG,
        },
    }
    r = _get(monkeypatch, _Conn(decision, None))
    assert r.status_code == 200
    sb = r.json()["smart_brevity"]
    assert sb["why_it_matters"] == "Residents will pay $12 more a month."
    assert sb["big_picture"] is None
    assert sb["one_big_thing"] == "Hancock County is forming a committee on data center rules."


def test_trailing_clause_with_a_decimal_keeps_the_number_whole() -> None:
    # Review of #4578: the clause stopped at the "." in "2.5" and served "$4.50.5 years of repairs."
    s = "The fee rises to $4.50, ensuring the fund covers 2.5 years of repairs."
    assert neutral_sentences(s) == "The fee rises to $4.50."


def test_trailing_clause_keeps_the_following_sentence() -> None:
    s = "The fee rises to $4.50, ensuring the fund covers 2.5 years. Residents will pay $12 more a month."
    assert neutral_sentences(s) == "The fee rises to $4.50. Residents will pay $12 more a month."


def test_smart_brevity_with_nothing_left_is_none() -> None:
    # Review of #4578: a dict of emptied fields is not empty to the page, which drew bare "Why It Matters" headings.
    assert drop_site_voice_sentences({"why_it_matters": HANCOCK_WHY, "big_picture": HANCOCK_BIG}) is None
    assert drop_site_voice_sentences({"why_it_matters": HANCOCK_WHY, "one_big_thing": "", "whats_next": None}) is None


def test_decimal_point_does_not_end_the_trailing_clause() -> None:
    # Review of PR #4578: the trim stopped at "1." and served "Council approved the budget.2 million for roads."
    assert (
        neutral_sentences("Council approved the budget, ensuring $1.2 million for roads.")
        == "Council approved the budget."
    )


def test_ensure_that_says_what_a_measure_does_is_kept() -> None:
    # Real why_it_matters sentences (public.event_decision) that state what a measure does, with figures.
    s1 = "This ensures the water line's functionality and grants the city water transport rights for 50 years."
    s2 = (
        "The approval allows for the subdivision of a 4.7-acre parcel, but requires adjustments to ensure shared "
        "driveway access."
    )
    s3 = "The grant will cover 95% of the cost for essential equipment that ensures firefighters have adequate air supply."
    for s in (s1, s2, s3):
        assert neutral_sentences(s) == s


def test_ensure_with_a_figure_is_kept_and_a_bare_aim_is_dropped() -> None:
    s = "This agreement ensures the road will be improved, with the city's financial contribution capped at $400,000."
    assert neutral_sentences(s) == s
    assert neutral_sentences("Ensures development aligns with current city planning and zoning regulations.") is None
