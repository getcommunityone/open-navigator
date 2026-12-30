"""Target selection for the geocode backfill (#495). Pure SQL building; no DB, no network."""
from __future__ import annotations

import asyncio

import pytest

from ingestion.geocode import backfill_places as bp


def _sql(**kwargs) -> tuple[str, dict[str, object]]:
    kwargs.setdefault("schema", "gold")
    kwargs.setdefault("source", "all")
    return bp.build_targets_query(**kwargs)


def test_reads_gold_event_place_by_default():
    sql, _ = _sql(schema=bp.resolve_schema())
    assert "FROM gold.event_place ep" in sql
    assert "public.event_place" not in sql


def test_schema_env_and_cli_precedence(monkeypatch):
    monkeypatch.delenv("EVENT_PLACE_SCHEMA", raising=False)
    assert bp.resolve_schema() == "gold"
    monkeypatch.setenv("EVENT_PLACE_SCHEMA", "staging_copy")
    assert bp.resolve_schema() == "staging_copy"
    assert bp.resolve_schema("other") == "other"


@pytest.mark.parametrize("bad", ["gold; drop table x", "gold.event_place", "1gold", "go-ld"])
def test_rejects_non_identifier_schema(bad):
    with pytest.raises(ValueError):
        bp.resolve_schema(bad)
    with pytest.raises(ValueError):
        bp.build_targets_query(schema=bad, source="all")


@pytest.mark.parametrize("source", ["all", "census", "nominatim"])
def test_jurisdiction_wide_always_excluded(source):
    sql, _ = _sql(source=source)
    assert "ep.place_type <> 'jurisdiction_wide'" in sql


def test_census_lane_is_street_address_only():
    sql, _ = _sql(source="census")
    assert "AND ep.place_type = 'street_address'" in sql
    assert "ep.place_type <> 'street_address'" not in sql


def test_nominatim_lane_allow_lists_place_types_only():
    sql, _ = _sql(source="nominatim")
    assert "ep.place_type IN (" in sql
    assert "facility" in sql
    assert "street_address" not in sql.split("IN (")[1].split(")")[0]
    # Non-place extraction noise must not be selected (#497).
    for noise in ("year", "date", "currency", "person", "fund", "count"):
        assert f"'{noise}'" not in sql


def test_all_source_includes_street_address_and_allow_list():
    sql, _ = _sql(source="all")
    assert "ep.place_type = 'street_address'" in sql
    assert "ep.place_type IN (" in sql


def test_split_lanes_drops_non_place_types():
    from ingestion.geocode.backfill_places import GeocodeTarget, _split_lanes

    targets = [
        GeocodeTarget(
            geocode_key="a", query_text="100 Main", place_type="street_address",
            street_address="100 Main", city="X", state_code="AL",
        ),
        GeocodeTarget(
            geocode_key="b", query_text="City Hall", place_type="facility",
            street_address=None, city="X", state_code="AL",
        ),
        GeocodeTarget(
            geocode_key="c", query_text="2024", place_type="year",
            street_address=None, city="X", state_code="AL",
        ),
        GeocodeTarget(
            geocode_key="d", query_text="$1M", place_type="currency",
            street_address=None, city="X", state_code="AL",
        ),
    ]
    census, nominatim = _split_lanes(targets)
    assert [t.place_type for t in census] == ["street_address"]
    assert [t.place_type for t in nominatim] == ["facility"]


def test_unknown_source_rejected():
    with pytest.raises(ValueError):
        _sql(source="google")


def test_only_pending_and_uncached_targets():
    sql, _ = _sql()
    assert "ep.geocode_status = 'pending' OR ep.geocode_status IS NULL" in sql
    assert "NOT EXISTS" in sql and "bronze.place_geocode_cache" in sql


def test_cache_key_matches_dbt_model_expression():
    # event_place_geocoded.sql joins on this exact normalization.
    assert bp._KEY_EXPR == (
        "lower(regexp_replace(trim(coalesce(ep.normalized_address, "
        "ep.geocode_query, ep.raw_text)), '\\s+', ' ', 'g'))"
    )
    sql, _ = _sql()
    assert f"c.geocode_key = {bp._KEY_EXPR}" in sql


def test_prioritize_decisions_restricts_to_linked_places():
    plain, _ = _sql(source="nominatim")
    prio, _ = _sql(source="nominatim", prioritize_decisions=True)
    linked = "AND (jsonb_typeof(ep.linked_decision_ids) = 'array'"
    assert linked not in plain
    assert linked in prio
    # Decision-linked places sort first either way.
    assert "ORDER BY has_decision DESC, raw_key" in plain


def test_state_and_limit_are_bound_params():
    sql, params = _sql(state="al", limit=500)
    assert ":state" in sql and params["state"] == "AL"
    assert "LIMIT :limit" in sql and params["limit"] == 500
    sql, params = _sql()
    assert "LIMIT" not in sql and params == {}


def test_rows_to_targets_dedupes_on_normalized_key():
    rows = [
        {"query_text": "100 Main St,  Tuscaloosa AL", "place_type": "street_address",
         "street_address": "100 Main St", "city": "Tuscaloosa", "state_code": "AL"},
        {"query_text": "100 main st, tuscaloosa al", "place_type": "street_address",
         "street_address": None, "city": None, "state_code": None},
        {"query_text": "   ", "place_type": "other",
         "street_address": None, "city": None, "state_code": None},
    ]
    targets = bp.rows_to_targets(rows)
    assert [t.geocode_key for t in targets] == ["100 main st, tuscaloosa al"]
    assert targets[0].street_address == "100 Main St"


def test_empty_target_set_logs_and_skips_geocoders(monkeypatch):
    messages: list[str] = []
    handler = bp.logger.add(lambda m: messages.append(str(m)), level="WARNING")

    class _Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

    async def _noop(*a, **k):
        return None

    async def _no_targets(*a, **k):
        return []

    async def _boom(*a, **k):
        raise AssertionError("geocoder must not run with no targets")

    monkeypatch.setattr(bp, "prepare_cache_table", _noop)
    monkeypatch.setattr(bp, "async_session", lambda: _Session())
    monkeypatch.setattr(bp, "assert_source_table", _noop)
    monkeypatch.setattr(bp, "fetch_targets", _no_targets)
    monkeypatch.setattr(bp, "run_census", _boom)
    monkeypatch.setattr(bp, "run_nominatim", _boom)
    try:
        args = bp.build_parser().parse_args(["--source", "census"])
        asyncio.run(bp._run(args))
    finally:
        bp.logger.remove(handler)
    assert any("No geocode targets in gold.event_place" in m for m in messages)


def _nominatim_target(i: int) -> bp.GeocodeTarget:
    return bp.GeocodeTarget(
        geocode_key=f"place {i}", query_text=f"Place {i}", place_type="facility",
        street_address=None, city="Tuscaloosa", state_code="AL",
    )


def _capture_upserts(monkeypatch) -> list[dict[str, object]]:
    written: list[dict[str, object]] = []

    class _Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

    async def _upsert(_session, params):
        written.extend(params)

    monkeypatch.setattr(bp, "async_session", lambda: _Session())
    monkeypatch.setattr(bp, "_upsert_results", _upsert)
    return written


def test_nominatim_transport_errors_are_not_cached_and_stop_the_run(monkeypatch):
    written = _capture_upserts(monkeypatch)
    calls: list[str] = []

    def _fail(query, **kwargs):
        assert kwargs.get("raise_on_error") is True
        calls.append(query)
        raise OSError("HTTP Error 503")

    monkeypatch.setattr(bp, "_nominatim_geocode", _fail)
    targets = [_nominatim_target(i) for i in range(20)]
    ok, _ = asyncio.run(
        bp.run_nominatim(targets, delay_s=0, max_consecutive_errors=3)
    )
    assert ok == 0
    assert len(calls) == 3  # stopped instead of hammering a failing service
    assert written == []  # a 503 is never recorded as not_found


def test_nominatim_real_miss_is_cached_as_not_found(monkeypatch):
    written = _capture_upserts(monkeypatch)
    hits = {"Place 0": {"latitude": 33.2, "longitude": -87.5}}
    monkeypatch.setattr(
        bp, "_nominatim_geocode", lambda q, **k: hits.get(q)
    )
    ok, processed = asyncio.run(
        bp.run_nominatim([_nominatim_target(0), _nominatim_target(1)], delay_s=0)
    )
    assert (ok, processed) == (1, 2)
    by_key = {w["geocode_key"]: w for w in written}
    assert by_key["place 0"]["geocode_status"] == "ok"
    assert by_key["place 0"]["block_geoid"] is None
    assert by_key["place 1"]["geocode_status"] == "not_found"
    assert by_key["place 1"]["latitude"] is None  # no guessed centroid


def test_nominatim_with_block_lookup_populates_block_and_survives_lookup_error(monkeypatch):
    written = _capture_upserts(monkeypatch)
    hits = {
        "Place 0": {"latitude": 33.2, "longitude": -87.5},
        "Place 1": {"latitude": 33.3, "longitude": -87.6},
    }
    monkeypatch.setattr(bp, "_nominatim_geocode", lambda q, **k: hits.get(q))

    def _lookup(lat: float, lon: float) -> str | None:
        if lat == 33.2:
            return "011250101001002"
        raise OSError("census hiccup")

    ok, processed = asyncio.run(
        bp.run_nominatim(
            [_nominatim_target(0), _nominatim_target(1)],
            delay_s=0,
            block_lookup=_lookup,
        )
    )
    assert (ok, processed) == (2, 2)
    by_key = {w["geocode_key"]: w for w in written}
    assert by_key["place 0"]["block_geoid"] == "011250101001002"
    # A transient Census block lookup error keeps the valid Nominatim lat/lon.
    assert by_key["place 1"]["geocode_status"] == "ok"
    assert by_key["place 1"]["latitude"] == 33.3
    assert by_key["place 1"]["block_geoid"] is None


def test_run_census_requests_geographies_and_stores_block_geoid(monkeypatch):
    from ingestion.geocode.census_batch import CensusGeocodeResult

    written = _capture_upserts(monkeypatch)
    seen_flags: list[bool] = []

    class _FakeGeocoder:
        def __init__(self, *, include_geographies: bool = False, **_k):
            seen_flags.append(include_geographies)

        def geocode_batch(self, addresses):
            return [
                CensusGeocodeResult(
                    record_id=addresses[0].record_id,
                    matched=True,
                    latitude=33.2,
                    longitude=-87.5,
                    matched_address="100 MAIN ST",
                    block_geoid="011250101001002",
                )
            ]

    monkeypatch.setattr(bp, "CensusBatchGeocoder", _FakeGeocoder)
    target = bp.GeocodeTarget(
        geocode_key="100 main st, tuscaloosa, al",
        query_text="100 Main St, Tuscaloosa, AL",
        place_type="street_address",
        street_address="100 Main St",
        city="Tuscaloosa",
        state_code="AL",
    )
    ok, processed = asyncio.run(bp.run_census([target]))
    assert (ok, processed) == (1, 1)
    assert seen_flags == [True]
    assert written[0]["block_geoid"] == "011250101001002"


def test_build_block_backfill_query_and_backfill_blocks(monkeypatch):
    sql, params = bp.build_block_backfill_query(limit=25)
    assert "geocode_status = 'ok'" in sql and "block_geoid IS NULL" in sql
    assert params == {"limit": 25}

    updates: list[dict[str, object]] = []

    class _Result:
        def mappings(self):
            return [
                {"geocode_key": "k1", "latitude": 33.2, "longitude": -87.5},
                {"geocode_key": "k2", "latitude": 33.3, "longitude": -87.6},
            ]

    class _Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def execute(self, stmt, params=None):
            if stmt is bp._UPDATE_BLOCK_SQL:
                updates.extend(params)
                return None
            return _Result()

    monkeypatch.setattr(bp, "async_session", lambda: _Session())
    ok, processed = asyncio.run(
        bp.backfill_blocks(
            limit=10,
            block_lookup=lambda lat, _lon: "011250101001002" if lat == 33.2 else None,
        )
    )
    assert (ok, processed) == (1, 2)
    assert updates == [{"geocode_key": "k1", "block_geoid": "011250101001002"}]


@pytest.mark.parametrize("lane", ["nominatim", "block lookup", "block backfill"])
def test_a_failed_lookup_never_logs_the_address(monkeypatch, lane):
    # #5560: the query, the cache key and the error's URL can each hold a home address. This one is made up.
    target = bp.GeocodeTarget("12 oak street, mobile, al", "12 Oak Street, Mobile, AL", "street_address", "12 Oak Street", "Mobile", "AL")

    class _Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def execute(self, _stmt, _params=None):
            return self

        def mappings(self):
            return [{"geocode_key": target.geocode_key, "latitude": 30.123456, "longitude": -88.123456}]

    def _fail(*_args, **_kwargs):
        raise OSError("https://example.org/?q=12+Oak+Street&lat=30.123456")

    monkeypatch.setattr(bp, "async_session", lambda: _Session())
    monkeypatch.setattr(bp, "_nominatim_geocode", _fail if lane == "nominatim" else lambda *_a, **_k: {"latitude": 30.123456, "longitude": -88.123456})
    messages: list[str] = []
    handler = bp.logger.add(messages.append, level="DEBUG")
    try:
        if lane == "block backfill":
            asyncio.run(bp.backfill_blocks(limit=1, block_lookup=_fail))
        else:
            asyncio.run(bp.run_nominatim([target], delay_s=0, block_lookup=_fail))
    finally:
        bp.logger.remove(handler)
    text = " ".join(messages)
    assert "1 of 1: OSError" in text or "without block: OSError" in text
    assert "oak" not in text.lower() and "30.123456" not in text
