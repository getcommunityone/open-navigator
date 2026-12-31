"""The ordinary archive.org catalog read stops on a page that answers another query (#5728). No network, no database."""

from __future__ import annotations

import json
from datetime import date

import httpx
import pytest
from ingestion.internet_archive import catalog as c


def _item(n: int, **over) -> dict:
    return {
        "identifier": f"item{n}", "collection": ["community_media", "example-tv"], "date": "2026-12-20T00:00:00Z",
        "publicdate": "2026-12-29T10:00:00Z", **over,
    }  # fmt: skip


RIGHT = [_item(n) for n in range(100)]


def _run(tmp_path, monkeypatch, pages: list[list[dict]], *extra: str) -> tuple[int, list[str], dict, list[str]]:
    written: list[str] = []
    said: list[str] = []
    asked: list[dict] = []
    monkeypatch.setattr(c.time, "sleep", lambda s: None)
    monkeypatch.setattr(c, "upsert", lambda conn, rows: written.extend(r.identifier for r in rows) or len(rows))

    def handler(req: httpx.Request) -> httpx.Response:
        asked.append(dict(req.url.params))
        i = int((req.url.params.get("cursor") or "p0")[1:])
        body = {"items": pages[i], **({"cursor": f"p{i + 1}"} if i + 1 < len(pages) else {})}
        return httpx.Response(200, json=body)

    class Conn:
        def cursor(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, *a):
            return None

        commit = execute

    resume = tmp_path / "resume.json"
    args = c.build_parser().parse_args(
        ["--limit", "0", "--since", "2025-01-01", "--added-since", "2026-12-28", "--apply", "--dsn", "x",
         "--resume-file", str(resume), *extra]
    )  # fmt: skip
    args.retry_delays = (0.0,)
    sink = c.logger.add(lambda m: said.append(str(m)), level="ERROR")
    try:
        code = c.run(args, client=httpx.Client(transport=httpx.MockTransport(handler)), conn=Conn())
    finally:
        c.logger.remove(sink)
    assert "publicdate" in asked[0]["fields"].split(",")
    return code, written, json.loads(resume.read_text()) if resume.exists() else {}, said


@pytest.mark.parametrize(
    ("wrong", "says"),
    [
        ({"collection": ["prelinger"]}, "collection"),
        ({"date": "2019-05-01T00:00:00Z"}, "date"),
        # What the nightly run would get from an earlier night's query: older additions in the same collection.
        ({"publicdate": "2026-12-20T10:00:00Z"}, "date added"),
    ],
)
def test_a_page_that_answers_another_query_is_not_written(tmp_path, monkeypatch, wrong, says) -> None:
    page = [_item(n + 100, **(wrong if n % 4 == 0 else {})) for n in range(100)]
    code, written, state, said = _run(tmp_path, monkeypatch, [RIGHT, page])
    assert code == 5
    assert written == [i["identifier"] for i in RIGHT]  # nothing from the wrong page
    assert state["cursor"] == "p1"  # the next run asks for that page again
    assert "25 of 100" in said[0] and says in said[0] and "different query" in said[0]


def test_a_page_that_fits_is_written(tmp_path, monkeypatch) -> None:
    edges = [
        _item(1, date="2025-01-01T00:00:00Z", publicdate="2026-12-28T00:00:00Z"),
        _item(2, collection="community_media", date="2025", publicdate=None),
        _item(3, date=None),
        {"identifier": "bare"},
    ]
    code, written, _, said = _run(tmp_path, monkeypatch, [edges])
    assert (code, written, said) == (0, ["item1", "item2", "item3", "bare"], [])


def test_only_what_was_asked_for_is_checked() -> None:
    old = [_item(1, date="1999-01-01", publicdate="2001-01-01")]
    c.check_answers_query(old, "community_media")
    with pytest.raises(c.ArchiveWrongAnswer):
        c.check_answers_query(old, "community_media", since=date(2025, 1, 1))
    # One odd record in a hundred doesn't stop the read.
    c.check_answers_query([*RIGHT, *old], "community_media", since=date(2025, 1, 1))
