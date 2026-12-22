"""Find candidate city-published ArcGIS council or ward district layers (#4405).

    python -m ingestion.law_areas.find_council_layers --state AL
    python -m ingestion.law_areas.find_council_layers --state AL --limit 5
    python -m ingestion.law_areas.find_council_layers --state AL --limit 5 --json

Strictly read-only: queries the public ArcGIS Online REST search endpoint for
polygon Feature Services matching each city's name and state, inspects each
candidate layer's metadata (geometry type, field names for district/member/contact,
publisher/ownership signals, and feature count), and prints candidates so a
person can verify ownership and council seat count before adding a row to
``dbt_project/seeds/law_area_boundary_layer.csv``.

Never writes to the seed or warehouse. Requests run sequentially, ``--delay``
seconds apart, identified as ``open-navigator``; HTTP 403 or 429 stops the run
immediately without retrying harder (AGENTS.md, Scraping).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Optional, Sequence
from urllib.parse import urlsplit

import httpx
from loguru import logger

from ingestion.shelters.directory import USER_AGENT, _dsn
from ingestion.shelters.open_data import StopFetching

ARCGIS_SEARCH_URL = "https://www.arcgis.com/sharing/rest/search"
SEED_PATH = Path("dbt_project/seeds/law_area_boundary_layer.csv")

DISTRICT_FIELD_PRIORITY = (
    "district_id", "district", "ward", "council_dist", "councildist", "dist", "dist_id", "dist_num", "name",
)
MEMBER_FIELD_PRIORITY = (
    "rep_name", "council_member", "councilmember", "representative", "member_name", "member", "councilor",
    "council_rep", "elected_official",
)
EMAIL_FIELD_PRIORITY = ("district_email", "email", "rep_email", "contact_email")
PHONE_FIELD_PRIORITY = ("district_phone", "phone", "rep_phone", "contact_phone")
URL_FIELD_PRIORITY = ("url", "website", "webpage", "link", "profile_url")

_STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri",
    "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio",
    "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
    "DC": "District of Columbia",
}

_COUNCIL_NAME_RE = re.compile(r"\b(?:council|ward|aldermanic|commission)\s*(?:district|ward|boundary|boundaries)?\b|\bwards?\b", re.IGNORECASE)
_NON_COUNCIL_RE = re.compile(r"\b(?:school|water|fire|sewer|historic|zoning|flood|census|congressional|senate|house|precinct|voting|polling|zip)\b", re.IGNORECASE)
_GENERIC_GOV_HOSTS = frozenset({"www", "city", "cityof", "town", "townof", "gov", "org", "com", "us", "net", "al", "gis", "maps", "data"})


@dataclass
class LayerCandidate:
    jurisdiction_id: str
    place_name: str
    state_code: str
    title: str
    owner: str
    access_info: str
    layer_url: str
    feature_count: Optional[int]
    district_field: Optional[str]
    member_field: Optional[str]
    email_field: Optional[str]
    phone_field: Optional[str]
    url_field: Optional[str]
    owner_match: bool
    already_seeded: bool
    item_url: str


def seeded_council_jurisdictions(path: Path = SEED_PATH) -> set[str]:
    if not path.exists():
        return set()
    with path.open(newline="", encoding="utf-8") as f:
        return {
            (r.get("jurisdiction_id") or "").strip()
            for r in csv.DictReader(f)
            if (r.get("boundary_kind") or "").strip() == "council_district" and (r.get("jurisdiction_id") or "").strip()
        }


def _host_tokens(website_url: Optional[str]) -> set[str]:
    if not website_url:
        return set()
    host = (urlsplit(website_url if "//" in website_url else f"https://{website_url}").hostname or "").lower()
    tokens = {t for t in re.split(r"[.-]", host) if len(t) >= 4 and t not in _GENERIC_GOV_HOSTS}
    return tokens


def pick_field(field_names: Sequence[str], priority: Sequence[str]) -> Optional[str]:
    """Return the original field name matching the highest-priority candidate (case-insensitive)."""
    by_lower = {f.lower(): f for f in field_names}
    for cand in priority:
        if cand in by_lower:
            return by_lower[cand]
    for cand in priority:
        for low, orig in by_lower.items():
            if cand != "name" and cand in low:
                return orig
    return None


def matches_city_owner(
    *,
    place_name: str,
    state_code: str,
    website_url: Optional[str],
    owner: str,
    access_info: str,
    copyright_text: str,
    title: str,
    service_url: str,
) -> bool:
    """True when the ArcGIS item carries explicit city-government ownership signals."""
    city = " ".join(re.findall(r"[a-z]+", place_name.lower()))
    city_compact = city.replace(" ", "")
    if not city_compact:
        return False
    combined = " ".join([owner, access_info, copyright_text, title, service_url]).lower()
    if city not in combined and city_compact not in combined:
        return False

    # Prefer explicit city website host tokens, .gov / city-of signals, or state marker.
    host_tokens = _host_tokens(website_url)
    if host_tokens and any(tok in combined for tok in host_tokens):
        return True
    st = state_code.upper()
    st_name = _STATE_NAMES.get(st, "").lower()
    has_state = bool(re.search(rf"\b{re.escape(st.lower())}\b", combined)) or (bool(st_name) and st_name in combined)
    has_city_label = bool(re.search(rf"\b(?:city of|town of|village of)\s+{re.escape(city)}\b", combined))
    return has_city_label or (city in combined and has_state)


def is_council_layer_name(title: str, layer_name: str) -> bool:
    """True when a service/layer name looks like council or ward districts rather than zoning/school/state."""
    text = f"{title} {layer_name}"
    if not _COUNCIL_NAME_RE.search(text):
        return False
    if _NON_COUNCIL_RE.search(layer_name):
        return False
    return True


def build_search_query(place_name: str, state_code: str) -> str:
    return f'{place_name} council district type:"Feature Service"'


def _get_json(client: httpx.Client, url: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    resp = client.get(url, params=params)
    if resp.status_code in (403, 429):
        raise StopFetching(f"HTTP {resp.status_code} from {url}; stopping discovery")
    resp.raise_for_status()
    return resp.json()


def inspect_feature_service(
    client: httpx.Client,
    item: dict[str, Any],
    *,
    jurisdiction_id: str,
    place_name: str,
    state_code: str,
    website_url: Optional[str],
    already_seeded: bool,
    delay: float,
) -> list[LayerCandidate]:
    """Inspect one ArcGIS Feature Service item and return polygon council/ward layer candidates."""
    service_url = (item.get("url") or "").rstrip("/")
    if not service_url or "featureserver" not in service_url.lower():
        return []
    title = str(item.get("title") or "")
    owner = str(item.get("owner") or "")
    access_info = str(item.get("accessInformation") or "")
    item_id = str(item.get("id") or "")
    item_url = f"https://www.arcgis.com/home/item.html?id={item_id}" if item_id else service_url

    # If the item URL already points at a specific layer (/FeatureServer/0), inspect it directly.
    if re.search(r"/FeatureServer/\d+$", service_url, re.IGNORECASE):
        layer_urls = [service_url]
    else:
        meta = _get_json(client, service_url, {"f": "json"})
        time.sleep(delay)
        layers = meta.get("layers") or []
        layer_urls = [
            f"{service_url}/{ly['id']}"
            for ly in layers
            if isinstance(ly, dict) and ly.get("id") is not None and is_council_layer_name(title, str(ly.get("name") or ""))
        ]

    candidates: list[LayerCandidate] = []
    for lurl in layer_urls:
        lmeta = _get_json(client, lurl, {"f": "json"})
        time.sleep(delay)
        if lmeta.get("geometryType") != "esriGeometryPolygon":
            continue
        lname = str(lmeta.get("name") or "")
        if not is_council_layer_name(title, lname):
            continue
        field_names = [str(f["name"]) for f in (lmeta.get("fields") or []) if isinstance(f, dict) and f.get("name")]
        count_resp = _get_json(client, f"{lurl}/query", {"where": "1=1", "returnCountOnly": "true", "f": "json"})
        time.sleep(delay)
        feat_count = count_resp.get("count") if isinstance(count_resp.get("count"), int) else None
        copyright_text = str(lmeta.get("copyrightText") or "")
        owner_ok = matches_city_owner(
            place_name=place_name,
            state_code=state_code,
            website_url=website_url,
            owner=owner,
            access_info=access_info,
            copyright_text=copyright_text,
            title=title,
            service_url=lurl,
        )
        candidates.append(
            LayerCandidate(
                jurisdiction_id=jurisdiction_id,
                place_name=place_name,
                state_code=state_code.upper(),
                title=f"{title} / {lname}" if lname and lname.lower() not in title.lower() else title,
                owner=owner,
                access_info=access_info,
                layer_url=lurl,
                feature_count=feat_count,
                district_field=pick_field(field_names, DISTRICT_FIELD_PRIORITY),
                member_field=pick_field(field_names, MEMBER_FIELD_PRIORITY),
                email_field=pick_field(field_names, EMAIL_FIELD_PRIORITY),
                phone_field=pick_field(field_names, PHONE_FIELD_PRIORITY),
                url_field=pick_field(field_names, URL_FIELD_PRIORITY),
                owner_match=owner_ok,
                already_seeded=already_seeded,
                item_url=item_url,
            )
        )
    return candidates


def find_for_place(
    client: httpx.Client,
    *,
    jurisdiction_id: str,
    place_name: str,
    state_code: str,
    website_url: Optional[str] = None,
    already_seeded: bool = False,
    num: int = 8,
    delay: float = 1.5,
) -> list[LayerCandidate]:
    """Search ArcGIS Online for candidate council/ward district polygon layers for one city."""
    data = _get_json(
        client,
        ARCGIS_SEARCH_URL,
        {"q": build_search_query(place_name, state_code), "num": num, "f": "json"},
    )
    time.sleep(delay)
    found: list[LayerCandidate] = []
    for item in data.get("results") or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "")
        if _NON_COUNCIL_RE.search(title):
            continue
        # Service titles can be generic (e.g. "Tuscaloosa Administrative Areas");
        # inspect_feature_service verifies each inner layer name and polygon type.
        host_tokens = _host_tokens(website_url)
        owner = str(item.get("owner") or "").lower()
        looks_local = (
            bool(_COUNCIL_NAME_RE.search(title))
            or bool(re.search(r"\b(?:administrative|boundar|district|ward|gov)\b", title, re.IGNORECASE))
            or (bool(host_tokens) and any(tok in owner for tok in host_tokens))
        )
        if not looks_local:
            continue
        try:
            found.extend(
                inspect_feature_service(
                    client,
                    item,
                    jurisdiction_id=jurisdiction_id,
                    place_name=place_name,
                    state_code=state_code,
                    website_url=website_url,
                    already_seeded=already_seeded,
                    delay=delay,
                )
            )
        except httpx.HTTPError as exc:
            logger.warning("{}: skipped {}: {}", jurisdiction_id, item.get("url"), exc)
    found.sort(key=lambda c: (not c.owner_match, c.feature_count is None, c.title.lower()))
    return found


def load_places(state_code: str, *, limit: Optional[int], dsn: str) -> list[tuple[str, str, str, Optional[str]]]:
    import psycopg2

    conn = psycopg2.connect(_dsn(dsn))
    try:
        with conn.cursor() as cur:
            if limit is not None and limit > 0:
                cur.execute(
                    """
                    SELECT jurisdiction_id, name, state_code, website_url
                    FROM public.jurisdictions
                    WHERE state_code = %s AND jurisdiction_type IN ('city', 'town')
                    ORDER BY population DESC NULLS LAST, jurisdiction_id
                    LIMIT %s
                    """,
                    (state_code.upper(), limit),
                )
            else:
                cur.execute(
                    """
                    SELECT jurisdiction_id, name, state_code, website_url
                    FROM public.jurisdictions
                    WHERE state_code = %s AND jurisdiction_type IN ('city', 'town')
                    ORDER BY population DESC NULLS LAST, jurisdiction_id
                    """,
                    (state_code.upper(),),
                )
            return list(cur.fetchall())
    finally:
        conn.close()


def format_candidates(candidates: Sequence[LayerCandidate]) -> str:
    if not candidates:
        return "No candidate council or ward district layers found."
    lines = [
        f"{'PLACE':<28} {'OWNER_OK':<8} {'COUNT':>5} {'DIST':<14} {'MEMBER':<16} LAYER_URL",
        "-" * 115,
    ]
    for c in candidates:
        tag = f"{c.place_name}, {c.state_code}" + (" [seeded]" if c.already_seeded else "")
        cnt = str(c.feature_count) if c.feature_count is not None else "?"
        lines.append(
            f"{tag[:28]:<28} {str(c.owner_match):<8} {cnt:>5} "
            f"{(c.district_field or '-')[:14]:<14} {(c.member_field or '-')[:16]:<16} {c.layer_url}"
        )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--state", required=True, help="2-letter state code, e.g. AL")
    p.add_argument("--limit", type=int, default=10, help="most populous cities/towns to search (default 10)")
    p.add_argument("--delay", type=float, default=1.5, help="seconds between HTTP requests (default 1.5)")
    p.add_argument("--seed", type=Path, default=SEED_PATH, help=f"seed file to mark already-seeded places (default {SEED_PATH})")
    p.add_argument("--json", action="store_true", help="print JSON instead of a table")
    p.add_argument("--dsn", default="", help="warehouse DSN (default: local warehouse)")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    args = build_parser().parse_args(argv)
    seeded = seeded_council_jurisdictions(args.seed)
    places = load_places(args.state, limit=args.limit, dsn=args.dsn)
    all_candidates: list[LayerCandidate] = []
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=20.0, follow_redirects=True) as client:
        for jid, name, sc, website_url in places:
            try:
                hits = find_for_place(
                    client,
                    jurisdiction_id=jid,
                    place_name=name,
                    state_code=sc,
                    website_url=website_url,
                    already_seeded=jid in seeded,
                    delay=args.delay,
                )
            except StopFetching as exc:
                logger.warning("{}", exc)
                break
            all_candidates.extend(hits)
    if args.json:
        print(json.dumps([asdict(c) for c in all_candidates], indent=2))
    else:
        print(format_candidates(all_candidates))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
