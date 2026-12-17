"""#4351: bronze_addresses is never copied to the hosted database, even when named."""

from __future__ import annotations

from hosting.neon.sync_bronze_tables import (
    NEON_EXCLUDED_BRONZE_TABLES,
    hosted_copy_names,
)


def test_naming_bronze_addresses_does_not_copy_it() -> None:
    chosen, skipped = hosted_copy_names(
        ["bronze.bronze_addresses", "bronze_event_youtube"],
        [],
    )
    assert chosen == ["bronze_event_youtube"]
    assert skipped == ["bronze_addresses"]
    assert "bronze_addresses" in NEON_EXCLUDED_BRONZE_TABLES


def test_a_full_catalog_leaves_the_excluded_tables_out() -> None:
    catalog = ["bronze_event_youtube", "bronze_addresses", "bronze_locations"]
    chosen, skipped = hosted_copy_names(None, catalog)
    assert chosen == ["bronze_event_youtube"]
    assert skipped == []
