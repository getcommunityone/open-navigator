"""Tests for the get_meeting_participation MCP tool (#4934)."""

from navigator_mcp import tools
from navigator_mcp.places import Place


class _FakeAPI:
    def __init__(self, payload):
        self._payload = payload
        self.calls = []

    def get(self, path, params=None):
        self.calls.append((path, params))
        return self._payload


class _FakePlaces:
    def __init__(self, place):
        self._place = place

    def resolve(self, raw):
        return self._place if raw in {self._place.jurisdiction_id, "0177256", "tuscaloosa-alabama"} else None


TUSCALOOSA = Place(
    jurisdiction_id="tuscaloosa_0177256",
    name="Tuscaloosa",
    state="Alabama",
    state_code="AL",
)


def test_get_meeting_participation_returns_verified_record():
    payload = {
        "available": True,
        "jurisdiction_id": "tuscaloosa_0177256",
        "participation": {
            "meetings_page_url": "https://www.tuscaloosa.com/meetings",
            "meeting_notice_url": "https://assets.caboosecms.com/media/15606892_meetings-notice-12142026---12182026-revised.pdf?1797358295",
            "in_person_instructions": "Citizens can attend meetings in-person to speak. An appointment is not required.",
            "venue_address": "Tuscaloosa City Hall, 2230 7th Street, Tuscaloosa, AL 35401",
            "parking_instructions": "Free visitor parking is provided in the Intermodal Facility.",
            "written_comment_accepted": True,
            "written_comment_email": "cityclerk@tuscaloosa.com",
            "written_comment_instructions": "Submit a written comment by emailing cityclerk@tuscaloosa.com.",
            "source_url": "https://www.tuscaloosa.com/meetings",
            "checked_date": "2026-12-20",
        },
        "note": None,
    }
    api = _FakeAPI(payload)
    ctx = tools.Ctx(api=api, places=_FakePlaces(TUSCALOOSA))

    out = tools.get_meeting_participation(ctx, "tuscaloosa-alabama")
    assert api.calls == [("/api/places/tuscaloosa_0177256/meeting-participation", None)]
    assert out["available"] is True
    assert out["participation"]["written_comment_email"] == "cityclerk@tuscaloosa.com"
    assert out["openpublica_government_id"] == "tuscaloosa-alabama"


def test_get_meeting_participation_when_missing_says_so():
    api = _FakeAPI({"available": True, "jurisdiction_id": "tuscaloosa_0177256", "participation": None, "note": None})
    ctx = tools.Ctx(api=api, places=_FakePlaces(TUSCALOOSA))

    out = tools.get_meeting_participation(ctx, "0177256")
    assert out["available"] is True
    assert out["participation"] is None
    assert any("Never guess" in n for n in out["notes"])
