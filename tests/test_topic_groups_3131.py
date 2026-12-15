"""#3131: topic groups, many to many (public libraries in entertainment and education), on GET /api/topics."""

from __future__ import annotations

import csv
from pathlib import Path

from test_topic_registry import _Conn, _get, _row

import api.topic_registry as reg

SEEDS = Path(reg._SEED).parent


def test_libraries_sit_in_two_groups_and_waste_leads_environment() -> None:
    groups = reg.load_topic_groups()
    assert groups["public-libraries"] == ["entertainment", "education"]
    with (SEEDS / "topic_group_member.csv").open(newline="") as fh:
        env = sorted((int(r["sort_order"]), r["query_id"]) for r in csv.DictReader(fh) if r["group_id"] == "environment")
    assert env[0][1] == "waste-management"


def test_every_member_is_a_curated_topic_and_a_group() -> None:
    curated = set(reg.CURATED_IDS.values())
    with (SEEDS / "topic_group.csv").open(newline="") as fh:
        group_ids = {r["group_id"] for r in csv.DictReader(fh)}
    with (SEEDS / "topic_group_member.csv").open(newline="") as fh:
        members = [(r["group_id"], r["query_id"]) for r in csv.DictReader(fh)]
    assert len(members) == len(set(members))
    assert {g for g, _ in members} <= group_ids
    assert {q for _, q in members} <= curated


def test_groups_switch_nothing_on() -> None:
    """Grouping a topic doesn't publish it: activation is still topic_activation.csv."""
    for slug in reg.TOPIC_GROUPS:
        tid = next(i for i, s in reg.CURATED_IDS.items() if s == slug)
        expected = "active" if reg.ACTIVE_CURATED is None or slug in reg.ACTIVE_CURATED else "inactive"
        assert reg.topic_status(tid).status == expected


def test_missing_seeds_mean_no_groups(tmp_path) -> None:
    assert reg.load_topic_groups(tmp_path / "a.csv", tmp_path / "b.csv") == {}


def test_listing_carries_groups(monkeypatch) -> None:
    lib_id = next(i for i, s in reg.CURATED_IDS.items() if s == "public-libraries")
    rows = [_row(100001, "Data centers", "data-centers", "curated"), _row(lib_id, "Public libraries", "public-libraries", "curated")]
    body = _get(monkeypatch, _Conn(rows), "/api/topics", {"include_inactive": "true"}).json()
    by = {t["query_id"]: t for t in body}
    assert by["public-libraries"]["groups"] == ["entertainment", "education"]
    assert by["data-centers"]["groups"] == []
