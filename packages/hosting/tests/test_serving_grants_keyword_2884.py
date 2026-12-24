"""/api/funding/grants reads grant_opportunity and the grants_workforce_keyword seed: both are mirrored (#2884)."""

import re
from pathlib import Path

from hosting.neon import sync_public_to_neon as sync

ROOT = Path(__file__).resolve().parents[3]


def test_funding_grants_tables_are_served_on_every_target():
    for target in ("neon", "lakebase"):
        served = sync.serving_set(target)
        assert {"grant_opportunity", "grants_workforce_keyword"} <= served, target


def test_every_relation_the_route_reads_is_served():
    sql = (ROOT / "api/routes/funding_grants.py").read_text()
    # Relations after FROM / JOIN, less CTE names and set-returning functions.
    read = set(re.findall(r"\b(?:FROM|JOIN)\s+([a-z_]+)", sql)) - {"hit", "kw", "unnest"}
    assert read == {
        "grant_opportunity", "grants_workforce_keyword", "funder_topic_state", "foundation_application_info",
        "business_program",
    }, read
    assert read <= sync.CIVIC_SERVING, read - sync.CIVIC_SERVING
