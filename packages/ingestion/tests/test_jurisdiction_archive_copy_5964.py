"""Offline tests for ingestion.jurisdiction_urls.archive_copy. Every place and page is a stand-in."""

from __future__ import annotations

from datetime import date

import httpx
import pytest
from ingestion.jurisdiction_urls import archive_copy as a
from ingestion.jurisdiction_urls.check import Candidate

TODAY = date(2026, 12, 31)
TOWN = "<title>Town of Testville</title><body>Town Clerk. The town council meets Monday.</body>"


def _read(answers):
    """answers: what archive.org gives for each place, as (status, copy's date or None, page)."""
    saved = []

    def handler(request):
        n = int(request.url.path.rsplit("site", 1)[1].split(".")[0])
        status, copied, page = answers[n]
        if copied and f"/web/{copied}" not in str(request.url):
            return httpx.Response(302, headers={"location": f"https://web.archive.org/web/{copied}120000id_/https://site{n}.org/"})
        return httpx.Response(status, text=page)

    cands = [Candidate(f"testville_{n}", f"https://site{n}.org", "page_read", "Testville", "town") for n in range(len(answers))]
    with httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True) as client:
        a.read_copies(cands, client, saved.extend, TODAY, pause=0)
    return saved


@pytest.mark.parametrize("copied, page, source, error", [
    ("20261017", TOWN, "archive_named", "archive_copy: 2026-10-17"),
    ("20240619", TOWN, "archive_read", "archive_copy: 2024-06-19"),
    ("20261017", "<title>Home</title><body>Welcome</body>", "archive_read", "archive_copy: 2026-10-17"),
])
def test_only_a_recent_copy_that_names_the_place_is_proof(copied, page, source, error):
    [row] = _read([(200, copied, page)])
    assert (row.source, row.error, row.final_url) == (source, error, "https://site0.org/")


def test_a_copy_of_a_taken_over_site_is_never_proof():
    [row] = _read([(200, "20261017", "<title>Testville online casino slots</title><body>Town council clerk Testville</body>")])
    assert row.source == "archive_read" and row.error.startswith("taken_over:")


def test_no_copy_is_saved_and_a_refusal_stops_the_run():
    rows = _read([(404, None, ""), (429, None, ""), (200, "20261017", TOWN)])
    assert [(r.jurisdiction_id, r.source, r.error) for r in rows] == [("testville_0", "archive_read", "archive_copy: none")]
