"""Parallel website checks: hosts run at once, one request at a time per host (#3226)."""

from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from types import SimpleNamespace

from ingestion.website_lookup import checking


def test_host_strips_www_and_case():
    assert checking._host("https://WWW.Athens-AL.gov/x") == "athens-al.gov"
    assert checking._host(None) == ""


def test_hosts_run_in_parallel_but_one_request_per_host(monkeypatch):
    rows = [
        (1, "j1", "https://a.gov/1", "A"),
        (2, "j1", "https://www.a.gov/2", "A"),
        (3, "j2", "https://b.gov/", "B"),
        (4, "j3", "https://c.gov/", "C"),
    ]
    saved: list[int] = []
    lock = threading.Lock()
    active: dict[str, int] = {}
    peak_per_host: dict[str, int] = {}
    peak_total = 0
    total = 0

    @contextmanager
    def fake_connect(dsn=None):
        yield None

    class FakeChecker:
        def check(self, url, name, shared):
            nonlocal total, peak_total
            host = checking._host(url)
            with lock:
                active[host] = active.get(host, 0) + 1
                total += 1
                peak_per_host[host] = max(peak_per_host.get(host, 0), active[host])
                peak_total = max(peak_total, total)
            time.sleep(0.05)
            with lock:
                active[host] -= 1
                total -= 1
            return SimpleNamespace(
                status="passed",
                detail="",
                http_status=200,
                final_url=url,
                page_title="",
                page_excerpt="",
            )

        def close(self):
            pass

    monkeypatch.setattr(checking.store, "connect", fake_connect)
    monkeypatch.setattr(checking.store, "pending_answers", lambda conn, n, s: rows)
    monkeypatch.setattr(checking.store, "latest_urls", lambda conn: [])
    monkeypatch.setattr(checking, "shared_hosts", lambda urls: set())
    monkeypatch.setattr(checking, "Checker", FakeChecker)
    monkeypatch.setattr(
        checking.store, "save_check", lambda conn, aid, *a: saved.append(aid)
    )

    assert checking.run_checks(7) == 4
    assert sorted(saved) == [1, 2, 3, 4]
    assert max(peak_per_host.values()) == 1
    assert peak_total >= 2


def test_no_rows_checks_nothing(monkeypatch):
    @contextmanager
    def fake_connect(dsn=None):
        yield None

    monkeypatch.setattr(checking.store, "connect", fake_connect)
    monkeypatch.setattr(checking.store, "pending_answers", lambda conn, n, s: [])
    monkeypatch.setattr(checking.store, "latest_urls", lambda conn: [])
    monkeypatch.setattr(checking, "shared_hosts", lambda urls: set())
    assert checking.run_checks(7) == 0
