"""
List the counties in a state with no known public parcel endpoint (#2612).

A county is covered when OpenAddresses (``sources/us/<st>/*.json``) lists a
``parcels`` layer for it, or when ``seeds/<st>_manual_overrides.json`` names
one. Every other county from the Census gazetteer is a gap: the next step there
is a public-records request to the county tax assessor or revenue commissioner.

Usage:
    python -m scrapers.parcels.gaps --state AL
    # writes data/cache/parcels/al/_missing_counties.csv
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from loguru import logger

SEEDS_DIR = Path(__file__).resolve().parent / "seeds"
DEFAULT_OA_ROOT = Path("data/cache/openaddresses/openaddresses/sources/us")
DEFAULT_GAZETTEER = Path("data/cache/census/gazetteer/counties.csv")
DEFAULT_CACHE = Path("data/cache/parcels")


def _norm(name: str) -> str:
    name = name.strip().lower()
    for suffix in (" county", " parish", " borough"):
        name = name.removesuffix(suffix)
    return name.replace("_", " ").replace(".", "").strip()


def covered_counties(
    state: str, oa_root: Path = DEFAULT_OA_ROOT, seeds_dir: Path = SEEDS_DIR
) -> set[str]:
    covered: set[str] = set()
    oa_dir = oa_root / state.lower()
    if oa_dir.is_dir():
        for path in oa_dir.glob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            parcels = (data.get("layers") or {}).get("parcels")
            if isinstance(parcels, list) and parcels:
                cov = (
                    data.get("coverage")
                    if isinstance(data.get("coverage"), dict)
                    else {}
                )
                covered.add(_norm(cov.get("county") or path.stem))
    overrides = seeds_dir / f"{state.lower()}_manual_overrides.json"
    if overrides.is_file():
        for entry in json.loads(overrides.read_text(encoding="utf-8")):
            covered.add(_norm(entry["county"]))
    return covered


def state_counties(
    state: str, gazetteer: Path = DEFAULT_GAZETTEER
) -> list[dict[str, str]]:
    with gazetteer.open(newline="", encoding="utf-8") as fh:
        return [
            {"county": r["NAME"], "geoid": r["GEOID"]}
            for r in csv.DictReader(fh)
            if r["USPS"].upper() == state.upper()
        ]


def missing_counties(
    state: str,
    *,
    oa_root: Path = DEFAULT_OA_ROOT,
    gazetteer: Path = DEFAULT_GAZETTEER,
    seeds_dir: Path = SEEDS_DIR,
) -> list[dict[str, str]]:
    covered = covered_counties(state, oa_root, seeds_dir)
    return [
        c for c in state_counties(state, gazetteer) if _norm(c["county"]) not in covered
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Counties with no known public parcel endpoint."
    )
    parser.add_argument("--state", required=True, help="Two-letter state code, e.g. AL")
    parser.add_argument("--oa-root", type=Path, default=DEFAULT_OA_ROOT)
    parser.add_argument("--gazetteer", type=Path, default=DEFAULT_GAZETTEER)
    parser.add_argument("-o", "--output", type=Path, default=None)
    args = parser.parse_args(argv)

    gaps = missing_counties(args.state, oa_root=args.oa_root, gazetteer=args.gazetteer)
    output = args.output or DEFAULT_CACHE / args.state.lower() / "_missing_counties.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["state_code", "county", "geoid", "request_status"]
        )
        writer.writeheader()
        for g in gaps:
            writer.writerow(
                {
                    "state_code": args.state.upper(),
                    **g,
                    "request_status": "not_requested",
                }
            )
    logger.success(
        "{} counties in {} have no known parcel endpoint; wrote {}",
        len(gaps),
        args.state.upper(),
        output,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
