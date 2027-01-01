"""#3527: the post-rebuild warm-up's path list and report."""

import re
import urllib.error
from pathlib import Path

import pytest
from hosting import warm_api


@pytest.fixture(autouse=True)
def _own_stamp_file(tmp_path, monkeypatch):
    """#4183: `main()` against localhost writes the API's stamp file; keep it in tmp_path, never the real one, and
    never post to a real API."""
    monkeypatch.setenv("API_DATA_VERSION_FILE", str(tmp_path / "data_version.txt"))
    monkeypatch.delenv("API_CACHE_ADMIN_SECRET", raising=False)


def test_paths_cover_every_tier1_topic_by_slug_and_id():
    paths = warm_api.warm_paths()
    assert paths[: len(warm_api.SHARED_PATHS)] == list(warm_api.SHARED_PATHS)
    for slug, tid in warm_api.TOPICS:
        assert f"/api/topics/{slug}/question-readings" in paths
        assert f"/api/topics/{tid}/states?quotes_per_state=3" in paths
    assert len(paths) == len(set(paths))
    assert all(p.startswith("/api/") for p in paths)


def test_the_warmed_reels_lists_ask_for_the_kinds_our_pages_ask_for_5947():
    """A stored answer is kept by its full address, so warming other kinds would warm an answer no page asks for."""
    source = Path(__file__).parents[3] / "web_app/src/api/reels.ts"
    line = re.search(r"export const REEL_KINDS.* = \[(.*)\]", source.read_text(encoding="utf-8"))
    kinds = ",".join(re.findall(r"'(\w+)'", line.group(1)))
    warmed = [p for p in warm_api.SHARED_PATHS if p.startswith("/api/reels")]
    assert warmed == [f"/api/reels?kinds={kinds}&limit=12&offset=0", f"/api/reels/overview?kinds={kinds}"]


def test_warm_calls_each_path_once_in_order_and_reports_status():
    seen = []

    def opener(url, timeout):
        seen.append((url, timeout))
        return 404 if url.endswith("/b") else 200

    rows = warm_api.warm("http://api.test/", ["/a", "/b"], opener=opener, timeout=5)
    assert [u for u, _ in seen] == ["http://api.test/a", "http://api.test/b"]
    assert {t for _, t in seen} == {5}
    assert [(r["path"], r["status"]) for r in rows] == [("/a", 200), ("/b", 404)]
    assert all(r["seconds"] >= 0 for r in rows)


def test_an_unreachable_path_is_reported_not_raised():
    def opener(url, timeout):
        raise urllib.error.URLError("refused")

    rows = warm_api.warm("http://api.test", ["/a"], opener=opener)
    assert rows[0]["status"] is None and "refused" in rows[0]["error"]


def test_main_exits_1_only_when_nothing_answers(monkeypatch):
    monkeypatch.setattr(
        warm_api,
        "warm",
        lambda *a, **k: [{"path": "/a", "status": None, "seconds": 0.0}],
    )
    assert warm_api.main([]) == 1
    monkeypatch.setattr(
        warm_api,
        "warm",
        lambda *a, **k: [{"path": "/a", "status": 404, "seconds": 0.1}],
    )
    assert warm_api.main([]) == 0


def test_main_repeats_the_paths_once_per_pass_only_when_the_api_answers(monkeypatch):
    """#3532: one pass per API worker, so every worker's response cache fills; none after an unreachable API."""
    calls = []

    def fake(*a, **k):
        calls.append(1)
        return [{"path": "/a", "status": 200, "seconds": 0.1}]

    monkeypatch.setattr(warm_api, "warm", fake)
    assert warm_api.main(["--passes", "3"]) == 0
    assert len(calls) == 3
    calls.clear()
    monkeypatch.setattr(warm_api, "warm", lambda *a, **k: calls.append(1) or [{"path": "/a", "status": None, "seconds": 0.0}])
    assert warm_api.main(["--passes", "3"]) == 1
    assert len(calls) == 1
