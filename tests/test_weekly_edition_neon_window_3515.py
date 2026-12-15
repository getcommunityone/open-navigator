"""publish_public_serving keeps only a bounded window of weekly editions in materialize mode (#3515).

The whole archive (3.27M lines, ~1.4 GB locally) can't fit Neon's 0.5 GB budget, so the Neon bodies of weekly_edition
and weekly_edition_item must both filter on the same week_start window, and the standalone tables need their own keys.
"""

from __future__ import annotations

import re
from pathlib import Path

MACRO = (
    Path(__file__).resolve().parents[1]
    / "dbt_project/macros/publish_public_serving.sql"
).read_text(encoding="utf-8")


def _neon_bodies() -> str:
    start = MACRO.index("{%- set neon_bodies = {")
    return MACRO[start : MACRO.index("} -%}", start)]


def test_window_var_defaults_to_52_weeks():
    assert "var('weekly_edition_serving_weeks', 52) | int" in MACRO
    assert re.search(
        r"set edition_window = \"week_start >= \(date_trunc\('week', current_date\)",
        MACRO,
    )


def test_both_edition_tables_use_the_same_window_in_materialize_mode():
    bodies = _neon_bodies()
    for name in ("weekly_edition", "weekly_edition_item"):
        entry = re.search(
            rf"'{name}':\s*\n\s*\"select \* from gold\.{name} where \" ~ edition_window",
            bodies,
        )
        assert entry, f"{name} has no windowed neon body"


def test_view_mode_still_serves_the_full_archive():
    # View mode reads projections/gold directly; the window lives only in neon_bodies.
    assert (
        "edition_window"
        not in MACRO[MACRO.index("{#- DEFAULT: thin views over gold (dev). -#}") :]
    )


def test_standalone_tables_get_their_keys():
    assert (
        "weekly_edition_pkey on public.weekly_edition (jurisdiction_id, week_start)"
        in MACRO
    )
    assert (
        "weekly_edition_item_pkey on public.weekly_edition_item (weekly_edition_item_id)"
        in MACRO
    )
