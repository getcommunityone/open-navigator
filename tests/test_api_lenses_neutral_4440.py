"""#4440: the "closer look" lens never implies wrongdoing, and contracts flagged against a default limit aren't served."""

from __future__ import annotations

import json
from pathlib import Path

from api.routes import lenses
from api.routes.lenses import _build_gap_flag_card

FORBIDDEN = (
    "Manual human review",
    "sole-source",
    "Worth a closer look",
    "Meetings worth a closer look",
    "left out —",
    "Left out of record",
    "AI facts corrected",
)


def _gap_row() -> dict:
    return {
        "gap_json": json.dumps({"minutes_omissions": [{"detail": "a"}, {"detail": "b"}], "corrections": [{"detail": "c"}]}),
        "document_type": "Minutes",
        "body_name": "City Council",
        "jurisdiction_name": "Tuscaloosa",
        "census_geoid": "0177256",
        "event_meeting_id": 12,
        "doc_date": None,
        "meeting_date": None,
        "state_code": "AL",
        "state": "Alabama",
    }


def test_threshold_flags_are_not_served_until_real_limits_exist() -> None:
    # item_flags compares every contract with one default $50,000 limit, not the town's own (#4442).
    assert lenses.SERVE_THRESHOLD_FLAGS is False


def test_a_gap_card_says_the_records_differ_and_nothing_more() -> None:
    card = _build_gap_flag_card(_gap_row())
    assert card.headline == "Where the minutes and the video differ — City Council"
    assert card.badge == "Minutes and video differ"
    labels = [s.label for s in card.stats]
    assert labels == ["In the recording, not the minutes", "Corrections to our summary"]
    assert [s.value for s in card.stats] == ["2", "1"]


def test_no_served_string_in_the_lens_route_implies_wrongdoing() -> None:
    src = Path(lenses.__file__).read_text(encoding="utf-8")
    # Comments may tell the history; served strings may not. Check only lines that aren't comments.
    code = "\n".join(line for line in src.splitlines() if not line.lstrip().startswith("#"))
    for phrase in FORBIDDEN:
        assert phrase not in code, phrase
