"""Offline tests: no browser made to pass a bot check, and no made-up meeting date (#5618)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
from agents.advocacy import AdvocacyWriterAgent
from agents.parser import ParserAgent

_ROOT = Path(__file__).resolve().parents[3]
# A pattern, so this file doesn't hold the name it looks for.
_BROWSER = re.compile(r"undetected[-_. ]?chrome", re.IGNORECASE)
_DEPENDENCY_FILES = re.compile(r"(^|/)(requirements[^/]*\.txt|pyproject\.toml|uv\.lock|setup\.(py|cfg)|Dockerfile[^/]*)$")


def _tracked_files() -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=_ROOT, capture_output=True, text=True, check=True).stdout
    return out.splitlines()


def test_no_python_or_dependency_file_names_the_browser_made_to_pass_a_bot_check() -> None:
    checked = [f for f in _tracked_files() if f.endswith(".py") or _DEPENDENCY_FILES.search(f)]
    assert "requirements.txt" in checked and "packages/agents/agents/parser.py" in checked
    named = [
        f for f in checked if (_ROOT / f).is_file() and _BROWSER.search((_ROOT / f).read_text("utf-8", errors="ignore"))
    ]
    assert named == [], "A bot check means stop (AGENTS.md, Scraping)"


def test_no_docs_page_teaches_it() -> None:
    pages = [f for f in _tracked_files() if f.startswith("web_docs/docs/") and f.endswith((".md", ".mdx"))]
    assert pages
    assert [f for f in pages if (_ROOT / f).is_file() and _BROWSER.search((_ROOT / f).read_text("utf-8"))] == []


@pytest.mark.parametrize(
    ("content", "from_the_source", "expected"),
    [
        ("Minutes of March 3, 2026. Present: A, B", "2026-01-01", "March 3, 2026"),
        ("Minutes with no date", "2026-01-01", "2026-01-01"),
        ("Minutes with no date", None, None),
        ("Minutes with no date", "", None),
    ],
)
def test_a_document_without_a_date_has_no_date(content: str, from_the_source: str | None, expected: str | None) -> None:
    assert ParserAgent()._extract_date(content, from_the_source) == expected


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("meeting_date", "sentence"),
    [
        ("March 3, 2026", "as a vote is scheduled for March 3, 2026."),
        (None, "as a vote is scheduled."),
    ],
)
async def test_an_email_about_a_meeting_without_a_date_names_none(meeting_date: str | None, sentence: str) -> None:
    opportunity = {
        "document_id": "d1", "municipality": "Testville", "state": "AL", "meeting_date": meeting_date,
        "source_url": "https://example.org/d1", "topic": "water_fluoridation", "stance": "neutral", "intensity": "low",
        "urgency": "critical", "key_excerpts": [], "recommended_action": "",
    }  # fmt: skip
    email = await AdvocacyWriterAgent()._generate_email(opportunity, {"document_id": "d1"}, "critical_vote")
    assert sentence in email["body"]
    assert "None" not in email["body"]
