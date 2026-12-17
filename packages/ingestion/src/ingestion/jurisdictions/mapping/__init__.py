"""Jurisdiction mapping-quality analysis.

Modules:
- ``queries`` — shared SQL fragments + WHERE-clause builders (psycopg2 / asyncpg)
  for unmapped / missing-YouTube drill-downs.
- ``state_acs_quality`` — state-level ACS (population / income) tiers merged with
  per-state portal mapping rollups.
- ``state_youtube_category_rollup`` — per-state YouTube channel mapping by policy
  category for the dashboard export.
- ``youtube_channel_diagnostics`` — live YouTube channel + bronze video diagnostics
  SQL and gap-reason helpers used by the API drill-down routes.
- ``export_quality_json`` — CLI that writes the admin page's snapshot, at ``snapshot.py``'s
  path (admins only, #4146) (run: ``python -m
  ingestion.jurisdictions.mapping.export_quality_json``).
- ``publish_hf`` — CLI that exports ``public.jurisdiction_mapping_analysis`` to
  Parquet and publishes on Hugging Face (run: ``python -m
  ingestion.jurisdictions.mapping.publish_hf``).
"""
