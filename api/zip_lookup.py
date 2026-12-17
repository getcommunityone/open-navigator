"""Resolve a ZIP to its places from boundary overlap, asking only when it splits (#2927).

The owner's rule (2026-12-09): the person takes an action only when the ZIP has more than one answer. For each layer
(``place``, ``county``, ``school_district``, ``special_district:<function code>``), the jurisdiction holding at least
95% of the ZIP's population is resolved without a question. A layer below that bar gets one question, whose choices
carry their real population share. The unincorporated part of a ZIP has ``layer='place'`` and the county's
``jurisdiction_id``.

Rows come from ``zip_jurisdiction_overlap`` (one row per ZCTA x jurisdiction, from Census 2020 block populations). This
module is pure: it takes those rows and returns the ``GET /api/lookup/zip/{zip}`` body. Nothing about the person is
stored; the ZIP is only used.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

RESOLVE_SHARE = 0.95
# A choice below 1% of the ZIP's population is left out of a question, unless that would leave fewer than two.
MIN_CHOICE_SHARE = 0.01
_ZIP = re.compile(r"^\d{5}$")
_BASE_LAYERS = ("place", "county", "school_district")


def normalize_zip(raw: str) -> str:
    """The 5-digit ZIP from ``raw`` ("35401", "35401-1234", " 35401 "), or ``ValueError``."""
    s = (raw or "").strip()
    if re.match(r"^\d{5}-\d{4}$", s):
        s = s[:5]
    if not _ZIP.match(s):
        raise ValueError("A ZIP is 5 digits")
    return s


def _layer_order(layer: str) -> tuple[int, str]:
    if layer in _BASE_LAYERS:
        return (_BASE_LAYERS.index(layer), "")
    return (len(_BASE_LAYERS), layer)


def resolve_zip(zip_code: str, rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """``{zip, resolved: [{layer, jurisdiction_id, name}], questions: [{layer, choices: [...]}]}``.

    ``rows`` hold ``layer``, ``jurisdiction_id``, ``name`` and ``population_share`` (0..1), and optionally ``label``: the
    name as a choice shows it, when the name alone is unclear ("Ypsilanti (township)"). Rows for other ZIPs, with no
    share, or with a share of 0 are ignored. A layer with no rows is neither resolved nor asked.
    """
    z = normalize_zip(zip_code)
    by_layer: dict[str, list[Mapping[str, Any]]] = {}
    for r in rows:
        if str(r.get("zcta") or z) != z:
            continue
        share = r.get("population_share")
        if share is None or float(share) <= 0:
            continue
        by_layer.setdefault(str(r["layer"]), []).append(r)

    resolved: list[dict[str, Any]] = []
    questions: list[dict[str, Any]] = []
    for layer in sorted(by_layer, key=_layer_order):
        ranked = sorted(
            by_layer[layer],
            key=lambda r: (-float(r["population_share"]), str(r["jurisdiction_id"])),
        )
        top = ranked[0]
        if float(top["population_share"]) >= RESOLVE_SHARE:
            resolved.append(
                {
                    "layer": layer,
                    "jurisdiction_id": str(top["jurisdiction_id"]),
                    "name": str(top["name"]),
                    "state_code": top.get("state_code"),
                }
            )
            continue
        kept = [r for r in ranked if float(r["population_share"]) >= MIN_CHOICE_SHARE]
        if len(kept) < 2:
            kept = ranked[:2]
        questions.append(
            {
                "layer": layer,
                "choices": [
                    {
                        "jurisdiction_id": str(r["jurisdiction_id"]),
                        "name": str(r["name"]),
                        "label": str(r.get("label") or r["name"]),
                        "state_code": r.get("state_code"),
                        "population_share": round(float(r["population_share"]), 4),
                    }
                    for r in kept
                ],
            }
        )
    return {"zip": z, "resolved": resolved, "questions": questions}
