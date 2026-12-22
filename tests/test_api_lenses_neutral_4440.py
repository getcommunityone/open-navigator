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


def test_threshold_flags_require_sourced_limit_and_never_use_default_50k() -> None:
    # #4442: threshold flags are served only when evidence holds a real approval_limit and source_url.
    src = Path(lenses.__file__).read_text(encoding="utf-8")
    assert lenses.SERVE_THRESHOLD_FLAGS is True
    assert "f.evidence ? 'source_url'" in src
    assert "f.evidence ? 'approval_limit'" in src
    code = "\n".join(line for line in src.splitlines() if not line.lstrip().startswith("#"))
    assert "Near a $50,000 amount" not in code


def test_a_gap_card_says_the_records_differ_and_nothing_more() -> None:
    card = _build_gap_flag_card(_gap_row())
    assert card is not None
    assert card.headline == "The minutes compared with our video summary — City Council"
    assert card.badge == "Minutes compared"
    labels = [s.label for s in card.stats]
    assert labels == ["In our video summary, not the minutes", "Fixes to our summary"]
    assert [s.value for s in card.stats] == ["2", "1"]


def test_a_gap_card_shows_its_first_detail_as_evidence() -> None:
    """#4567: the card carries what the comparison found, not counts alone."""
    card = _build_gap_flag_card(_gap_row())
    assert card is not None and card.description == "Our AI comparison: a"
    row = _gap_row()
    row["gap_json"] = json.dumps({"minutes_omissions": [{"detail": "  "}], "corrections": [{"detail": "c"}]})
    card = _build_gap_flag_card(row)
    assert card is not None and card.description == "Our AI comparison: c"


def test_a_gap_row_with_no_detail_builds_no_card() -> None:
    row = _gap_row()
    row["gap_json"] = json.dumps({"minutes_omissions": [{"detail": ""}], "corrections": [{}]})
    assert _build_gap_flag_card(row) is None


def test_the_lens_never_says_the_minutes_differ_from_the_video() -> None:
    """#4567: it compares the minutes with our AI summary of the recording, not with the video itself."""
    src = Path(lenses.__file__).read_text(encoding="utf-8")
    assert "differ from the video" not in src
    assert "video differ" not in src


def test_no_served_string_in_the_lens_route_implies_wrongdoing() -> None:
    src = Path(lenses.__file__).read_text(encoding="utf-8")
    # Comments may tell the history; served strings may not. Check only lines that aren't comments.
    code = "\n".join(line for line in src.splitlines() if not line.lstrip().startswith("#"))
    for phrase in FORBIDDEN:
        assert phrase not in code, phrase
