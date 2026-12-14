"""#3527: the post-rebuild warm-up's path list and report."""

import urllib.error

from hosting import warm_api


def test_paths_cover_every_tier1_topic_by_slug_and_id():
    paths = warm_api.warm_paths()
    assert paths[: len(warm_api.SHARED_PATHS)] == list(warm_api.SHARED_PATHS)
    for slug, tid in warm_api.TOPICS:
        assert f"/api/topics/{slug}/question-readings" in paths
        assert f"/api/topics/{tid}/states?quotes_per_state=3" in paths
    assert len(paths) == len(set(paths))
    assert all(p.startswith("/api/") for p in paths)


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
