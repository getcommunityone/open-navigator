"""#3540: the response cache allowlist never catches a route that must not be cached.

The never and short lists come from a code audit of every route on 2026-12-14 (each verdict checked by a second
reader). A route is "never" when its answer depends on the visitor (free text, a looked-up place, a token, live votes)
or is private (admin, batch jobs, sign-in). It is "short" when it is public but changes before the next publish
(today's date, admin edits, tables written at runtime, errors answered as 200). The #2383 prefixes already cover some
short routes on a five-minute basis; the entries #3540 adds must cover none.

When you add a route, classify it here too: put it in NEVER_GET or SHORT_GET if it must stay out of the cache.
"""

from __future__ import annotations

import pytest

# GET routes whose answer must never be stored (2026-12-14 audit, final_verdict == "never").
NEVER_GET = (
    # /api/addresses* removed (#4351): those routes returned parcel owner names.
    "/api/governing-body",  # #244: takes the visitor's location
    "/api/governing-body/officials",  # #245: takes the visitor's location
    "/api/admin/application-links",
    "/api/admin/facebook-meetings",
    "/api/admin/facebook-meetings/download/{job_id}",
    "/api/admin/meeting-kind-reviews",
    "/api/admin/news-paste/topics",
    "/api/admin/read-review/next",
    "/api/admin/read-review/progress",
    "/api/admin/read-review/sets",
    "/api/admin/website-lookup/batches/{n}",
    "/api/admin/website-lookup/summary",
    "/api/auth/callback/{provider}",
    "/api/auth/login/{provider}",
    "/api/auth/me",
    "/api/batch-jobs",
    "/api/batch-jobs/",
    "/api/batch-jobs/cohorts",
    "/api/batch-jobs/discover-misses",
    "/api/batch-jobs/failed-videos",
    "/api/batch-jobs/failure-grid",
    "/api/batch-jobs/failure-reasons",
    "/api/batch-jobs/failures",
    "/api/batch-jobs/launch",
    "/api/batch-jobs/launch-preview",
    "/api/batch-jobs/launch/log",
    "/api/batch-jobs/sources",
    "/api/batch-jobs/spend",
    "/api/batch-jobs/stream",
    "/api/batch-jobs/{batch_id}",
    "/api/batch-jobs/{batch_id}/jurisdictions",
    "/api/chat/status",
    "/api/data-deletion/status",
    "/api/data-requests",
    "/api/jurisdiction-mapping/missing-youtube-channel",  # #4146: the whole router is for admins only
    "/api/jurisdiction-mapping/quality-snapshot",
    "/api/jurisdiction-mapping/unmapped",
    "/api/jurisdiction-mapping/youtube-channel-coverage",
    "/api/jurisdiction-mapping/youtube-channel-diagnostics",
    "/api/jurisdiction-mapping/youtube-state-rollup",
    "/api/deployments/",
    "/api/deployments/{job_id}",
    "/api/deployments/{job_id}/log",
    "/api/deployments/{job_id}/result",
    "/api/feed/config",
    "/api/feed/places",
    "/api/follows",  # #3569: the signed-in reader's own follows
    "/api/follows/notify",  # #3577: PUT only (one reader's email switch); listed so no entry ever catches it
    "/api/geocode/reverse",
    "/api/geocode/search",
    "/api/homeless-resources",
    "/api/people/claim",
    "/api/search",
    "/api/search/",
    "/api/search/suggest",
    "/api/social/following/organizations",
    "/api/social/following/status",
    "/api/social/following/tags",
    "/api/social/stats",
    "/api/spa-shell",
    "/api/stance/packs/{pack_id}/choice-results",
    "/api/stance/packs/{pack_id}/results",
    "/api/stats/search",
    "/api/unsubscribe",  # #3576: answers about one reader's signed link (a token)
    "/api/me/neighborhood",  # #4216: the block group one signed-in reader follows
    "/api/me/alerts",  # #4295: one signed-in reader's alerts on the website
    "/api/me/email-prefs",  # #3578: one signed-in reader's email settings
    "/api/me/phone",  # #3783: one signed-in reader's number for texts
    "/api/me/places",  # #2895: one signed-in reader's favorite places
    "/api/newsletter/status",  # #4251: depends on this server's email settings
)

# GET routes that are public but change before the next publish (final_verdict "cache_short" or "unverified").
SHORT_GET = (
    "/api/alpr-cameras/clusters",
    "/api/bodies/{governing_body_id}",
    "/api/browse/place-map",
    "/api/browse/summary",
    "/api/browse/top-items",
    "/api/data-centers/agenda-items",
    "/api/data-centers/application-links",
    "/api/data-centers/hearings",
    "/api/document/proxy",
    "/api/efile990/{object_id}",
    "/api/efile990/{object_id}/raw",
    "/api/follows/count",  # #3569: public, but changes with every follow (written at runtime)
    "/api/grandkid-outlook",
    "/api/jurisdictions/{jurisdiction_id}/bodies",
    "/api/lenses",
    "/api/lighthouse/report",
    "/api/locations",
    "/api/meeting/{event_meeting_id}/comparison",
    "/api/meetings",
    "/api/money-and-talk",
    "/api/money-flow",
    "/api/openpublica/meetings",
    "/api/openpublica/meetings/{meeting_id}/transcript",
    "/api/policy-question/{question_id}",
    "/api/policy-question/{question_id}/instances",
    "/api/policy-question/{question_id}/meetings",
    "/api/public-services",
    "/api/topics/yoy",
    "/api/topics/{topic_id}/decisions",
    "/api/topics/{topic_id}/default-proposition",
    "/api/topics/{topic_id}/divergence",
    "/api/topics/{topic_id}/meetings",
    "/api/topics/{topic_id}/places",
    "/api/topics/{topic_id}/state-map",
    "/api/topics/{topic_id}/states",
    "/api/topics/{topic}/ballot-measures",
    "/api/topics/{topic}/conferences",
    "/api/topics/{topic}/meetings-by-place",
    "/api/topics/{topic}/moving",
    "/api/topics/{topic}/outcomes",
    "/api/topics/{topic}/period-compare",
    "/api/topics/{topic}/timeline",
    "/api/topics/{topic}/upcoming",
    "/api/places/{jurisdiction_id}/upcoming-meetings",  # #4400: from today on, so it changes every day
    "/api/trending",
    "/api/trending/stats",
    "/api/trending/topics",
    "/sitemap-app.xml",
    "/sitemap.xml",
)

# What #3540 added to api/main.py: audit plan section 3a (prefixes) and 3b (exact paths).
ADDED_PREFIXES = (
    "/api/legislation",
    "/api/benchmark/",
    "/api/editions",
    "/api/officials/",
    "/api/local-finance",
    "/api/organizations/",
    "/api/coverage/",
    "/api/cpi/",
    "/api/funding/",
    "/api/bills",
    "/api/decision/",
    "/api/grants/",
    "/api/event-bill/",
    "/api/job-resources/",
    "/api/jurisdiction/",
    "/api/meeting/by-video/",
    "/api/meetings/bodies",
    "/api/alpr-cameras/states",
    "/api/alpr-cameras/counties",
    "/api/health/center-",
    "/api/openpublica/meetings/by-video/",
)
ADDED_EXACT = (
    "/api/policy-question/",
    "/api/stats",
    "/api/homeless-resources/shelter-points",
    "/api/homeless-resources/shelter-states",
    "/api/search/special-district-functions",
)
LIVE_VOTES = (
    "/api/stance/packs/{pack_id}/results",
    "/api/stance/packs/{pack_id}/choice-results",
)


@pytest.fixture(scope="module")
def app_and_config():
    import api.main as m

    return m.app, m.response_cache_config


def _get_paths(app) -> list[str]:
    return sorted(
        {r.path for r in app.routes if "GET" in (getattr(r, "methods", None) or ())}
    )


def test_the_added_entries_are_configured(app_and_config) -> None:
    _, config = app_and_config
    assert set(ADDED_PREFIXES) <= set(config.prefixes)
    assert set(ADDED_EXACT) <= set(config.exact)


def test_no_get_route_on_the_allowlist_is_a_never_route(app_and_config) -> None:
    app, config = app_and_config
    caught = [p for p in _get_paths(app) if config.matches(p) and p in NEVER_GET]
    assert caught == []
    # Also routes the audit saw that this build may not mount.
    assert [p for p in NEVER_GET if config.matches(p)] == []


def test_live_votes_are_never_cached(app_and_config) -> None:
    """#3538 dropped /api/stance from the prefixes; the #3540 exclude stays as a guard if it is ever added back."""
    app, config = app_and_config
    paths = _get_paths(app)
    for p in LIVE_VOTES:
        assert p in paths, p
        assert not config.matches(p), p
        assert not config.matches(p.replace("{pack_id}", "civic-basics")), p
    guarded = type(config)(prefixes=(*config.prefixes, "/api/stance"), exact=config.exact, exclude=config.exclude)
    for p in LIVE_VOTES:
        assert not guarded.matches(p.replace("{pack_id}", "civic-basics")), p
    assert guarded.matches("/api/stance/packs/civic-basics")


# What #5947 added: a route under one of these is kept for hours unless it is on the short tier or excluded.
ADDED_LONG_5947 = ("/api/reels", "/api/meeting/", "/api/jurisdictions/")
ADDED_SHORT_5947 = (
    "/api/meetings",
    "/api/meetings/next",
    "/api/meetings/topics",
    "/api/decisions",
    "/api/meetings/platform/{platform_meeting_id}",
    "/api/jurisdictions/{jurisdiction_id}/bodies",
)


def test_no_5947_entry_keeps_a_short_lived_route_for_hours(app_and_config) -> None:
    app, config = app_and_config
    assert set(ADDED_LONG_5947) <= set(config.prefixes)
    for p in (*SHORT_GET, *_get_paths(app)):
        if p in SHORT_GET and p.startswith(ADDED_LONG_5947):
            assert config.is_short(p) or not config.matches(p), p
    for p in ADDED_SHORT_5947:
        assert p in _get_paths(app) and config.matches(p) and config.is_short(p), p
    assert all(any(p.startswith(e) for p in _get_paths(app)) for e in ADDED_LONG_5947)


def _added_match(path: str) -> bool:
    return path in ADDED_EXACT or any(path.startswith(p) for p in ADDED_PREFIXES)


def test_no_added_entry_catches_a_short_lived_route(app_and_config) -> None:
    app, _ = app_and_config
    assert [p for p in SHORT_GET if _added_match(p)] == []
    assert [p for p in _get_paths(app) if _added_match(p) and p in SHORT_GET] == []


@pytest.mark.parametrize("entry", ADDED_PREFIXES + ADDED_EXACT)
def test_every_added_entry_matches_a_real_route(app_and_config, entry: str) -> None:
    app, _ = app_and_config
    paths = _get_paths(app)
    if entry in ADDED_EXACT:
        assert entry in paths, entry
    else:
        assert any(p.startswith(entry) for p in paths), entry


def test_short_ttl_and_bypass_query_params_5947(app_and_config) -> None:
    """#5947: top public lists use short TTL; reader GEOIDs and free-text q always bypass cache."""
    _, config = app_and_config
    assert config.matches("/api/reels")
    assert config.matches("/api/reels/overview")
    assert config.matches("/api/meeting/123")
    assert config.matches("/api/meeting/123/transcript")
    # What a town's bodies answer depends on today's date.
    assert config.matches("/api/jurisdictions/tuscaloosa_0177256/bodies") and config.is_short("/api/jurisdictions/tuscaloosa_0177256/bodies")
    assert config.matches("/api/jurisdictions/x/council-districts") and not config.is_short("/api/jurisdictions/x/council-districts")
    assert not config.matches("/api/meeting/123/comparison")
    assert not config.matches("/api/me/neighborhood")
    assert not config.matches("/api/my-block")
    assert not config.matches("/api/near-home")
    assert not config.matches("/api/reels/near")

    for p in ("/api/meetings", "/api/meetings/next", "/api/meetings/topics", "/api/decisions"):
        assert config.matches(p), p
        assert config.is_short(p), p

    for qs in (b"block=0112501190141000", b"block_group=011250119014", b"tract=01125011901", b"q=zoning", b"state=AL&q=water"):
        assert config.has_bypass_param(qs), qs
    # Several places are a reader's own list; one is a town's public page.
    assert config.has_bypass_param(b"place=atown_1&place=btown_2") and config.has_bypass_param(b"place=atown_1&kinds=topic&place=btown_2")
    assert not config.has_bypass_param(b"kinds=decision,topic&limit=12&offset=0&place=atown_1")
