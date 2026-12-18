"""#4634: Meetings' Relevance sort puts meetings named for the query first; the date sorts are unchanged."""

from __future__ import annotations

from api.routes import search_postgres as sp


def test_relevance_orders_by_rel_then_analyzed_then_newest():
    assert (
        sp.meeting_order_sql(None)
        == "rel DESC, is_analyzed DESC, iso_date DESC NULLS LAST, row_id DESC"
    )


def test_date_sorts_order_by_date_alone():
    assert sp.meeting_order_sql("DESC") == "iso_date DESC NULLS LAST, row_id DESC"
    assert sp.meeting_order_sql("ASC") == "iso_date ASC NULLS LAST, row_id ASC"


def test_analyzed_meeting_relevance_levels():
    sql = sp.meeting_relevance_sql(
        "em", 3, summary=True, decision_match="plainto_tsquery('english', $2)"
    )
    assert sql.startswith(
        "(CASE WHEN em.body_name ~* $3 THEN 3 WHEN em.meeting_summary ~* $3 THEN 2 "
    )
    assert (
        "WHEN em.jurisdiction_name ~* $3 OR em.city ~* $3 OR EXISTS (SELECT 1 FROM event_decision d"
        in sql
    )
    assert "d.search_tsv @@ plainto_tsquery('english', $2)) THEN 1 ELSE 0 END)" in sql
    assert sp.meeting_relevance_sql("em", None, summary=True) == "0"


def test_relevance_pool_takes_title_matches_first_from_any_date():
    order = sp.transcript_pool_order_sql(None, 3)
    assert order.startswith("(ed.event_title ~* $3) DESC, ed.event_date DESC")


def test_date_sorts_and_browse_pool_by_date():
    assert (
        sp.transcript_pool_order_sql("DESC", 3)
        == "ed.event_date DESC NULLS LAST, ed.event_document_id DESC"
    )
    # Oldest first reaches the oldest matches, not the oldest of the newest pool.
    assert (
        sp.transcript_pool_order_sql("ASC", 3)
        == "ed.event_date ASC NULLS LAST, ed.event_document_id ASC"
    )
    assert (
        sp.transcript_pool_order_sql(None, None)
        == "ed.event_date DESC NULLS LAST, ed.event_document_id DESC"
    )


def test_word_pattern_is_whole_words():
    """ "oral health" names an Oral Health Coalition, not a Behavioral Health Committee."""
    import re

    def hits(q: str, text: str) -> bool:
        return (
            re.search(
                sp.word_pattern(q).replace(r"\m", r"\b").replace(r"\M", r"\b"),
                text,
                re.IGNORECASE,
            )
            is not None
        )

    assert sp.word_pattern("oral health") == r"\moral\s+health\M"
    assert sp.word_pattern('"oral health"') == r"\moral\s+health\M"
    assert hits("oral health", "Oral Health Coalition") and hits(
        "oral health", "oral  health day"
    )
    assert not hits("oral health", "Behavioral Health Committee")
    assert sp.word_pattern("C++ (code)") == r"\mC\+\+\s+\(code\)"
