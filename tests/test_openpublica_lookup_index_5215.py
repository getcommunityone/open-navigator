"""#5215: a meeting page finds Open Publica's copy through the primary key, not by reading every summary."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROUTES = Path(__file__).resolve().parents[1] / "api" / "routes"


@pytest.mark.parametrize("name", ["meetings.py", "openpublica_meetings.py"])
def test_the_meeting_map_join_can_use_the_meeting_id_index(name: str) -> None:
    source = (ROUTES / name).read_text(encoding="utf-8")
    joins = re.findall(r"FROM meeting_source_map k\s+JOIN meeting_openpublica (\w) ON (.+)", source)
    assert len(joins) == 1, "the Open Publica lookup moved: point this test at it"
    alias, condition = joins[0]
    # The column stands alone on its side: "'openpublica:' || meeting_id = …" would read the whole table.
    assert condition.strip() == f"{alias}.meeting_id = substr(k.source_id, length('openpublica:') + 1)"
