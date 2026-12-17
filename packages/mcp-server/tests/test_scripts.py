"""Script templates and roles (#2526)."""

from __future__ import annotations

import pytest
from test_actions import _issue, _upcoming_with_location
from test_tools import BASE_ROUTES, ctx_for

from navigator_mcp import actions as a
from navigator_mcp import help as h
from navigator_mcp import scripts as s


def test_every_role_declares_label_channels_and_source():
    listed = {r["role"]: r for r in s.roles()}
    assert set(listed) == {"resident_to_official", "family_member", "self_seeking_support",
                           "helping_someone_homeless", "family_of_incarcerated", "talking_politics_with_family"}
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
    assert out["channel"] == "conversation" and len(out["guidance"]["steps"]) == 9  # SAMHSA's 5 + Crisis Text Line's 3 (#2530) + getting there (#2565)
    assert len([st for st in out["guidance"]["steps"] if not st.get("source")]) == 5
    assert [st["step"] for st in out["guidance"]["steps"] if st.get("source") == "CommunityOne Navigator"] == ["Plan how to get there"]
    assert out["guidance"]["what_to_say"][0] == "I've been worried about you. Can we talk? If not, who are you comfortable talking to?"
    assert len(out["guidance"]["what_to_say"]) == 4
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


# --- #2530: Crisis Text Line, the self-support role, and the generated docs page ---------------------------------

from pathlib import Path

DOCS_PAGE = Path(__file__).resolve().parents[3] / "web_docs/docs/development/script-templates.md"


def _all_text(obj) -> str:
    if isinstance(obj, dict):
        return " ".join(_all_text(v) for v in obj.values())
    if isinstance(obj, (list, tuple)):
        return " ".join(_all_text(v) for v in obj)
    return str(obj)


def test_crisis_text_line_is_named_and_reached_as_its_guidelines_ask():
    ctl = s.CRISIS_TEXT_LINE
    assert ctl["name"] == "Crisis Text Line" and ctl["text"] == "Text HOME to 741741"
    assert ctl["spanish"] == "Text HOLA to 741741" and "volunteer Crisis Counselor" in ctl["what"]
    for role in ("family_member", "self_seeking_support"):
        out = a.get_script(role)
        assert any(x["name"] == "Crisis Text Line" for x in out["helplines"]), role
        body = _all_text(out)
        assert "CTL" not in body and "hotline" not in body.lower(), role  # brand guidelines
    assert any(x["name"] == "Crisis Text Line" for x in h._hotlines("mental_health"))
    assert all(x["name"] != "Crisis Text Line" for x in h._hotlines("food"))


def test_family_member_has_a_check_in_text_and_crisis_text_line_steps():
    out = a.get_script("family_member", "text")
    assert out["channel"] == "text" and out["script"].startswith("Hey, I've been thinking about you.")
    assert [st["step"] for st in out["guidance"]["steps"] if st.get("source") == "Crisis Text Line"] == [
        "Let them choose", "Share a way to reach help any time", "Act if there is danger"]
    assert a.get_script("family_member")["script"] is None  # conversation: steps and lines, no single script


def test_self_seeking_support_role():
    out = a.get_script("self_seeking_support")
    assert out["channel"] == "text" and out["text_url"] == "sms:741741?&body=HOME"
    assert out["script"] == "Hi, I'm having a hard time right now and could use someone to talk to."
    assert any("911" in n for n in out["notes"]) and out["source"]["url"] == "https://www.crisistextline.org/text-us/"
    with pytest.raises(a.ActionError):
        a.get_script("self_seeking_support", "call")


def test_docs_page_is_generated_from_the_code():
    assert DOCS_PAGE.read_text(encoding="utf-8") == s.to_markdown(), (
        "web_docs/docs/development/script-templates.md is out of date: run "
        "`python -m navigator_mcp.scripts --markdown > web_docs/docs/development/script-templates.md`"
    )


@pytest.mark.parametrize(("role", "urls"), [
    ("helping_someone_homeless", {"https://homelesstraining.com/"}),
    ("family_of_incarcerated", {"https://www.prisonfellowship.org/resources/support-friends-family-of-prisoners/",
                                "https://nrccfi.camden.rutgers.edu/"}),
    ("talking_politics_with_family", {"https://braverangels.org/what-we-do/take-an-ecourse/"}),
])
def test_outside_resource_roles_cite_and_link_their_sources(role, urls):
    out = a.get_script(role)
    assert out["scripts_version"] == s.SCRIPTS_VERSION == "1.5.0"
    assert {x["url"] for x in out["guidance"]["learn_more"]} == urls
    assert out["source"]["url"] in urls and out["credit"] and "in our words" in out["credit"]
    assert out["guidance"]["steps"] and all(st["step"] and st["how"] for st in out["guidance"]["steps"])
    assert out["script"] and out["channel"] == "conversation"
    assert any("Nothing about the person" in n for n in out["notes"])


def test_text_channel_for_family_roles_and_refused_where_not_offered():
    assert "[day]" in a.get_script("family_of_incarcerated", "text")["script"]
    assert "[the issue]" in a.get_script("talking_politics_with_family", "text")["script"]
    with pytest.raises(a.ActionError):
        a.get_script("helping_someone_homeless", "text")


def test_homeless_role_lists_shelters_near_a_place_when_given():
    calls = []

    def help_for(need):
        calls.append(need)
        return {"results": [{"name": "Shelter A", "directions_url": "https://www.google.com/maps/dir/?api=1&destination=x"}],
                "note": "From the homeless resources list."}

    out = a.get_script("helping_someone_homeless", help_for=help_for)
    assert calls == ["shelter"] and out["resources"][0]["name"] == "Shelter A"
    assert "From the homeless resources list." in out["notes"]
    assert any("Give a place" in n for n in a.get_script("helping_someone_homeless")["notes"])


def _scripts_of(role):
    """Every forwardable script a role can return: its templates (resident: rendered with sample values)."""
    if role == "resident_to_official":
        return list(s.render_resident("Tuscaloosa", "Traffic safety", "Walt Maddox, Mayor", "Walt Maddox", "").values())
    return list(s.ROLES[role]["templates"].values())


@pytest.mark.parametrize("role", list(s.ROLES))
def test_scripts_never_carry_guidance_sources_or_links(role):
    """#2573: the words meant to be sent or said hold no tips, training, organization names or links."""
    spec = s.ROLES[role]
    orgs = {spec["source"]["publisher"]} | {x["name"].split(":")[0].split(" (")[0] for x in spec.get("learn_more", [])}
    orgs |= {"Crisis Text Line", "SAMHSA", "Braver Angels", "Prison Fellowship", "NRCCFI", "Homeless Training", "CommunityOne Navigator"}
    for text in _scripts_of(role):
        low = text.lower()
        assert "http" not in low and "www." not in low, text
        for word in ("course", "training", "guidance", "local_issue"):
            assert word not in low, (word, text)
        for org in orgs:
            assert org.lower() not in low, (org, text)


@pytest.mark.parametrize("role", ["family_member", "self_seeking_support", "helping_someone_homeless",
                                  "family_of_incarcerated", "talking_politics_with_family"])
def test_guidance_is_its_own_block_and_can_be_turned_off(role):
    on = a.get_script(role)
    assert on["guidance_available"] is True and on["guidance"]["steps"]
    for k in ("steps", "what_to_say", "learn_more", "check_in_text"):
        assert k not in on
    off = a.get_script(role, include_guidance=False)
    assert "guidance" not in off and off["guidance_available"] is True
    assert off["script"] == on["script"] and off["source"] == on["source"]


def test_no_step_advertises_a_course_or_names_a_tool():
    for role, spec in s.ROLES.items():
        for st in spec.get("steps", []):
            assert st["step"] != "Learn the skills" and "local_issue" not in st["how"], (role, st)


def test_guidance_is_titled_know_before_you_by_channel():
    assert a.get_script("family_of_incarcerated")["guidance"]["title"] == "Know before you talk"
    assert a.get_script("family_of_incarcerated", "text")["guidance"]["title"] == "Know before you text"
    assert s.know_before_you(("conversation", "text")) == "Know before you talk or text"
    assert s.know_before_you(("call", "text", "email")) == "Know before you call, text or email"


def test_know_before_you_go_for_meetings_and_appointments():
    m = a.get_directions("City Hall", "2201 University Blvd", "Tuscaloosa", "AL", purpose="meeting")
    assert m["know_before_you_go"]["title"] == "Know before you go"
    assert any("agenda" in t for t in m["know_before_you_go"]["tips"])
    ap = a.get_directions("Clinic", "1 Main St", "Tuscaloosa", "AL", purpose="appointment")
    assert any("Call ahead" in t for t in ap["know_before_you_go"]["tips"])
    assert "know_before_you_go" not in a.get_directions("City Hall", "2201 University Blvd", "Tuscaloosa", "AL")
    with pytest.raises(a.ActionError):
        a.get_directions("City Hall", "2201 University Blvd", purpose="party")


CONVERSATION_ROLES = ["family_member", "helping_someone_homeless", "family_of_incarcerated", "talking_politics_with_family"]


@pytest.mark.parametrize("role", list(s.ROLES))
def test_every_role_has_specific_do_and_avoid(role):
    """#2582: each item names what to do or avoid and says how, specifically."""
    spec = s.ROLES[role]
    assert len(spec["do"]) >= 3 and len(spec["avoid"]) >= 2
    for x in spec["do"] + spec["avoid"]:
        assert x["what"] and len(x["how"].split()) >= 6, x
    for x in spec["avoid"]:
        assert x["what"].startswith("Don't"), x


@pytest.mark.parametrize("role", CONVERSATION_ROLES)
def test_conversation_roles_cover_listening_and_patience(role):
    whats = " ".join(x["what"].lower() for x in s.ROLES[role]["do"])
    assert "listen" in whats and "patient" in whats


def test_do_and_avoid_come_in_the_guidance_block_with_a_note():
    out = a.get_script("family_member")
    g = out["guidance"]
    assert g["do"] and g["avoid"] and g["note"] == s.DO_AVOID_NOTE
    assert "do" not in out and "avoid" not in out
    assert "do" not in a.get_script("family_member", include_guidance=False)


def test_resident_role_now_has_guidance_titled_by_channel():
    issue = _issue(**_upcoming_with_location())
    out = a.get_script("resident_to_official", "call", issue=lambda: issue)
    assert out["guidance_available"] is True and out["guidance"]["title"] == "Know before you call"
    assert any("one clear ask" in x["what"].lower() for x in out["guidance"]["do"])


def test_know_before_you_go_has_do_and_avoid():
    for purpose in s.GO_PURPOSES:
        g = s.know_before_you_go(purpose)
        assert g["do"] and g["avoid"] and any("patient" in x["what"].lower() for x in g["do"])
