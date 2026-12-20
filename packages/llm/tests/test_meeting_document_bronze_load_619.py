"""The meeting_document loader writes bronze, not the served public table (#619)."""

from llm.gemini.meeting_document_enrichment import _MEETING_DOC_DDL


def test_meeting_document_loader_lands_bronze() -> None:
    assert "bronze.bronze_meeting_document" in _MEETING_DOC_DDL
    assert "public.meeting_document" not in _MEETING_DOC_DDL
    assert "PRIMARY KEY (jurisdiction_jid, meeting_date, doc_kind)" in _MEETING_DOC_DDL
