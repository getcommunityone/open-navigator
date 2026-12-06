"""Podcast show picker (#1830): classification, place, priority and the local read. No network, no warehouse."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from ingestion.news import podcasts as p

NOW = 1_800_000_000
DAY = 86_400

COLUMNS = ("id", "url", "title", "dead", "itunesAuthor", "itunesOwnerName", "language", "newestItemPubdate",
           "episodeCount", "host", "generator", "itunesId", "podcastGuid", "description", "duplicateOf",
           *[f"category{i}" for i in range(1, 11)])


def _row(**kw):
    base = dict(id=1, url="https://x.test/feed", title="", dead=0, itunesAuthor="", itunesOwnerName="",
                language="en-us", newestItemPubdate=NOW - DAY, episodeCount=10, host="", generator="",
                itunesId=None, podcastGuid="", description="", duplicateOf="",
                **{f"category{i}": "" for i in range(1, 11)})
    base.update(kw)
    return base


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    path = tmp_path / "feeds.db"
    conn = sqlite3.connect(path)
    conn.execute(f"CREATE TABLE podcasts ({', '.join(COLUMNS)})")
    rows = [
        _row(id=1, title="Ventura City Council, CA", host="granicus.com", category1="government",
             url="https://ventura.granicus.com/podcast"),
        _row(id=2, title="City of Refuge Sunday Messages", category1="government", category2="religion"),
        _row(id=3, title="Ohio School Boards Association Podcast", category1="government",
             itunesAuthor="Ohio School Boards Association"),
        _row(id=4, title="Morning Edition from WXYZ Public Radio", category1="news",
             description="Tuscaloosa, AL stories"),
        _row(id=5, title="Dead Council", host="granicus.com", dead=1),
        _row(id=6, title="Old Council", host="granicus.com", newestItemPubdate=NOW - 400 * DAY),
        _row(id=7, title="Concejo Municipal", host="granicus.com", language="es"),
        _row(id=8, title="Cooking With Cats", category1="food"),
        _row(id=9, title="Dup Council", host="granicus.com", duplicateOf=1),
        # #1830 owner review, 2026-12-04: news and civic shows must name a US place to count as local
        _row(id=10, title="Latest Stories from The Associated Press", category1="news",
             itunesAuthor="The Associated Press"),
        _row(id=11, title="Learn Liberty: Local Politics Explained", category1="politics"),
        _row(id=12, title="KentNow", category1="government", itunesAuthor="City of Kent"),
    ]
    for r in rows:
        conn.execute(f"INSERT INTO podcasts ({', '.join(r)}) VALUES ({', '.join('?' * len(r))})", tuple(r.values()))
    conn.commit()
    conn.close()
    return path


def test_read_candidates_picks_kinds_and_drops_the_rest(db: Path) -> None:
    shows = {s.podcast_show_id: s for s in p.read_candidates(db, active_days=90, now=NOW)}
    assert set(shows) == {"1", "3", "4", "12"}  # 10 and 11 name no place; 12 is a government publisher
    assert shows["1"].show_kind == "government"
    assert shows["3"].show_kind == "civic"  # state association is not a government publisher
    assert shows["4"].show_kind == "local_news"


def test_priority_orders_kind_then_newest(db: Path) -> None:
    shows = p.read_candidates(db, active_days=90, now=NOW)
    by_kind = [s.show_kind for s in sorted(shows, key=lambda s: s.priority)]
    assert by_kind == ["government", "government", "local_news", "civic"]


def test_database_opened_read_only(db: Path) -> None:
    conn = p.open_readonly(db)
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("INSERT INTO podcasts (id) VALUES (99)")


@pytest.mark.parametrize("title,author,cats,host,kind", [
    ("Board of Supervisors Meetings", "", ("government",), "", "government"),
    ("Anything", "", (), "granicus.com", "government"),
    ("Anything", "", (), "https://x.legistar.com/feed", "government"),
    ("Selectboard Audio", "Town of Hartland", ("government",), "", "government"),
    ("City and County of Denver Meetings", "", ("government",), "", "government"),
    ("Texas League of Cities Podcast", "", ("government",), "", "civic"),
    ("State Department of Health Council Briefings", "", ("government",), "", "civic"),
    ("City of Light Church", "", ("government",), "", None),
    ("Faith Ministry Sermons", "", ("politics",), "", None),
    ("The Tuscaloosa Gazette Daily", "", ("news",), "", "local_news"),
    ("Daily Briefing", "KQED Public Radio", ("news",), "", "local_news"),
    ("Global Markets Today", "", ("news",), "", None),
    ("Local Politics Weekly", "", ("politics",), "", "civic"),
    ("School Board Explained", "", ("education",), "", "civic"),
    ("True Crime Hour", "", ("true crime",), "", None),
    ("Council Talk", "", ("christianity", "government"), "", None),
])
def test_classify(title, author, cats, host, kind) -> None:
    assert p.classify(title, author, "", cats, host) == kind


def test_place_extraction() -> None:
    assert p.find_place("City of North Port, FL Commission", "", "") == ("City of North Port, FL", "FL")
    assert p.find_place("Ventura, CA council", "", "") == ("Ventura, CA", "CA")
    assert p.find_place("Castle Rock, CO Town Council", "", "")[1] == "CO"
    assert p.find_place("Talks", "", "News from Montana") == ("Montana", "MT")
    assert p.find_place("Plain title", "", "") == (None, None)
    assert p.find_place("Foo, XX", "", "") == (None, None)


def test_cutoff_uses_active_days() -> None:
    assert p.cutoff(90, now=NOW) == NOW - 90 * DAY


def test_description_truncated(db: Path) -> None:
    conn = sqlite3.connect(db)
    conn.execute("UPDATE podcasts SET description = ? WHERE id = 1", ("x" * 5000,))
    conn.commit()
    conn.close()
    shows = {s.podcast_show_id: s for s in p.read_candidates(db, 90, now=NOW)}
    assert len(shows["1"].description) == 1000
    assert shows["1"].source_file == "feeds.db"
