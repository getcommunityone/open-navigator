"""#1879: a plain-browse lens card says in one sentence what happened; a filtered card shows only its match."""

from __future__ import annotations

from api.routes.lenses import lead_in


def test_plain_browse_takes_the_first_sentence_of_the_summary() -> None:
    row = {"snippet": None, "summary": "A motion to approve a variance failed on a tie vote. Members raised insurance."}
    assert lead_in(row, q=None) == "A motion to approve a variance failed on a tie vote."


def test_a_long_first_sentence_is_cut_at_a_word_with_an_ellipsis() -> None:
    row = {"summary": "word " * 80}
    out = lead_in(row, q=None)
    assert out is not None and len(out) <= 201 and out.endswith("…") and "  " not in out


def test_under_a_content_filter_only_the_match_snippet_is_shown() -> None:
    assert lead_in({"snippet": "the <mark>jail</mark> plan", "summary": "Anything."}, q="jail") == "the <mark>jail</mark> plan"
    assert lead_in({"snippet": None, "summary": "Anything."}, q="jail") is None


def test_no_summary_means_no_sentence() -> None:
    assert lead_in({"summary": None}, q=None) is None
    assert lead_in({"summary": "   "}, q=None) is None
    assert lead_in({}, q=None) is None


def test_a_decimal_or_abbreviation_does_not_end_the_sentence() -> None:
    row = {"summary": "The board approved $1.5 million for St. Mary's road. Then it adjourned."}
    assert lead_in(row, q=None) == "The board approved $1.5 million for St. Mary's road."
