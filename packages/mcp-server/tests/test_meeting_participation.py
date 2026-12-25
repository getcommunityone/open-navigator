"""Tests for the get_meeting_participation MCP tool (#4934)."""

import httpx
from navigator_mcp import tools
from navigator_mcp.api import NavigatorAPI
from navigator_mcp.places import Place


def _api(payload, status=200):
    """The real client over a stubbed network, so a call to a method it doesn't have fails here too (#5183)."""
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(status, json=payload)

    api = NavigatorAPI(
        base_url="http://api.test",
        min_interval=0,
        http_factory=lambda **kw: httpx.Client(transport=httpx.MockTransport(handler), **kw),
    )
    return api, calls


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
    api, calls = _api(payload)
    ctx = tools.Ctx(api=api, places=_FakePlaces(TUSCALOOSA))

    out = tools.get_meeting_participation(ctx, "tuscaloosa-alabama")
    assert calls == ["/api/places/tuscaloosa_0177256/meeting-participation"]
    assert out["available"] is True
    assert out["participation"]["written_comment_email"] == "cityclerk@tuscaloosa.com"
    assert out["openpublica_government_id"] == "tuscaloosa-alabama"


def test_get_meeting_participation_when_missing_says_so():
    api, _ = _api({"available": True, "jurisdiction_id": "tuscaloosa_0177256", "participation": None, "note": None})
    ctx = tools.Ctx(api=api, places=_FakePlaces(TUSCALOOSA))

    out = tools.get_meeting_participation(ctx, "0177256")
    assert out["available"] is True
    assert out["participation"] is None
    assert any("Never guess" in n for n in out["notes"])


def test_get_meeting_participation_404_is_unavailable_not_a_crash():
    api, _ = _api({"detail": "No place matches"}, status=404)
    ctx = tools.Ctx(api=api, places=_FakePlaces(TUSCALOOSA))

    out = tools.get_meeting_participation(ctx, "0177256")
    assert out["available"] is False
    assert out["participation"] is None
    assert any("not published yet" in n for n in out["notes"])
