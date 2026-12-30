"""
Canonical ``jurisdiction_id`` format: ``{place_slug}_{geoid}`` (e.g. ``andalusia_0101708``, ``mobile_01097``).

Aligns bronze generated columns, ``int_jurisdictions``, scraped-meetings cache folders, and discovery loaders.
States remain 2-letter USPS (``AL``). Legacy typed ids (``municipality_0101852``, ``c-AL-0101852``) are still parsed.
"""

from __future__ import annotations

from collections import OrderedDict
import os
import re
import threading
from typing import Optional, Tuple

from core_lib.text import slug_snake_case

# Legacy: municipality_0101852, county_01097, school_district_0103360
_TYPED_JURISDICTION_ID_RE = re.compile(
    r"^(?P<jtype>county|municipality|state|township|school_district)_(?P<geoid>.+)$",
    re.I,
)
# Migration 013: c-AL-01001, m-AL-0100124
_PREFIXED_USPS_GEOID_RE = re.compile(
    r"^[csmz]-(?P<usps>[A-Za-z]{2})-(?P<geoid>\d+)$",
    re.I,
)
# Canonical: andalusia_0101708, mobile_01097
_SLUG_GEOID_RE = re.compile(r"^(?P<slug>[a-z][a-z0-9_]*)_(?P<geoid>\d+)$", re.I)

_UNICODE_SPACE_RE = re.compile(r"[\u00a0\u2000-\u200a\u202f\u205f\u3000]+")
_PLACE_OF_PREFIX_RE = re.compile(
    r"^(?:city|town|village|borough|township|county)\s+of\s+",
    re.I,
)
_PLACE_LSAD_SUFFIX_RE = re.compile(
    r"\s+(?:city|town|village|county|borough|cdp|municipality|township|parish|ccd)\s*$",
    re.I,
)

_SLUG_MAX_LEN = 56


def normalize_place_label_for_slug(name: str) -> str:
    """Census-style place name with LSAD / ``City of`` prefixes removed."""
    n = _UNICODE_SPACE_RE.sub(" ", (name or "").strip())
    n = _PLACE_OF_PREFIX_RE.sub("", n)
    n = _PLACE_LSAD_SUFFIX_RE.sub("", n).strip()
    return re.sub(r"\s+", " ", n).strip()


def place_slug_for_jurisdiction_id(name: str, *, max_length: int = _SLUG_MAX_LEN) -> str:
    """Lowercase snake_case slug used as the prefix in ``{slug}_{geoid}`` ids."""
    label = normalize_place_label_for_slug(name)
    return slug_snake_case(label, max_length=max_length)


def jurisdiction_id_from_name_geoid(
    name: str,
    geoid: str,
    *,
    jurisdiction_type: Optional[str] = None,
) -> str:
    """
    Build canonical ``jurisdiction_id``.

    ``jurisdiction_type`` is only required for 2-digit state FIPS (``state`` → ``state_01`` style
    is not used; states use USPS). For other types, only ``name`` and ``geoid`` matter.
    """
    g = str(geoid or "").strip().replace("-", "")
    if not g or not g.isdigit():
        return ""
    jt = (jurisdiction_type or "").lower()
    if jt == "state" and len(g) == 2:
        # Bronze states table uses USPS as jurisdiction_id; callers pass geoid FIPS here.
        return ""
    slug = place_slug_for_jurisdiction_id(name or g)
    return f"{slug}_{g}"


def infer_jurisdiction_type_from_geoid(geoid: str) -> Optional[str]:
    """Best-effort type from GEOID length when the id string has no type prefix."""
    g = str(geoid or "").strip()
    n = len(g)
    if n == 2:
        return "state"
    if n == 5:
        return "county"
    if n == 7:
        return "municipality"
    if n == 10:
        return "township"
    return None


def parse_jurisdiction_id(
    jurisdiction_id: str,
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Parse ``jurisdiction_id`` → ``(jurisdiction_type, geoid, place_slug)``.

    Supports canonical ``slug_geoid``, legacy ``{type}_{geoid}``, and ``c-USPS-geoid`` forms.
    """
    jid = (jurisdiction_id or "").strip()
    if not jid:
        return None, None, None
    if len(jid) == 2 and jid.isalpha():
        return "state", None, jid.lower()

    m = _TYPED_JURISDICTION_ID_RE.match(jid)
    if m:
        jt = m.group("jtype").lower()
        geoid = m.group("geoid").strip()
        slug = place_slug_for_jurisdiction_id(geoid) if jt == "state" else None
        return jt, geoid, slug

    m = _PREFIXED_USPS_GEOID_RE.match(jid)
    if m:
        geoid = m.group("geoid").strip()
        prefix = jid[0].lower()
        jt = {"c": "county", "m": "municipality", "s": "school_district", "z": "zcta"}.get(prefix)
        return jt, geoid, None

    m = _SLUG_GEOID_RE.match(jid)
    if m:
        geoid = m.group("geoid").strip()
        slug = m.group("slug").lower()
        return infer_jurisdiction_type_from_geoid(geoid), geoid, slug

    return None, None, None


def builtin_seed_urls_for_jurisdiction(
    jurisdiction_id: str,
    builtin_map: dict[str, tuple[str, ...]],
) -> tuple[str, ...]:
    """Resolve built-in seed URLs by exact id or shared GEOID (legacy ``county_*`` vs ``slug_geoid``)."""
    jid = (jurisdiction_id or "").strip()
    if jid in builtin_map:
        return builtin_map[jid]
    _, geoid, _ = parse_jurisdiction_id(jid)
    if not geoid:
        return ()
    for key, urls in builtin_map.items():
        _, key_geoid, _ = parse_jurisdiction_id(key)
        if key_geoid and key_geoid == geoid:
            return urls
    return ()


_BRONZE_GEOID_TABLE: dict[str, tuple[str, str]] = {
    "county": ("bronze.bronze_jurisdictions_counties", "5"),
    "municipality": ("bronze.bronze_jurisdictions_municipalities", "7"),
    "school_district": ("bronze.bronze_jurisdictions_school_districts", "7"),
    "township": ("bronze.bronze_jurisdictions_townships", "10"),
}


_BRONZE_CACHE_MAX_ENTRIES = 8192
_bronze_cache_lock = threading.Lock()
_bronze_cache: OrderedDict[tuple[str, str], str] = OrderedDict()


def _normalize_pg_url(url: str) -> str:
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql://" + cleaned[len("postgres://") :]
    return cleaned


def _resolve_bronze_database_url(database_url: Optional[str]) -> str:
    if database_url and database_url.strip():
        return _normalize_pg_url(database_url)
    for var in (
        "OPEN_NAVIGATOR_DATABASE_URL",
        "NEON_DATABASE_URL_DEV",
        "NEON_DATABASE_URL",
        "DATABASE_URL",
    ):
        val = (os.getenv(var) or "").strip()
        if val:
            return _normalize_pg_url(val)
    return ""


def _lookup_canonical_jurisdiction_id_from_bronze_with_status(
    geoid: str,
    jurisdiction_type: str,
    database_url: Optional[str],
) -> tuple[str, bool]:
    """Return ``(jurisdiction_id, cacheable)`` so transient failures do not poison cache."""
    raw = str(geoid or "").strip().replace("-", "")
    if not raw or not raw.isdigit():
        return "", True
    jt = (jurisdiction_type or "").lower()
    if jt in ("city", "town", "village", "borough", "place"):
        jt = "municipality"
    if jt == "school":
        jt = "school_district"
    spec = _BRONZE_GEOID_TABLE.get(jt)
    if not spec:
        return "", True
    table, width = spec
    padded = raw.zfill(int(width))
    url = _resolve_bronze_database_url(database_url)
    if not url:
        return "", False
    try:
        import psycopg2
    except ImportError:
        return "", False
    conn = None
    try:
        conn = psycopg2.connect(url)
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT jurisdiction_id FROM {table} WHERE geoid IN (%s, %s) LIMIT 1",
                (padded, raw),
            )
            row = cur.fetchone()
            return (str(row[0]).strip() if row and row[0] else ""), True
    except Exception:
        return "", False
    finally:
        if conn is not None:
            conn.close()


def _lookup_canonical_jurisdiction_id_from_bronze_uncached(
    geoid: str,
    jurisdiction_type: str,
    database_url: Optional[str],
) -> str:
    """Resolve ``{slug}_{geoid}`` from bronze when only GEOID + type are known."""
    value, _cacheable = _lookup_canonical_jurisdiction_id_from_bronze_with_status(
        geoid, jurisdiction_type, database_url
    )
    return value


def clear_bronze_jurisdiction_cache() -> None:
    """Clear the bounded in-memory bronze jurisdiction ID lookup cache."""
    with _bronze_cache_lock:
        _bronze_cache.clear()


def _lookup_canonical_jurisdiction_id_from_bronze_cached(
    geoid: str,
    jurisdiction_type: str,
) -> str:
    key = (geoid, jurisdiction_type)
    with _bronze_cache_lock:
        if key in _bronze_cache:
            _bronze_cache.move_to_end(key)
            return _bronze_cache[key]

    value, cacheable = _lookup_canonical_jurisdiction_id_from_bronze_with_status(
        geoid, jurisdiction_type, None
    )
    if cacheable:
        with _bronze_cache_lock:
            _bronze_cache[key] = value
            _bronze_cache.move_to_end(key)
            while len(_bronze_cache) > _BRONZE_CACHE_MAX_ENTRIES:
                _bronze_cache.popitem(last=False)
    return value


_lookup_canonical_jurisdiction_id_from_bronze_cached.cache_clear = clear_bronze_jurisdiction_cache  # type: ignore[attr-defined]


def lookup_canonical_jurisdiction_id_from_bronze(
    geoid: str,
    jurisdiction_type: str,
    *,
    database_url: Optional[str] = None,
) -> str:
    if database_url:
        return _lookup_canonical_jurisdiction_id_from_bronze_uncached(
            geoid, jurisdiction_type, database_url
        )
    return _lookup_canonical_jurisdiction_id_from_bronze_cached(geoid, jurisdiction_type)


def jurisdiction_pk_from_geoid(
    geoid: Optional[str],
    jtype: Optional[str],
    *,
    name: Optional[str] = None,
    database_url: Optional[str] = None,
) -> str:
    """
    Primary key matching bronze / ``int_jurisdictions.jurisdiction_id``.

    Prefers ``{slug}_{geoid}`` from place ``name`` or a bronze GEOID lookup. Legacy
    ``{type}_{geoid}`` is only returned when neither is available (no DB / unknown GEOID).
    """
    raw = str(geoid or "").strip().replace("-", "")
    if not raw or not raw.isdigit():
        return ""
    jt = (jtype or "city").lower()
    if jt in ("city", "town", "village", "borough", "place"):
        jt = "municipality"
    if jt == "school":
        jt = "school_district"

    if name and jt in ("county", "municipality", "school_district", "township"):
        padded = raw
        if jt == "county":
            padded = raw.zfill(5)
        elif jt in ("municipality", "school_district"):
            padded = raw.zfill(7)
        elif jt == "township":
            padded = raw.zfill(10)
        return jurisdiction_id_from_name_geoid(name, padded, jurisdiction_type=jt)

    canonical = lookup_canonical_jurisdiction_id_from_bronze(
        raw, jt, database_url=database_url
    )
    if canonical:
        return canonical

    if jt == "state":
        return f"state_{raw.zfill(2)}"
    if jt == "county":
        return f"county_{raw.zfill(5)}"
    if jt in ("school_district", "school"):
        return f"school_district_{raw.zfill(7)}"
    if jt == "township":
        return f"township_{raw.zfill(10)}"
    return f"municipality_{raw.zfill(7)}"


def resolve_canonical_jurisdiction_id(
    jurisdiction_id: str,
    *,
    name: Optional[str] = None,
    jurisdiction_type: Optional[str] = None,
) -> str:
    """Map legacy typed / prefixed ids to canonical ``slug_geoid`` when ``name`` is known."""
    jid = (jurisdiction_id or "").strip()
    if not jid:
        return jid
    if _SLUG_GEOID_RE.match(jid) and not _TYPED_JURISDICTION_ID_RE.match(jid):
        return jid
    jt, geoid, _slug = parse_jurisdiction_id(jid)
    if not geoid:
        return jid
    if name and jt in ("county", "municipality", "school_district", "township"):
        return jurisdiction_id_from_name_geoid(name, geoid, jurisdiction_type=jt)
    if name and jt is None and infer_jurisdiction_type_from_geoid(geoid):
        return jurisdiction_id_from_name_geoid(
            name, geoid, jurisdiction_type=infer_jurisdiction_type_from_geoid(geoid)
        )
    return jid


def ensure_canonical_jurisdiction_id(
    jurisdiction_id: str,
    *,
    jurisdiction_type: Optional[str] = None,
    name: Optional[str] = None,
    database_url: Optional[str] = None,
) -> str:
    """
    Return ``{slug}_{geoid}`` for pilot / bronze writes.

    Resolves legacy ``municipality_{geoid}`` via place ``name`` or bronze GEOID lookup.
    Already-canonical ids pass through unchanged.
    """
    jid = (jurisdiction_id or "").strip()
    if not jid:
        return jid
    if _SLUG_GEOID_RE.match(jid) and not _TYPED_JURISDICTION_ID_RE.match(jid):
        return jid
    jt, geoid, _ = parse_jurisdiction_id(jid)
    jtype = (jurisdiction_type or jt or infer_jurisdiction_type_from_geoid(geoid or "") or "").lower()
    if jtype in ("city", "town", "village", "borough", "place"):
        jtype = "municipality"
    if geoid and jtype:
        pk = jurisdiction_pk_from_geoid(geoid, jtype, name=name, database_url=database_url)
        if pk and not _TYPED_JURISDICTION_ID_RE.match(pk):
            return pk
        if pk:
            return pk
    return resolve_canonical_jurisdiction_id(
        jid, name=name, jurisdiction_type=jurisdiction_type or jtype or None
    )
