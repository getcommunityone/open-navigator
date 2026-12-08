"""Script templates and roles (#2526)."""

from __future__ import annotations

import pytest
from navigator_mcp import actions as a
from navigator_mcp import help as h
from navigator_mcp import scripts as s
from test_actions import _issue, _upcoming_with_location
from test_tools import BASE_ROUTES, ctx_for


def test_every_role_declares_label_channels_and_source():
    listed = {r["role"]: r for r in s.roles()}
    assert set(listed) == {"resident_to_official", "family_member"}
    for r in listed.values():
        assert r["label"] and r["channels"] and r["source"]["title"]
    assert listed["family_member"]["source"]["url"] == "https://www.samhsa.gov/families"


def test_resident_scripts_render_from_templates_unchanged():
    out = s.render_resident("Tuscaloosa", "Traffic safety", "Walt Maddox, Mayor", "Walt Maddox",
                            "City Council meets on 2026-12-16.")
    assert out["call"] == (
        "Hello, may I leave a message for Walt Maddox, Mayor? My name is [your name] and I live at "
        "[your street or neighborhood] in Tuscaloosa. I'm calling about Traffic safety. I'd like Walt Maddox to "
        "[what you want them to do]. City Council meets on 2026-12-16. I plan to follow it. "
        "Could you tell me the best way to stay updated? Thank you."
    )
    assert out["text"] == ("Hi, this is [your name], a Tuscaloosa resident. About Traffic safety: please "
                           "[what you want them to do]. City Council meets on 2026-12-16. Thank you.")
    assert out["subject"] == "Traffic safety in Tuscaloosa"
    assert out["email"].startswith("Dear Walt Maddox,\n\n") and out["email"].endswith("[your name]")


def test_get_script_resident_role_matches_contact_script():
    issue = _issue(**_upcoming_with_location())
    via_role = a.get_script("resident_to_official", "call", issue=lambda: issue)
    direct = a.contact_script(issue, "call")
    assert via_role["script"] == direct["script"] and via_role["role"] == "resident_to_official"
    assert via_role["follow_up"]["text_url"] and via_role["source"]["publisher"] == "CommunityOne"
    with pytest.raises(a.ActionError):
        a.get_script("resident_to_official", "call")  # no place/topic
    with pytest.raises(a.ActionError):
        a.get_script("resident_to_official", "conversation", issue=lambda: issue)


def test_family_member_guide_quotes_samhsa_and_lists_helplines():
    out = a.get_script("family_member")
    assert out["channel"] == "conversation" and len(out["steps"]) == 5
    assert out["what_to_say"][0] == "I've been worried about you. Can we talk? If not, who are you comfortable talking to?"
    assert len(out["what_to_say"]) == 4
    phones = {h["name"]: h["phone"] for h in out["helplines"]}
    assert phones["SAMHSA National Helpline"] == "1-800-662-4357" and phones["988 Suicide & Crisis Lifeline"] == "988"
    assert "SAMHSA" in out["credit"] and out["resources"] == []
    assert any("Give a place" in n for n in out["notes"]) and any("Nothing about your loved one" in n for n in out["notes"])
    with pytest.raises(a.ActionError):
        a.get_script("family_member", need="gambling")
    with pytest.raises(a.ActionError):
        a.get_script("stranger")


def test_family_member_with_a_place_says_when_treatment_locations_are_not_loaded():
    ctx, _ = ctx_for(BASE_ROUTES)
    out = a.get_script("family_member", need="addiction",
                       help_for=lambda n: h.find_help(ctx, "tuscaloosa_0177256", n))
    assert out["need"] == "addiction" and out["resources"] == []
    assert any("#2354" in n or "not loaded" in n.lower() or "isn't loaded" in n.lower() for n in out["notes"])
