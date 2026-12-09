"""Chat workflow for the website lookup (ingestion.website_lookup.assistant, #2798). No database, no network."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from ingestion.website_lookup import assistant
from ingestion.website_lookup.batches import Place


def _place(jid: str, name: str, st: str = "NY", typ: str = "city") -> Place:
    return Place(jurisdiction_id=jid, name=name, state_code=st, jurisdiction_type=typ)


class FakeStore(SimpleNamespace):
    """The store functions the assistant calls, over in-memory batches and answers."""

    def __init__(self) -> None:
        super().__init__()
        self.batches = {
            1: ["a_1", "b_2"],
            2: ["c_3", "d_4", "e_5"],
        }
        self.status = {1: "done", 2: "todo"}
        self.places = {"a_1": _place("a_1", "Alpha"), "b_2": _place("b_2", "Beta"),
                       "c_3": _place("c_3", "Gamma", "OH"), "d_4": _place("d_4", "Delta", "OH", "town"),
                       "e_5": _place("e_5", "Epsilon", "OH")}
        self.covered = {"e_5"}
        self.answers: dict[int, list[tuple]] = {2: []}
        self.submitted: list[tuple[int, str]] = []
        self.reviews: list[tuple[str, str, str]] = []

    def mark_covered(self, conn: Any) -> int:
        return 0

    def next_todo(self, conn: Any, after: int = 0) -> int | None:
        todo = [n for n, s in sorted(self.status.items()) if s == "todo" and n > after]
        return todo[0] if todo else None

    def batch_counts(self, conn: Any) -> dict[str, int]:
        c: dict[str, int] = {}
        for s in self.status.values():
            c[s] = c.get(s, 0) + 1
        c["total"] = len(self.status)
        return c

    def get_batch(self, conn: Any, n: int):
        if n not in self.batches:
            return None
        return (n, self.batches[n], "stored-url", self.status[n], None)

    def batch_places(self, conn: Any, ids: list[str]) -> list[Place]:
        return [self.places[i] for i in ids]

    def covered_ids(self, conn: Any, ids: list[str]) -> set[str]:
        return {i for i in ids if i in self.covered}

    def remaining_places(self, places: list[Place], covered: set[str]) -> list[Place]:
        return [p for p in places if p.jurisdiction_id not in covered]

    def submit(self, conn: Any, n: int, text: str) -> int:
        self.submitted.append((n, text))
        self.status[n] = "done"
        self.answers[n] = [
            ("c_3", "Gamma", "OH", "https://gamma.oh.gov", "verified", None, 200, 11, None, None, None, None),
            ("d_4", "Delta", "OH", "https://visitdelta.com", "rejected:name_missing", "no name", 200, 12, None, None, None, None),
        ]
        return 2

    def batch_answers(self, conn: Any, n: int):
        return self.answers.get(n, [])

    def review_queue(self, conn: Any, limit: int | None = None) -> list[dict]:
        return [{"jurisdiction_id": "c_3", "name": "Gamma", "website_url": "https://gamma.oh.gov"}][: limit or None]

    def apply_reviews(self, conn: Any, rows: list[tuple[str, str, str]]) -> dict[str, int]:
        self.reviews.extend(rows)
        return {"applied": len(rows), "skipped_owner": 0, "no_answer": 0}


class Conn:
    def __init__(self) -> None:
        self.commits = 0

    def commit(self) -> None:
        self.commits += 1


def test_next_batch_lists_remaining_places_and_a_google_link() -> None:
    st = FakeStore()
    out = assistant.next_batch(Conn(), st=st)
    assert out["batch_no"] == 2
    assert [p["jurisdiction_id"] for p in out["places"]] == ["c_3", "d_4"]
    assert out["left_out_covered"] == 1
    assert out["google_url"].startswith("https://www.google.com/")
    assert "Gamma" in out["google_url"] and "Epsilon" not in out["google_url"]
    assert "next_step" in out


def test_next_batch_says_done_when_nothing_is_left() -> None:
    st = FakeStore()
    st.status[2] = "done"
    out = assistant.next_batch(Conn(), st=st)
    assert out["batch_no"] is None and out["done"] is True


def test_submit_answer_stores_commits_runs_checks_and_reports() -> None:
    st = FakeStore()
    conn = Conn()
    checked: list[int] = []
    out = assistant.submit_answer(conn, 2, "c_3,https://gamma.oh.gov\nd_4,https://visitdelta.com", st=st,
                                  check=lambda n: checked.append(n) or 2)
    assert st.submitted == [(2, "c_3,https://gamma.oh.gov\nd_4,https://visitdelta.com")]
    assert conn.commits >= 1 and checked == [2]
    assert out["answers_stored"] == 2
    assert out["counts"] == {"verified": 1, "rejected:name_missing": 1}
    assert [a["jurisdiction_id"] for a in out["passed"]] == ["c_3"]


def test_submit_answer_refuses_an_empty_paste_and_an_unknown_batch() -> None:
    st = FakeStore()
    assert "error" in assistant.submit_answer(Conn(), 2, "   ", st=st, check=lambda n: 0)
    assert "error" in assistant.submit_answer(Conn(), 99, "x,y", st=st, check=lambda n: 0)
    assert st.submitted == []


def test_record_reviews_validates_verdicts_and_never_sends_bad_rows() -> None:
    st = FakeStore()
    out = assistant.record_reviews(Conn(), [
        {"jurisdiction_id": "c_3", "verdict": "official", "reason": "county seal, .gov"},
        {"jurisdiction_id": "d_4", "verdict": "maybe"},
        {"verdict": "official"},
    ], st=st)
    assert st.reviews == [("c_3", "official", "county seal, .gov")]
    assert out["applied"] == 1 and len(out["invalid"]) == 2


def test_review_queue_passes_through_the_limit() -> None:
    st = FakeStore()
    assert assistant.review_queue(Conn(), limit=1, st=st)["items"][0]["jurisdiction_id"] == "c_3"
