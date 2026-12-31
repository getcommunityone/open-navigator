"""Tests for ingestion.internet_archive.load_government_documents (#5880): no network, no database."""

from __future__ import annotations

from pathlib import Path

import pytest
from ingestion.internet_archive import load_government_documents as lgd

HEADER = "jurisdiction_id,original_url,capture_time,mime_type\n"
AGENDA = "https://www.a.gov/AgendaCenter/ViewFile/Agenda/_01052026-2915"


def _folder(tmp_path: Path, name: str, *lines: str, header: str = HEADER) -> Path:
    folder = tmp_path / name
    folder.mkdir()
    text = header + "".join(f"{line}\n" for line in lines)
    (folder / "documents.csv").write_text(text, encoding="utf-8")
    return folder


def test_each_address_is_read_once_per_place_with_its_newest_capture(tmp_path):
    one = _folder(
        tmp_path,
        "one",
        f"a_1,{AGENDA},2026-01-04T10:00:00Z,application/pdf",
        f"b_2,{AGENDA},2026-01-04T10:00:00Z,application/pdf",
    )
    two = _folder(
        tmp_path,
        "two",
        f"a_1,{AGENDA},2026-02-01T08:09:10Z,text/html",
        f"b_2,{AGENDA},2025-12-01T00:00:00Z,text/html",
    )
    documents, unusable = lgd.read_folders([one, two])
    assert unusable == 0
    assert [(d.jurisdiction_id, d.capture_time, d.mime_type) for d in documents] == [
        ("a_1", "2026-02-01T08:09:10Z", "text/html"),
        ("b_2", "2026-01-04T10:00:00Z", "application/pdf"),
    ]


def test_the_archived_copys_address():
    doc = lgd.Document("a_1", AGENDA, "2026-02-01T08:09:10Z", None)
    assert doc.archive_url == f"https://web.archive.org/web/20260201080910/{AGENDA}"
    assert doc.row() == ("a_1", AGENDA, doc.archive_url, "2026-02-01T08:09:10Z", None)


def test_a_line_that_cant_be_a_row_is_counted_and_left_out(tmp_path):
    folder = _folder(
        tmp_path,
        "one",
        f",{AGENDA},2026-01-04T10:00:00Z,application/pdf",
        "a_1,javascript:void(0),2026-01-04T10:00:00Z,text/html",
        f"a_1,{AGENDA},2026010410,application/pdf",
        f"a_1,{AGENDA},2026-02-30T10:00:00Z,application/pdf",
        'a_1,"https://a.gov/minutes/Jan 5, 2026.pdf",2026-01-04T10:00:00Z,',
    )
    documents, unusable = lgd.read_folders([folder])
    assert unusable == 4
    assert [(d.original_url, d.mime_type) for d in documents] == [
        ("https://a.gov/minutes/Jan 5, 2026.pdf", None)
    ]


def test_a_file_with_other_columns_is_refused(tmp_path):
    with pytest.raises(ValueError, match="columns"):
        lgd.read_folders([_folder(tmp_path, "one", "x,y", header="a,b\n")])


def test_without_apply_it_only_counts(tmp_path, monkeypatch):
    from ingestion.news import store

    monkeypatch.setattr(store, "connect", lambda *a: pytest.fail("the database was opened"))
    folder = _folder(tmp_path, "one", f"a_1,{AGENDA},2026-01-04T10:00:00Z,application/pdf")
    assert lgd.main(["--folder", str(folder)]) == 0
    assert lgd.main(["--folder", str(tmp_path / "none")]) == 2


def test_apply_writes_every_address_and_closes_the_connection(tmp_path, monkeypatch):
    from ingestion.news import store

    class _Conn:
        closed = False

        def close(self):
            self.closed = True

    conn, loaded = _Conn(), []

    def load(_conn, documents):
        loaded.extend(documents)
        return len(documents), 0

    monkeypatch.setattr(store, "connect", lambda *a: conn)
    monkeypatch.setattr(lgd, "load", load)
    folder = _folder(tmp_path, "one", f"a_1,{AGENDA},2026-01-04T10:00:00Z,application/pdf")
    assert lgd.main(["--folder", str(folder), "--apply"]) == 0
    assert [d.original_url for d in loaded] == [AGENDA] and conn.closed


def test_a_second_load_changes_only_a_newer_capture():
    sql = " ".join(lgd.UPSERT.split())
    assert "ON CONFLICT (jurisdiction_id, original_url) DO UPDATE" in sql
    assert sql.index("WHERE EXCLUDED.capture_time > held.capture_time") > sql.index("DO UPDATE")
    assert "PRIMARY KEY (jurisdiction_id, original_url)" in lgd.DDL
