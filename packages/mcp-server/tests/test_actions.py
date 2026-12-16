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


# --- Plan your trip (#2565) -------------------------------------------------------------------------------------------


def test_trip_plan_gives_a_link_per_mode_labelled_see_travel_time():
    t = a.trip_plan("City Hall", "2201 University Blvd", "Tuscaloosa", "AL")
    assert list(t["directions"]) == ["driving", "transit", "walking"]
    for mode, url in t["directions"].items():
        q = parse_qs(urlparse(url).query)
        assert q["travelmode"] == [mode] and q["destination"] == ["City Hall, 2201 University Blvd, Tuscaloosa, AL"]
    assert t["label"] == "see travel time"
    assert set(a.TRIP_MODES) <= set(a.TRAVEL_MODES)


def test_trip_plan_never_puts_a_starting_point_in_a_url():
    for t in (a.trip_plan(address="1 Main St", city="Tuscaloosa", state="AL"),
              a.trip_plan(latitude=33.2, longitude=-87.5, kind="service")):
        for url in t["directions"].values():
            q = parse_qs(urlparse(url).query)
            assert "origin" not in q and "origin" not in url and set(q) == {"api", "destination", "travelmode"}


def test_trip_plan_quotes_parking_only_from_the_record():
    t = a.trip_plan(address="1 Main St", parking_text="  Free parking in the  deck on 6th Street. ",
                    parking_source_url="https://tuscaloosa.gov/agenda", office_phone="205-248-5311")
    assert t["parking"] == {"text": "Free parking in the deck on 6th Street.",
                            "source_url": "https://tuscaloosa.gov/agenda", "quoted": True}


def test_trip_plan_falls_back_to_calling_the_office():
    t = a.trip_plan(address="1 Main St", office_phone="205-248-5311")
    assert t["parking"] == {"text": "Parking isn't listed. Call 205-248-5311 to ask.", "source_url": None,
                            "quoted": False}


def test_trip_plan_shows_nothing_it_does_not_hold():
    t = a.trip_plan(name="City Hall", kind="service")  # a name alone isn't routed; no parking, no phone
    assert t["directions"] == {} and t["parking"] is None and t["arrival_note"] is None
    from navigator_mcp.scripts import getting_there
    assert getting_there(t) == "" and getting_there(None) == ""


def test_trip_plan_arrival_note_only_for_a_meeting_without_online_sign_up():
    assert a.trip_plan(address="1 Main St")["arrival_note"] == a.ARRIVAL_NOTE
    assert a.trip_plan(address="1 Main St", comment_signup_online=True)["arrival_note"] is None
    assert a.trip_plan(address="1 Main St", kind="service")["arrival_note"] is None
    with pytest.raises(a.ActionError):
        a.trip_plan(address="1 Main St", kind="party")


def test_local_issue_meetings_carry_a_trip_beside_the_old_link():
    ctx, _ = ctx_for(_routes(**_upcoming_with_location()))
    m = h.local_issue(ctx, "tuscaloosa_0177256", "traffic-safety")["next"]["items"][0]
    assert m["directions_url"]  # the old field stays
    assert _dest(m["trip"]["directions"]["transit"]) == "City Council, 2201 University Blvd, Tuscaloosa, AL"
    assert m["trip"]["arrival_note"] == a.ARRIVAL_NOTE and m["trip"]["parking"] is None


def test_help_items_trip_uses_the_place_phone_and_never_for_a_withheld_shelter():
    item = h._item({"name": "Shelter A", "address": "10 Elm St", "city": "Tuscaloosa", "state_code": "AL",
                    "phone": "205-555-0100"})
    assert item["trip"]["parking"]["text"] == "Parking isn't listed. Call 205-555-0100 to ask."
    assert item["trip"]["arrival_note"] is None
    dv = h._item({"name": "Safe House", "address": "secret", "city": "Tuscaloosa", "location_withheld": True,
                  "phone": "205-555-0199"})
    assert dv["trip"] is None


def test_call_script_returns_a_getting_there_line_outside_the_script():
    out = a.contact_script(_issue(**_upcoming_with_location()), "call")
    assert out["getting_there"].startswith("Getting there: Open the driving, transit, walking directions")
    assert a.ARRIVAL_NOTE in out["getting_there"]
    assert "Getting there" not in out["script"]
    assert out["next_meeting"]["trip"]["directions"]
    # No place to route to and no parking or phone: only the arrival note, no directions.
    assert a.contact_script(_issue(), "call")["getting_there"] == "Getting there: " + a.ARRIVAL_NOTE
