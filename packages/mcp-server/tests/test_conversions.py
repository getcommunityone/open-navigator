"""Write, call or attend MCP tools (#2297 step 4): official contacts only, real data only, identity-free events."""

from __future__ import annotations

import pytest
from test_tools import BASE_ROUTES, FakeAPI, ctx_for

from navigator_mcp import conversions as c
from navigator_mcp import tools
from navigator_mcp.api import APIError
from navigator_mcp.places import PlaceResolver

MID = "a" * 32
ICS = (
    "BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nSUMMARY:City Council - Rezoning\r\nDTSTART;TZID=America/Chicago:20270105T180000\r\n"
    "LOCATION:2230 7th Street\\, Tuscaloosa\r\nURL:https://example.gov/agenda\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
)
ICS_ALLDAY = "BEGIN:VEVENT\r\nSUMMARY:Hearing\r\nDTSTART;VALUE=DATE:20270105\r\nEND:VEVENT\r\n"
OFFICIALS = {"available": True, "officials": [
    {"name": "A. Mayor", "office": "Mayor", "phone": None, "email": "mayor@example.gov", "source_url": "https://example.gov/c"},
    {"name": "B. Member", "office": "Council Member", "phone": "205-555-0100", "email": None, "contact_url": "https://example.gov"},
]}


class API(FakeAPI):
    base_url = "https://api.test"

    def __init__(self, routes, ics=None):
        super().__init__(routes)
        self.ics, self.events = ics, []

    def get_bytes(self, path, params=None, max_bytes=0):
        if self.ics is None:
            raise APIError("404")
        return self.ics.encode()

    def post_event(self, path, body):
        self.events.append((path, body))
        return True


def make(extra=(), ics=None):
    api = API(BASE_ROUTES + [("/api/officials/contacts", {}, OFFICIALS)] + list(extra), ics)
    return tools.Ctx(api=api, places=PlaceResolver(api)), api


def test_letter_recipient_only_from_official_contacts_with_email():
    ctx, api = make(ics=ICS)
    out = c.draft_letter(ctx, "tuscaloosa_0177256", meeting_id=MID, stance="I support it", points=["parking"])
    assert out["recipient"]["email"] == "mayor@example.gov" and out["recipient"]["name"] == "A. Mayor"
    assert out["item"]["title"] == "City Council - Rezoning" and "parking" in out["letter"]
    assert any(p == "/api/officials/contacts" for p, _ in api.calls)


def test_letter_without_official_email_has_no_recipient():
    ctx, api = make()
    api.routes = [r for r in api.routes if r[0] != "/api/officials/contacts"]
    out = c.draft_letter(ctx, "tuscaloosa_0177256", topic="data-centers")
    assert out["recipient"] is None and any("no official email" in n for n in out["notes"])


def test_call_uses_official_phone_only():
    ctx, _ = make()
    out = c.call_script(ctx, "tuscaloosa_0177256", topic="data-centers")
    assert out["phone"] == "205-555-0100" and out["recipient"]["name"] == "B. Member"


def test_events_carry_no_identity_or_letter_text():
    ctx, api = make(ics=ICS)
    c.draft_letter(ctx, "tuscaloosa_0177256", meeting_id=MID, stance="SECRET VIEW", points=["SECRET POINT"])
    c.call_script(ctx, "tuscaloosa_0177256", meeting_id=MID)
    c.attend_meeting(ctx, MID)
    assert len(api.events) == 3
    for path, body in api.events:
        assert path == "/api/conversion-events" and set(body) <= set(c.EVENT_KEYS) and body["surface"] == "mcp"
        text = repr(body)
        for leak in ("SECRET", "mayor@", "205-555", "A. Mayor"):
            assert leak not in text


def test_record_event_refuses_other_keys_and_survives_failure():
    ctx, api = make()
    with pytest.raises(ValueError):
        c.record_event(ctx, "letter", "drafted", email="x@y.z")
    api.post_event = lambda *_: (_ for _ in ()).throw(RuntimeError("down"))
    assert c.record_event(ctx, "letter", "drafted") is False


def test_attend_with_time_and_location():
    ctx, _ = make(ics=ICS)
    out = c.attend_meeting(ctx, MID)
    assert out["starts_at"] == "2027-01-05T18:00:00" and out["time_zone"] == "America/Chicago" and not out["all_day"]
    assert out["location"] == "2230 7th Street, Tuscaloosa" and "destination=" in out["directions_url"]
    assert out["ics_url"] == f"https://api.test/api/meetings/{MID}/calendar.ics"
    assert "calendar.google.com" in out["google_calendar_url"] and "outlook" in out["outlook_calendar_url"]
    assert out["source_url"] == "https://example.gov/agenda"


def test_attend_all_day_without_location_says_so():
    ctx, _ = make(ics=ICS_ALLDAY)
    out = c.attend_meeting(ctx, MID)
    assert out["all_day"] and out["starts_at"] is None and out["directions_url"] is None
    assert any("all-day" in n for n in out["notes"]) and any("no location" in n for n in out["notes"])


def test_attend_unknown_meeting_and_bad_ids():
    ctx, _ = make()
    with pytest.raises(tools.ToolError):
        c.attend_meeting(ctx, MID)
    with pytest.raises(tools.ToolError):
        c.attend_meeting(ctx, "../etc/passwd")
    with pytest.raises(tools.ToolError):
        c.draft_letter(ctx, "tuscaloosa_0177256")
