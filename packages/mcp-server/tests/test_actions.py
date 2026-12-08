"""get_directions and contact_script (#2522)."""

from __future__ import annotations

from urllib.parse import parse_qs, unquote, urlparse

import pytest
from test_local_issue import OFFICIALS, UPCOMING, _routes
from test_tools import ctx_for

from navigator_mcp import actions as a
from navigator_mcp import help as h


def _dest(url: str) -> str:
    return parse_qs(urlparse(url).query)["destination"][0]


def test_directions_url_from_address_is_the_public_maps_format():
    url = a.directions_url("Tuscaloosa City Hall", "2201 University Blvd", "Tuscaloosa", "AL")
    assert url.startswith("https://www.google.com/maps/dir/?api=1&destination=")
    assert _dest(url) == "Tuscaloosa City Hall, 2201 University Blvd, Tuscaloosa, AL"
    assert "%20" in url and " " not in url  # encoded


def test_directions_url_prefers_coordinates_and_takes_a_travel_mode():
    url = a.directions_url("Site", "1 Main St", latitude=33.2098, longitude=-87.5692, travel_mode="walking")
    q = parse_qs(urlparse(url).query)
    assert q["destination"] == ["33.209800,-87.569200"] and q["travelmode"] == ["walking"]


def test_no_route_without_an_address_or_coordinates():
    assert a.directions_url("Somewhere") is None
    with pytest.raises(a.ActionError):
        a.get_directions(name="Somewhere")
    with pytest.raises(a.ActionError):
        a.get_directions(address="1 Main St", travel_mode="teleport")
    with pytest.raises(a.ActionError):
        a.get_directions(latitude=33.0)


def test_get_directions_sends_no_starting_point():
    out = a.get_directions(address="2201 University Blvd", city="Tuscaloosa", state="AL")
    assert "origin" not in out["directions_url"]
    assert out["destination"] == "2201 University Blvd, Tuscaloosa, AL"


def test_help_items_get_directions_but_a_withheld_shelter_never_does():
    open_item = h._item({"name": "Shelter A", "address": "10 Elm St", "city": "Tuscaloosa", "state_code": "AL"})
    assert _dest(open_item["directions_url"]) == "Shelter A, 10 Elm St, Tuscaloosa, AL"
    dv = h._item({"name": "Safe House", "address": "secret", "city": "Tuscaloosa", "location_withheld": True})
    assert dv["directions_url"] is None and dv["address"] is None


def _upcoming_with_location():
    up = {**UPCOMING, "items": [{**UPCOMING["items"][0], "location": "2201 University Blvd"}]}
    return {"/api/topics/traffic-safety/upcoming": up}


def test_local_issue_meetings_carry_directions_when_the_source_gives_a_place():
    ctx, _ = ctx_for(_routes(**_upcoming_with_location()))
    m = h.local_issue(ctx, "tuscaloosa_0177256", "traffic-safety")["next"]["items"][0]
    assert _dest(m["directions_url"]) == "City Council, 2201 University Blvd, Tuscaloosa, AL"
    ctx, _ = ctx_for(_routes())  # no location in the source: no link
    assert h.local_issue(ctx, "tuscaloosa_0177256", "traffic-safety")["next"]["items"][0]["directions_url"] is None


def _issue(**over):
    ctx, _ = ctx_for(_routes(**over))
    return h.local_issue(ctx, "tuscaloosa_0177256", "traffic-safety", 3)


def test_call_script_names_the_meeting_with_directions_and_links_follow_up_text_and_email():
    officials = {**OFFICIALS, "officials": [{**OFFICIALS["officials"][0], "email": "mayor@tuscaloosa.gov"}]}
    out = a.contact_script(_issue(**_upcoming_with_location(), **{"/api/officials/contacts": officials}), "call")
    assert out["to"]["name"] == "Walt Maddox" and out["call_url"] == "tel:2052485311"
    assert "Traffic safety" in out["script"] and "[your name]" in out["script"] and "[what you want them to do]" in out["script"]
    assert "2026-12-16" in out["script"] and "google.com/maps/dir/" in out["script"]
    assert out["follow_up"]["text_url"].startswith("sms:2052485311?&body=")
    assert "google.com/maps/dir/" in unquote(out["follow_up"]["text_url"])
    assert out["follow_up"]["email_url"].startswith("mailto:mayor@tuscaloosa.gov?subject=")
    assert out["next_meeting"]["directions_url"]


def test_text_and_email_channels_and_missing_contacts_say_so():
    issue = _issue()
    text = a.contact_script(issue, "text")
    assert text["text_url"].startswith("sms:2052485311") and text["follow_up"] is None
    email = a.contact_script(issue, "email")  # the mayor has no email on record
    assert email["email_url"] is None and any("No office email" in n for n in email["notes"])
    assert email["subject"] == "Traffic safety in Tuscaloosa"
    with pytest.raises(a.ActionError):
        a.contact_script(issue, "fax")


def test_nothing_is_invented_when_there_is_no_official_or_meeting():
    out = a.contact_script(
        _issue(**{"/api/officials/contacts": {**OFFICIALS, "officials": []},
                  "/api/topics/traffic-safety/upcoming": {**UPCOMING, "items": [], "total": 0}}),
        "call",
    )
    assert out["to"] is None and out["call_url"] is None and out["next_meeting"] is None
    assert "the council" in out["script"]
    assert any("No official contact" in n for n in out["notes"]) and any("No upcoming meeting" in n for n in out["notes"])
