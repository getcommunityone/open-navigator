"""api.app (the Dockerfile.app entry point) serves the meeting page routes (#3113)."""

from __future__ import annotations


def test_app_serves_meeting_routes() -> None:
    from api.app import app

    paths = {getattr(r, "path", "") for r in app.routes}
    assert "/api/meeting/{event_meeting_id}" in paths
    assert "/api/meeting/{video_id}/transcript" in paths
    assert "/api/meeting/by-video/{video_id}" in paths
    assert "/api/meeting/{event_meeting_id}/turns" in paths
