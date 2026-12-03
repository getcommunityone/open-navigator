"""
HuggingFace Datasets Search API Integration

Fast server-side text search using HuggingFace's indexed datasets.
Falls back to DuckDB if dataset not indexed or search unavailable.
"""
from __future__ import annotations

from collections import OrderedDict
import os
import re
import threading
import time
from typing import Any, Dict, List, Optional

import httpx
from loguru import logger

HF_SEARCH_API = "https://datasets-server.huggingface.co/search"
HF_IS_VALID_API = "https://datasets-server.huggingface.co/is-valid"
HF_ORGANIZATION = os.getenv("HF_ORGANIZATION", "CommunityOne")
REQUEST_TIMEOUT = 5.0  # seconds

_MIN_LIMIT = 1
_MAX_LIMIT = 100
_STATE_CODE_RE = re.compile(r"^[A-Za-z]{2}$")
_VALID_JURISDICTION_TYPES = frozenset(
    {"cities", "counties", "townships", "school_districts"}
)

_INDEXED_CACHE_TTL_S = 300.0
_INDEXED_CACHE_MAX_ENTRIES = 256
_SEARCH_CACHE_TTL_S = 60.0
_SEARCH_CACHE_MAX_ENTRIES = 256

_client_lock = threading.Lock()
_http_client: httpx.Client | None = None

_cache_lock = threading.Lock()
_indexed_cache: OrderedDict[str, tuple[float, bool]] = OrderedDict()
_search_cache: OrderedDict[tuple[str, str, str, str, int], tuple[float, list[dict[str, Any]]]] = OrderedDict()


def _get_http_client() -> httpx.Client:
    """Return a shared, pooled synchronous HTTP client for HuggingFace API calls."""
    global _http_client
    with _client_lock:
        if _http_client is None or _http_client.is_closed:
            _http_client = httpx.Client(
                timeout=REQUEST_TIMEOUT,
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            )
        return _http_client


def close_http_client() -> None:
    """Close the shared HTTP client if open."""
    global _http_client
    with _client_lock:
        if _http_client is not None and not _http_client.is_closed:
            _http_client.close()
        _http_client = None


def clear_caches() -> None:
    """Clear in-memory index and search TTL caches."""
    with _cache_lock:
        _indexed_cache.clear()
        _search_cache.clear()


def _validate_limit(limit: int) -> int:
    if isinstance(limit, bool) or not isinstance(limit, int) or not (_MIN_LIMIT <= limit <= _MAX_LIMIT):
        raise ValueError(f"limit must be an integer between {_MIN_LIMIT} and {_MAX_LIMIT}")
    return limit


def _validate_state_code(state: str) -> str:
    cleaned = state.strip()
    if not _STATE_CODE_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid 2-letter state code: {state!r}")
    return cleaned.lower()


def _cache_get(cache: OrderedDict, key: Any, ttl_s: float) -> Any:
    now = time.monotonic()
    with _cache_lock:
        entry = cache.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if now >= expires_at:
            del cache[key]
            return None
        cache.move_to_end(key)
        return value


def _cache_set(cache: OrderedDict, key: Any, value: Any, ttl_s: float, max_entries: int) -> None:
    expires_at = time.monotonic() + ttl_s
    with _cache_lock:
        cache[key] = (expires_at, value)
        cache.move_to_end(key)
        while len(cache) > max_entries:
            cache.popitem(last=False)


def is_dataset_indexed(dataset_name: str) -> bool:
    """
    Check if a dataset is indexed and searchable.

    Args:
        dataset_name: Full repo ID (e.g., 'CommunityOne/states-ma-contacts-local-officials')

    Returns:
        True if dataset supports search, False otherwise
    """
    cached = _cache_get(_indexed_cache, dataset_name, _INDEXED_CACHE_TTL_S)
    if cached is not None:
        return cached

    try:
        response = _get_http_client().get(
            HF_IS_VALID_API,
            params={"dataset": dataset_name},
        )
        if response.status_code == 200:
            data = response.json()
            is_indexed = bool(data.get("search", False))
            _cache_set(
                _indexed_cache,
                dataset_name,
                is_indexed,
                _INDEXED_CACHE_TTL_S,
                _INDEXED_CACHE_MAX_ENTRIES,
            )
            return is_indexed
    except Exception as e:
        logger.debug(f"Could not check if {dataset_name} is indexed: {e}")

    return False


def search_hf_dataset(
    dataset_name: str,
    query: str,
    config: str = "default",
    split: str = "train",
    limit: int = 100,
) -> Optional[List[Dict[str, Any]]]:
    """
    Search a HuggingFace dataset using server-side indexed search.

    Args:
        dataset_name: Full repo ID (e.g., 'CommunityOne/states-ma-contacts')
        query: Search text (searches across all string columns)
        config: Dataset configuration name
        split: Dataset split to search
        limit: Maximum results to return (1..100)

    Returns:
        List of matching rows, or None if search unavailable
    """
    validated_limit = _validate_limit(limit)
    cache_key = (dataset_name, query, config, split, validated_limit)
    cached = _cache_get(_search_cache, cache_key, _SEARCH_CACHE_TTL_S)
    if cached is not None:
        return [dict(row) for row in cached]

    try:
        response = _get_http_client().get(
            HF_SEARCH_API,
            params={
                "dataset": dataset_name,
                "config": config,
                "split": split,
                "query": query,
                "offset": 0,
                "length": validated_limit,
            },
        )

        if response.status_code == 200:
            data = response.json()

            if "error" in data:
                logger.debug(f"HF Search API error for {dataset_name}: {data['error']}")
                return None

            rows = data.get("rows", [])
            logger.info(f"HF Search API: Found {len(rows)} results for '{query}' in {dataset_name}")

            results = [dict(row.get("row", {})) for row in rows]
            _cache_set(
                _search_cache,
                cache_key,
                [dict(r) for r in results],
                _SEARCH_CACHE_TTL_S,
                _SEARCH_CACHE_MAX_ENTRIES,
            )
            return results

        elif response.status_code == 404:
            logger.debug(f"Dataset {dataset_name} not found on HuggingFace")
            return None

        else:
            logger.debug(f"HF Search API returned status {response.status_code}")
            return None

    except httpx.TimeoutException:
        logger.debug(f"HF Search API timeout for {dataset_name}")
        return None

    except Exception as e:
        logger.debug(f"HF Search API error: {e}")
        return None


def search_contacts_hf(query: str, state: Optional[str] = None, limit: int = 10) -> Optional[List[Dict[str, Any]]]:
    """
    Search contacts (local officials + nonprofit officers) using HF Search API.

    Args:
        query: Search text (name, title, jurisdiction, etc.)
        state: 2-letter state code (e.g., 'MA')
        limit: Maximum results (1..100)

    Returns:
        List of contact dicts, or None if search unavailable
    """
    validated_limit = _validate_limit(limit)
    state_code = _validate_state_code(state) if state is not None else None
    results: List[Dict[str, Any]] = []

    if state_code:
        dataset = f"{HF_ORGANIZATION}/states-{state_code}-contacts-local-officials"
        local_results = search_hf_dataset(dataset, query, limit=validated_limit)
        if local_results:
            for row in local_results:
                results.append({**row, "source": "local_officials"})

    if state_code and len(results) < validated_limit:
        dataset = f"{HF_ORGANIZATION}/states-{state_code}-contacts-nonprofit-officers"
        nonprofit_results = search_hf_dataset(dataset, query, limit=validated_limit - len(results))
        if nonprofit_results:
            for row in nonprofit_results:
                results.append({**row, "source": "nonprofit_officers"})

    return results if results else None


def search_organizations_hf(query: str, state: Optional[str] = None, limit: int = 10) -> Optional[List[Dict[str, Any]]]:
    """
    Search nonprofit organizations using HF Search API.

    Args:
        query: Search text (organization name, EIN, etc.)
        state: 2-letter state code
        limit: Maximum results (1..100)

    Returns:
        List of organization dicts, or None if search unavailable
    """
    validated_limit = _validate_limit(limit)
    if state is not None:
        state_code = _validate_state_code(state)
        dataset = f"{HF_ORGANIZATION}/states-{state_code}-nonprofits-organizations"
    else:
        dataset = f"{HF_ORGANIZATION}/national-nonprofits-organizations"

    return search_hf_dataset(dataset, query, limit=validated_limit)


def search_jurisdictions_hf(query: str, jurisdiction_type: Optional[str] = None, limit: int = 10) -> Optional[List[Dict[str, Any]]]:
    """
    Search jurisdictions (cities, counties, townships, school districts) using HF Search API.

    Args:
        query: Search text (city name, county name, etc.)
        jurisdiction_type: 'cities', 'counties', 'townships', 'school_districts'
        limit: Maximum results (1..100)

    Returns:
        List of jurisdiction dicts, or None if search unavailable
    """
    validated_limit = _validate_limit(limit)
    if jurisdiction_type is not None:
        if jurisdiction_type not in _VALID_JURISDICTION_TYPES:
            raise ValueError(f"Invalid jurisdiction_type: {jurisdiction_type!r}")
        dataset = f"{HF_ORGANIZATION}/reference-jurisdictions-{jurisdiction_type.replace('_', '-')}"
    else:
        dataset = f"{HF_ORGANIZATION}/reference-jurisdictions-cities"

    return search_hf_dataset(dataset, query, limit=validated_limit)
