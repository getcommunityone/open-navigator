"""Every in-site link the API builds opens a page the web app has (#4282)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from api.routes.search_postgres import topic_page_url

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web_app/src/App.tsx").read_text(encoding="utf-8")
# App.tsx nests two layouts by relative path; list the parents whose children are written without them.
PATHS = {p.strip("/") for p in re.findall(r'path="([^"*]+)"', APP)}
PATHS |= {f"jurisdiction/:jurisdictionId/{p}" for p in ("meetings", "government", "money", "community")}

# A link is an f-string or string starting "/word" given to a *url* name or returned by a *_url / *_path helper.
_LINK = re.compile(r"""(?:\w*url["']?\]?\s*[=:]\s*|return\s+)f?(["'])(/[a-z][a-z-]*(?:[/?{][^\n]*?)?)\1(?=[\s,)}]|$)""")
# Files and API addresses, not pages.
_NOT_A_PAGE = ("/api/", "/static/", "/images/", "/redoc")


def links() -> list[tuple[str, str]]:
    found = []
    for path in sorted((ROOT / "api/routes").glob("*.py")):
        for m in _LINK.finditer(path.read_text(encoding="utf-8")):
            if not m.group(2).startswith(_NOT_A_PAGE):
                found.append((path.name, m.group(2)))
    return found


def _route(path: str) -> str:
    """A React Router path as a regex: ``:name`` is one segment, ``:name?`` an optional one."""
    out = ""
    for i, part in enumerate(path.split("/")):
        segment = ("/" if i else "") + ("[^/]+" if part.startswith(":") else re.escape(part))
        out += f"(?:{segment})?" if part.startswith(":") and part.endswith("?") else segment
    return out


def opens_a_page(link: str) -> bool:
    # A {value} may hold quotes, slashes and calls; it stands for one path segment.
    path = re.sub(r"\{[^{}]*\}", "x", link).split("?")[0].strip("/")
    return any(re.fullmatch(_route(p), path) for p in PATHS)


def test_the_scan_sees_the_links() -> None:
    found = {link for _, link in links()}
    assert "/bills/{row['event_bill_id']}" in found
    assert "/meetings/{row['event_meeting_id']}" in found
    assert len(found) >= 12


def test_every_link_the_api_builds_has_a_page() -> None:
    assert [pair for pair in links() if not opens_a_page(pair[1])] == []


def test_a_link_with_no_page_is_caught() -> None:
    assert not opens_a_page("/no-such-page/{row['id']}")


@pytest.mark.parametrize(
    ("meeting", "decision", "url"),
    [(7, True, "/decisions/abc"), (7, False, "/meetings/7"), (None, False, None)],
)
def test_a_topic_opens_its_decision_or_meeting(meeting: int | None, decision: bool, url: str | None) -> None:
    assert topic_page_url("abc", meeting, decision) == url
