"""Parser tests for the DeFlock local-groups loader (#2235). Offline: a small hand-written Vuetify page."""

from __future__ import annotations

import os
from pathlib import Path

from ingestion.deflock import groups

FIXTURE = Path(__file__).parent / "fixtures" / "deflock" / "groups.html"


def _by_name():
    return {g["name"]: g for g in groups.parse_groups(FIXTURE.read_text())}


def test_parses_every_group_in_order():
    parsed = groups.parse_groups(FIXTURE.read_text())
    assert [g["name"] for g in parsed] == [
        "Example Group A",
        "Example Group B",
        "Example Group C",
        "Example Group D",
    ]


def test_us_group_fields():
    a = _by_name()["Example Group A"]
    assert (a["state"], a["area"], a["country"]) == ("Alabama", "Exampleville", "US")
    assert a["link_url"] == "https://example.org/group-a"
    assert a["link_kind"] == "website"
    assert a["group_key"] == groups.group_key("Example Group A", "Alabama", "https://example.org/group-a")


def test_na_area_is_null_and_social_kind_detected():
    b = _by_name()["Example Group B"]
    assert b["area"] is None
    assert b["link_kind"] == "instagram"
    assert _by_name()["Example Group C"]["link_kind"] == "linktree"


def test_elsewhere_keeps_region_text_and_country():
    d = _by_name()["Example Group D"]
    assert d["state"] == "Canada - Ontario"
    assert d["country"] == "Canada"


def test_link_kind_by_host():
    k = groups.link_kind
    assert k("https://x.com/a") == "x" and k("https://twitter.com/a") == "x"
    assert k("https://bsky.app/profile/a") == "bluesky"
    assert k("https://discord.gg/abc") == "discord"
    assert k("https://www.facebook.com/a") == "facebook"
    assert k("https://old.reddit.com/r/a") == "reddit"
    assert k("https://notinstagram.com/a") == "website"
    assert k(None) is None


def test_no_groups_when_page_has_none():
    assert groups.parse_groups("<html><body><h3>Alabama</h3></body></html>") == []


def test_newest_saved_page(tmp_path):
    assert groups.newest_saved_page(tmp_path) is None
    old = tmp_path / "old.html"
    old.write_text("x")
    new = tmp_path / "new.html"
    new.write_text("y")
    os.utime(old, (1, 1))
    assert groups.newest_saved_page(tmp_path) == new


def test_main_refuses_zero_groups(tmp_path):
    page = tmp_path / "empty.html"
    page.write_text("<html><body><h3>Alabama</h3></body></html>")
    assert groups.main(["--html", str(page)]) == 3


def test_main_dry_run_writes_nothing():
    assert groups.main(["--html", str(FIXTURE), "--dry-run"]) == 0


def _item(name: str, href: str) -> str:
    return (
        '<div class="v-list-item"><div class="v-list-item-title">' + name + "</div>"
        '<div class="v-list-item-subtitle">N/A</div><a href="' + href + '">Visit Website</a></div>'
    )


def test_same_name_in_one_state_with_different_links_keeps_both():
    """DeFlock lists "DeFlock CT" twice under Connecticut, each with its own link (#2235)."""
    html = (
        "<h2>US</h2><h3>Connecticut</h3><div class='v-list'>"
        + _item("Example Twin", "https://example.org/one")
        + _item("Example Twin", "https://example.org/two")
        + _item("Example Twin", "https://example.org/two")  # an exact repeat merges
        + "</div>"
    )
    parsed = groups.parse_groups(html)
    assert [g["link_url"] for g in parsed] == ["https://example.org/one", "https://example.org/two"]
    assert len({g["group_key"] for g in parsed}) == 2


def test_a_group_with_no_link_never_takes_a_neighbours_link():
    html = (
        "<h2>US</h2><h3>Ohio</h3><div class='v-list'>"
        '<div class="v-list-item"><div class="v-list-item-title">Example Linkless</div>'
        '<div class="v-list-item-subtitle">Exampletown</div></div>'
        + _item("Example Linked", "https://example.org/linked")
        + "</div>"
    )
    parsed = {g["name"]: g for g in groups.parse_groups(html)}
    assert parsed["Example Linkless"]["link_url"] is None
    assert parsed["Example Linked"]["link_url"] == "https://example.org/linked"


def test_only_web_links_are_kept():
    html = "<h2>US</h2><h3>Ohio</h3><div class='v-list'>" + _item("Example Script", "javascript:alert(1)") + "</div>"
    (g,) = groups.parse_groups(html)
    assert g["link_url"] is None and g["link_kind"] is None
