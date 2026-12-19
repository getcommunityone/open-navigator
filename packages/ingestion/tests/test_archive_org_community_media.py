"""archive.org community_media reader (#4754): ranking, caption choice, stop on 403/429, resume. No network, no DB."""

from __future__ import annotations

import gzip
import json

import httpx
import pytest
from ingestion.archive_org.community_media import (
    ArchiveClient,
    Item,
    Ranker,
    StopRun,
    choose_caption_file,
    fetch_captions,
    item_row,
    order_items,
)


@pytest.fixture
def ranker() -> Ranker:
    return Ranker(
        topics=[
            ("Data centers", ["data center", "hyperscale"]),
            ("Budget", ["budget"]),
        ],
        questions=[
            (
                "Should we allow new data centers?",
                ["data center moratorium", "data centers"],
            )
        ],
    )


def test_priority_classes(ranker: Ranker) -> None:
    q = ranker.rank("Norfolk Town Meeting: Data Centers moratorium")
    assert q.priority == 1 and q.questions == ("Should we allow new data centers?",)
    assert (
        q.topics == ()
    )  # "data centers" is a question alias; the topic keyword is the singular
    t = ranker.rank("City Council adopts the 2026 budget")
    assert t.priority == 2 and t.topics == ("Budget",)
    assert ranker.rank("Regular meeting, roll call").priority == 3


def test_ranking_matches_whole_tokens_only(ranker: Ranker) -> None:
    assert ranker.rank("budgets and subbudget").priority == 3


def test_item_row_flattens_creator_and_html() -> None:
    row = item_row(
        {
            "identifier": "x1",
            "creator": ["City of A", "B"],
            "date": "2026-03-02T00:00:00Z",
            "title": "T",
            "description": "<p>Hello &amp; bye</p>",
            "subject": ["a", "b"],
        }
    )
    assert row["creator"] == "City of A" and str(row["meeting_date"]) == "2026-03-02"
    assert (
        row["description"].startswith("Hello & bye")
        and "Subjects: a b" in row["description"]
    )
    assert item_row({"title": "no id"}) is None


def test_caption_choice_prefers_srt_then_vtt_then_asr_text() -> None:
    f = lambda *names: [{"name": n} for n in names]
    assert choose_caption_file(f("a.mp4", "a.vtt", "a.srt")) == ("a.srt", "srt")
    assert choose_caption_file(f("a.mp4", "a.vtt", "a_meta.txt")) == ("a.vtt", "vtt")
    assert choose_caption_file(f("a.mp4", "a_asr.txt", "notes.txt")) == (
        "a_asr.txt",
        "txt",
    )
    assert choose_caption_file(f("a.mp4", "a_meta.txt", "a_files.xml", "a.jpg")) is None
    originals = [
        {"name": "b.srt", "source": "derivative"},
        {"name": "z.srt", "source": "original"},
    ]
    assert choose_caption_file(originals) == ("z.srt", "srt")


def test_order_is_priority_then_places_we_lack_then_newest() -> None:
    items = [
        Item("topic-new", "Known", priority_class=2, addeddate="2026-12-01"),
        Item("q-known-old", "Known", priority_class=1, addeddate="2026-01-01"),
        Item("q-lack-old", "Unknown TV", priority_class=1, addeddate="2025-01-01"),
        Item("q-known-new", "Known", priority_class=1, addeddate="2026-06-01"),
        Item("unranked", "Known", priority_class=None, addeddate="2026-12-10"),
    ]
    got = [i.identifier for i in order_items(items, set(), {"Known"}, None)]
    assert got == ["q-lack-old", "q-known-new", "q-known-old", "topic-new", "unranked"]
    assert len(order_items(items, set(), {"Known"}, 2)) == 2


class FakeStore:
    def __init__(self, ids: list[str]) -> None:
        self.todo = list(ids)
        self.saved: dict[str, bytes] = {}
        self.no_caption: set[str] = set()

    def pending(self, limit, max_priority):
        items = [
            Item(i)
            for i in self.todo
            if i not in self.saved and i not in self.no_caption
        ]
        return items[:limit] if limit else items

    def save_caption(self, identifier, name, fmt, text_gz, source_url):
        self.saved[identifier] = text_gz

    def mark_no_caption(self, identifier):
        self.no_caption.add(identifier)


def _client(handler) -> ArchiveClient:
    return ArchiveClient(
        transport=httpx.MockTransport(handler), min_interval=0, sleep=lambda s: None
    )


def _archive(request: httpx.Request) -> httpx.Response:
    if "/metadata/" in request.url.path:
        ident = request.url.path.rsplit("/", 1)[-1]
        files = [] if ident == "bare" else [{"name": f"{ident}.srt"}]
        return httpx.Response(200, json={"files": files})
    return httpx.Response(200, content=b"1\n00:00:01,000 --> 00:00:02,000\nhello\n")


def test_fetch_stores_gzipped_caption_and_marks_missing() -> None:
    store = FakeStore(["a", "bare"])
    stats = fetch_captions(store, _client(_archive))
    assert stats["saved"] == 1 and stats["no_caption"] == 1
    assert b"hello" in gzip.decompress(store.saved["a"])


def test_resume_skips_items_already_fetched() -> None:
    store = FakeStore(["a", "b", "c"])
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return _archive(request)

    fetch_captions(store, _client(handler), limit=2)
    first = len(calls)
    fetch_captions(store, _client(handler))
    assert set(store.saved) == {"a", "b", "c"}
    assert (
        len(calls) == first + 2
    )  # only "c" (metadata + file) was requested the second time


@pytest.mark.parametrize("status", [403, 429])
def test_stops_the_run_on_403_or_429(status: int) -> None:
    store = FakeStore(["a", "b", "c"])
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if request.url.path.endswith("/b"):
            return httpx.Response(status)
        return _archive(request)

    with pytest.raises(StopRun):
        fetch_captions(store, _client(handler))
    assert "a" in store.saved and "b" not in store.saved
    assert not any(p.endswith("/c") for p in seen)  # nothing after the refusal


def test_one_retry_on_dropped_connection() -> None:
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise httpx.ConnectError("dropped")
        return httpx.Response(200, json={})

    assert _client(handler).get("https://archive.org/x").status_code == 200
    assert attempts["n"] == 2


def test_dry_run_makes_no_requests() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request expected")

    stats = fetch_captions(FakeStore(["a"]), _client(handler), dry_run=True)
    assert stats["planned"] == 1 and stats["saved"] == 0


def test_user_agent_names_open_navigator() -> None:
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["ua"] = request.headers["user-agent"]
        return httpx.Response(200, content=json.dumps({}).encode())

    _client(handler).get("https://archive.org/x")
    assert "open-navigator" in seen["ua"]
