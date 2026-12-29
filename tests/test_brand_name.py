"""The name is "CommunityOne Navigator". "Open Navigator" must not come back (owner, #4300).

It was renamed three times (#2350, #2351, #4244) and returned once (#3280), copied from files that still said it.
Code names such as ``open-navigator`` and the ``OpenNavigator`` user agents are not the written name and don't match.
Decision: web_docs/docs/development/brand-name.md
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

# The written name, also when a line break or comment marker splits it.
OLD_NAME = re.compile(r"\bopen[ \t]*(?:[ \t]|\n[ \t#*/>]*)navigator\b", re.IGNORECASE)

# Records of what was said or done at the time.
HISTORY = ("pull_requests/", ".playwright-mcp/", "web_docs/docs/development/archive/")

SEARCH_DATA = (
    "hidden alternateName, so search engines link the old name to the new one (#2351)"
)
DECISION = "records the decision and quotes the old name"
OUTSIDE = "must match a name set outside this repository"
EXCEPTIONS = {
    "web_app/index.html": SEARCH_DATA,
    "web_app/src/data/seo/routes.json": SEARCH_DATA,
    "web_docs/src/components/StructuredData.tsx": SEARCH_DATA,
    "web_docs/docs/operations/seo-sitelinks.md": SEARCH_DATA,
    "tests/test_seo.py": SEARCH_DATA,
    "tests/test_brand_name.py": DECISION,
    "web_app/src/components/SiteHeader.tsx": DECISION,
    "web_app/src/components/SiteHeader.test.tsx": DECISION,
    "web_docs/docs/development/brand-kit.md": DECISION,
    "web_docs/docs/development/brand-name.md": DECISION,
    "web_docs/docs/development/seo-brand-disambiguation.md": DECISION,
    "web_docs/docs/development/site-look-and-navigation.md": DECISION,
    "web_docs/docs/legal/data-deletion.md": OUTSIDE + ": the Facebook login app",
    "web_docs/docs/development/data-requests.md": OUTSIDE + ": a Google Drive folder",
    "apps/lakebase-serving-sync/README.md": OUTSIDE + ": a Databricks project",
    "apps/lakebase-serving-sync/templates/create-project.json": OUTSIDE
    + ": a Databricks project",
    "apps/rag-chat-app/setup.sh": OUTSIDE + ": a Databricks project",
    "templates/LESSONS-LEARNED-databricks-rag.md": OUTSIDE + ": a Databricks project",
    "prompts/openpublica_summary_rewrite.md": "prompt text changes only with a new prompt version",
    "api/chat_site_counts.py": "a list of single words to ignore, not the name",
    "web_app/src/utils/dataStory.test.ts": "a pattern that rejects the old name in captions",
}


def _files_with_old_name() -> set[str]:
    out = subprocess.run(
        ["git", "grep", "-lIiz", "navigator"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    found = set()
    for name in filter(None, out.split("\0")):
        if name.startswith(HISTORY):
            continue
        if OLD_NAME.search((REPO / name).read_text(encoding="utf-8", errors="replace")):
            found.add(name)
    return found


@pytest.fixture(scope="module")
def files_with_old_name() -> set[str]:
    if not (REPO / ".git").exists():
        pytest.skip("needs a git checkout")
    return _files_with_old_name()


def test_old_name_is_gone(files_with_old_name: set[str]) -> None:
    extra = sorted(files_with_old_name - EXCEPTIONS.keys())
    assert not extra, (
        f'Write "CommunityOne Navigator", not "Open Navigator", in: {extra}'
    )


def test_exceptions_are_still_needed(files_with_old_name: set[str]) -> None:
    stale = sorted(EXCEPTIONS.keys() - files_with_old_name)
    assert not stale, (
        f"These files no longer use the old name; remove them from EXCEPTIONS: {stale}"
    )


@pytest.mark.parametrize(
    "text", ["Open Navigator", "OPEN NAVIGATOR", "the Open\n# Navigator site"]
)
def test_pattern_catches_the_written_name(text: str) -> None:
    assert OLD_NAME.search(text)


@pytest.mark.parametrize(
    "text",
    ["open-navigator", "OpenNavigator/1.0", "open_navigator", "CommunityOne Navigator"],
)
def test_pattern_leaves_code_names_alone(text: str) -> None:
    assert not OLD_NAME.search(text)
