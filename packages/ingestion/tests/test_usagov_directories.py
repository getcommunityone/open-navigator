"""Parser tests for the USAGov directory index (#2519). No network, no database."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from ingestion.usagov import directories as d

FIXTURE = Path(__file__).parent / "fixtures" / "usagov" / "local-governments.html"
NOW = datetime(2026, 12, 8, tzinfo=UTC)


def test_local_governments_lists_each_state_directory():
    rows = d.parse_page("local-governments", FIXTURE.read_text(encoding="utf-8"), NOW)
    assert len(rows) >= 50
    tx = [r for r in rows if r["state_code"] == "TX"]
    assert [r["link_url"] for r in tx] == ["https://directory.tml.org/"]
    assert tx[0]["state"] == "Texas" and tx[0]["link_text"] == "Texas (TX)"
    assert tx[0]["page_url"] == "https://www.usa.gov/local-governments"


def test_links_without_a_state_are_left_out():
    page = '<main><h1>T</h1><a href="#x">Skip</a><a href="/about">About</a><a href="https://x.gov" id="AL">Alabama (AL)</a></main>'
    rows = d.parse_page("p", page, NOW)
    assert [(r["state_code"], r["link_url"]) for r in rows] == [("AL", "https://x.gov")]
    assert rows[0]["page_title"] == "T"


def test_relative_links_become_absolute():
    rows = d.parse_page("p", '<main><a href="/states/ohio">Ohio (OH)</a></main>', NOW)
    assert rows[0]["link_url"] == "https://www.usa.gov/states/ohio"
