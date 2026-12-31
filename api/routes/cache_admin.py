"""Admin cache-version push endpoint (#3551).

The publish step (`hosting.neon.sync_public_to_neon --target lakebase`) and `hosting.warm_api`
call `POST /api/admin/cache-version` with header `X-Cache-Admin: <API_CACHE_ADMIN_SECRET>` and
JSON body `{"version": "<str>"}` so cached answers are dropped immediately after a publish
without waiting for TTL expiry or restarting the API.
"""

from __future__ import annotations

import hmac
import os
import sys
import weakref
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, Header, HTTPException
from loguru import logger
from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from core_lib.http.response_cache import ResponseCacheMiddleware

router = APIRouter()

# Registered ResponseCacheMiddleware instances (weakref so tests/rebuilds don't leak).
_middleware_refs: list[weakref.ref[ResponseCacheMiddleware]] = []


def register_response_cache_middleware(mw: ResponseCacheMiddleware) -> None:
    """Record the active ResponseCacheMiddleware instance so `/api/admin/cache-version` can update it."""
    # Prune dead refs and avoid duplicates.
    alive: list[weakref.ref[ResponseCacheMiddleware]] = []
    seen = False
    for ref in _middleware_refs:
        obj = ref()
        if obj is None:
            continue
        if obj is mw:
            seen = True
        alive.append(ref)
    if not seen:
        alive.append(weakref.ref(mw))
    _middleware_refs[:] = alive


def clear_inner_caches() -> int:
    """Clear every inner in-memory cache named in #3551; return total entries dropped."""
    dropped = 0

    def _clear_dict_attr(mod_name: str, attr: str) -> int:
        mod = sys.modules.get(mod_name)
        if mod is None:
            return 0
        obj = getattr(mod, attr, None)
        if isinstance(obj, dict):
            n = len(obj)
            obj.clear()
            return n
        return 0

    # 1. Officials index (api/privacy_redaction.py): stale-while-revalidate (#5947).
    # Keep existing by_place/by_state in place so the next request triggers a non-blocking
    # background refresh instead of stalling every caller for 5–14s while reloading 127k rows.
    pr = sys.modules.get("api.privacy_redaction")
    if pr is not None and isinstance(getattr(pr, "_cache", None), dict):
        c: dict[str, Any] = pr._cache
        dropped += len(c.get("by_place") or {}) + len(c.get("by_state") or {})
        c["at"] = 0.0
        c["ok"] = False

    # 1b. Decision home areas cache (api/home_words.py, #5947) and shared TTL cache.
    hw = sys.modules.get("api.home_words")
    if hw is not None and hasattr(hw, "clear_home_cache"):
        dropped += hw.clear_home_cache()
    tc = sys.modules.get("api.ttl_cache")
    if tc is not None and hasattr(tc, "clear_ttl_cache"):
        tc.clear_ttl_cache()

    # 2. Stories (api/seo.py)
    seo = sys.modules.get("api.seo")
    if seo is not None and isinstance(getattr(seo, "_stories_cache", None), dict):
        sc: dict[str, Any] = seo._stories_cache
        if sc.get("value") is not None:
            dropped += 1
        sc["at"] = 0.0
        sc["retry_at"] = 0.0
        sc["value"] = None

    # 3-4. Sitemap & detail meta (api/seo_detail.py)
    dropped += _clear_dict_attr("api.seo_detail", "_sitemap_cache")
    dropped += _clear_dict_attr("api.seo_detail", "_detail_cache")

    # 5. _places_cache (api/routes/topics.py)
    dropped += _clear_dict_attr("api.routes.topics", "_places_cache")

    # 6. _contest_cache (api/topic_readings.py)
    dropped += _clear_dict_attr("api.topic_readings", "_contest_cache")

    # 7. Trending (api/routes/trending.py)
    dropped += _clear_dict_attr("api.routes.trending", "_trending_cache")

    # #4139: GET /api/search answers (api/search_cache.py).
    sc = sys.modules.get("api.search_cache")
    if sc is not None:
        dropped += sc.clear_search_cache()

    # 8. ALPR (api/routes/alpr_camera_points.py)
    dropped += _clear_dict_attr("api.routes.alpr_camera_points", "_cache")

    # 9. Health centers (api/routes/health_center_points.py)
    dropped += _clear_dict_attr("api.routes.health_center_points", "_cache")

    # 9b. Deadly crashes (api/routes/deadly_crash_points.py)
    dropped += _clear_dict_attr("api.routes.deadly_crash_points", "_cache")
    # 9c. Venues and parks (api/routes/entertainment_locations.py)
    dropped += _clear_dict_attr("api.routes.entertainment_locations", "_cache")

    # 10. Bills map (api/routes/bills_neon.py)
    bills = sys.modules.get("api.routes.bills_neon")
    if bills is not None:
        dropped += _clear_dict_attr("api.routes.bills_neon", "_map_cache")
        if hasattr(bills, "_map_cache_time"):
            bills._map_cache_time = None

    # 11. Stats (api/routes/stats_neon.py, api/routes/stats.py)
    dropped += _clear_dict_attr("api.routes.stats_neon", "STATS_CACHE")
    dropped += _clear_dict_attr("api.routes.stats_neon", "_REFERENCE_COUNTS_CACHE")
    stats_mod = sys.modules.get("api.routes.stats")
    if stats_mod is not None and isinstance(getattr(stats_mod, "STATS_CACHE", None), dict):
        lock = getattr(stats_mod, "_cache_lock", None)
        if lock is not None:
            with lock:
                dropped += len(stats_mod.STATS_CACHE)
                stats_mod.STATS_CACHE.clear()
        else:
            dropped += len(stats_mod.STATS_CACHE)
            stats_mod.STATS_CACHE.clear()

    return dropped


class CacheVersionRequest(BaseModel):
    version: str = Field(..., min_length=1, description="New served data version identifier.")


class CacheVersionResponse(BaseModel):
    dropped: int
    version: str


@router.post("/admin/cache-version", response_model=CacheVersionResponse)
async def set_cache_version(
    payload: CacheVersionRequest,
    x_cache_admin: str | None = Header(default=None, alias="X-Cache-Admin"),
) -> CacheVersionResponse:
    """Update the response cache version and drop all response + inner caches (#3551)."""
    secret = os.getenv("API_CACHE_ADMIN_SECRET", "").strip()
    if not secret:
        raise HTTPException(
            status_code=503,
            detail="API_CACHE_ADMIN_SECRET is not configured",
        )
    if not x_cache_admin or not hmac.compare_digest(
        x_cache_admin.encode("utf-8"), secret.encode("utf-8")
    ):
        raise HTTPException(status_code=403, detail="Invalid X-Cache-Admin header")

    version = payload.version.strip()
    if not version:
        raise HTTPException(status_code=422, detail="version must not be blank")

    dropped = 0
    for ref in _middleware_refs:
        mw = ref()
        if mw is not None:
            dropped += mw.set_version(version)

    dropped += clear_inner_caches()
    logger.info("cache-version updated to {!r}; dropped {} total entries", version, dropped)
    return CacheVersionResponse(dropped=dropped, version=version)
