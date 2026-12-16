"""#2110: the known-answer test that decides whether a page is where a state posts its ballot measures."""

from __future__ import annotations

from ingestion.ballot_locations.matching import (
    MeasureCase,
    match_case,
    passes_bar,
    score,
    significant_words,
)

PAGE_2024 = """
2024 General Election - Statewide Ballot Measures
Amendment 1: Provides that the legislature may not impose a property tax on agricultural land. Passed.
Amendment No. 2 - Relating to the election of judges by district. Failed.
Proposition 118: Paid family and medical leave insurance program for workers.
"""
PAGE_2022 = "Measures on the November 8, 2022 ballot: Question 3, Allow sports betting at licensed casinos."
CASE_A1 = MeasureCase(
    "al-2024-a1", "Agricultural land property tax limit", 2024, "Amendment 1"
)
CASE_P118 = MeasureCase(
    "co-2024-p118", "Paid family and medical leave insurance program", 2024, None
)
CASE_Q3 = MeasureCase("md-2022-q3", "Sports wagering", 2022, "Question 3")


def test_label_match_with_type_word_and_year() -> None:
    m = match_case(CASE_A1, PAGE_2024, "https://sos.example.gov/2024")
    assert m.matched and m.how == "label"
    assert "Amendment 1" in m.passage


def test_label_variants_no_dot_and_number() -> None:
    case = MeasureCase("x", "Judges elected by district", 2024, "Amendment 2")
    assert match_case(case, PAGE_2024).matched


def test_title_words_match_inside_one_window() -> None:
    m = match_case(CASE_P118, PAGE_2024)
    assert m.matched and m.how == "title"
    assert "family and medical leave" in m.passage


def test_wrong_year_never_matches() -> None:
    old = MeasureCase(
        "al-2022-a1", "Agricultural land property tax limit", 2022, "Amendment 1"
    )
    assert not match_case(old, PAGE_2024).matched


def test_year_in_url_counts() -> None:
    page = "Question 3: Allow sports betting at licensed casinos."
    assert match_case(
        CASE_Q3, page, "https://elections.example.gov/2022/measures"
    ).matched


def test_same_label_different_type_does_not_match() -> None:
    case = MeasureCase("x", "Something unrelated entirely here", 2024, "Question 1")
    assert not match_case(case, PAGE_2024).matched


def test_short_title_without_label_is_not_matched_by_words() -> None:
    case = MeasureCase("x", "Tax", 2024, None)
    assert significant_words("Tax") == ["tax"]
    assert not match_case(case, PAGE_2024).matched


def test_score_recall_precision_and_bar() -> None:
    pages = [
        ("https://sos.example.gov/2024", PAGE_2024),
        (
            "https://sos.example.gov/news",
            "Office hours change for the holidays in 2024.",
        ),
    ]
    s, matches = score([CASE_A1, CASE_P118], pages, "https://sos.example.gov/2024")
    assert (s.cases, s.matched, s.recall) == (2, 2, 1.0)
    assert (s.pages, s.pages_listing_any, s.precision) == (2, 1, 0.5)
    assert all(m.passage for m in matches)
    assert passes_bar(s)

    s2, _ = score([CASE_A1, CASE_P118], pages, "https://sos.example.gov/news")
    assert s2.recall == 0.0 and not passes_bar(s2)


def test_bar_needs_cases_and_ninety_percent() -> None:
    nine_of_ten = [
        MeasureCase(str(i), f"Measure title words number {i}", 2024, f"Amendment {i}")
        for i in range(1, 11)
    ]
    page = "2024 ballot " + " ".join(f"Amendment {i}: text." for i in range(1, 10))
    s, _ = score(nine_of_ten, [("u", page)], "u")
    assert s.recall == 0.9 and passes_bar(s)
    s_empty, _ = score([], [("u", page)], "u")
    assert not passes_bar(s_empty)
