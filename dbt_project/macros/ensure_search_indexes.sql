{% macro ensure_search_indexes() %}
{#-
    Rebuild-proof the /search performance indexes.

    Each search-serving mart declares its indexes in its model's dbt `indexes`
    config (#938), built on <model>__dbt_tmp before the swap. They used to be
    named post_hook indexes, which a rebuild skipped on alternate builds (the old
    table still owned the name) and then dropped with the backup. When an index is
    missing anyway the
    index silently vanishes and the matching /search text leg degrades to a full
    sequential scan: ~18s for org name FTS over mdm_organization (~4.1M rows), ~19s
    for the un-indexed ILIKE over public.grant (~6.7M rows). Concurrently fanned
    out, one such leg drags the whole homepage /search past the frontend's 20s
    fetch-abort so NO category renders.

    This executes its work via run_query (NOT by rendering DDL as hook text), so it
    behaves identically whether fired from on-run-end after every `dbt run` or
    invoked directly as the self-heal runbook:

        dbt run-operation ensure_search_indexes

    CREATE INDEX IF NOT EXISTS is a cheap catalog check when the index already
    exists and only builds (non-CONCURRENTLY, matching the recreate runbook) when it
    is actually missing — steady-state runs pay almost nothing while a post-rebuild
    gap self-heals. Each table is guarded by to_regclass so a partial run / fresh
    warehouse that lacks a table is skipped, not errored.

    See api/routes/search_postgres.py (search_organizations_pg / search_grants_pg /
    search_persons_pg) and the *_index_drops notes.

    An entry may carry `match`: a fragment of pg_get_indexdef(). Any index on the table whose
    definition contains it counts as present, whatever its name (valid, non-partial indexes only). Models that declare the
    index in their dbt `indexes` config (built before the swap, under a generated name; see
    swap_guard and non-blocking-table-rebuilds.md, #935) use this, so the backstop doesn't
    build a duplicate beside it.
-#}
{%- if not execute -%}{{ return('') }}{%- endif -%}

{#- Search-serving base tables live in `gold` (the full warehouse); the public
    API reads views over them. Indexes belong on the gold base tables — a view
    can't carry its own index, and the planner uses the base table's indexes
    through the pass-through view. -#}
{%- set indexes = [
    {'rel': 'gold.mdm_organization',  'name': 'mdm_organization_org_name_fts_idx',  'def': "using gin (to_tsvector('english', org_name))", 'match': "USING gin (to_tsvector('english'::regconfig, org_name))"},
    {'rel': 'gold.mdm_organization',  'name': 'mdm_organization_org_name_norm_idx', 'def': '(org_name_norm)', 'match': 'USING btree (org_name_norm)'},
    {'rel': 'gold.mdm_organization',  'name': 'mdm_organization_state_code_idx',     'def': '(state_code)', 'match': 'USING btree (state_code)'},
    {'rel': 'gold.mdm_person',        'name': 'mdm_person_full_name_trgm_idx',       'def': 'using gin (full_name gin_trgm_ops)', 'match': 'USING gin (full_name gin_trgm_ops)'},
    {'rel': 'gold.contact_official',  'name': 'contact_official_full_name_trgm_idx', 'def': 'using gin (full_name gin_trgm_ops)', 'match': 'USING gin (full_name gin_trgm_ops)'},
    {'rel': 'gold.contact_official',  'name': 'contact_official_title_trgm_idx',     'def': 'using gin (title gin_trgm_ops)', 'match': 'USING gin (title gin_trgm_ops)'},
    {'rel': 'gold."grant"',           'name': 'grant_grantor_name_trgm_idx',         'def': 'using gin (grantor_name gin_trgm_ops)', 'match': 'USING gin (grantor_name gin_trgm_ops)'},
    {'rel': 'gold."grant"',           'name': 'grant_grantee_name_trgm_idx',         'def': 'using gin (grantee_name gin_trgm_ops)', 'match': 'USING gin (grantee_name gin_trgm_ops)'},
    {'rel': 'gold."grant"',           'name': 'grant_purpose_trgm_idx',              'def': 'using gin (purpose gin_trgm_ops)', 'match': 'USING gin (purpose gin_trgm_ops)'},
    {'rel': 'gold.jurisdictions',     'name': 'jurisdictions_search_fts_idx',        'def': "using gin (to_tsvector('english', coalesce(search_text, display_name)))", 'match': "USING gin (to_tsvector('english'::regconfig, COALESCE(search_text, (display_name)::text)))"},
    {'rel': 'gold.topic_transcript_link',       'name': 'topic_transcript_link_topic_date_desc_idx', 'def': '(topic_id, event_date desc nulls last, video_id)', 'match': 'USING btree (topic_id, event_date DESC NULLS LAST, video_id)'},
    {'rel': 'gold.data_center_meeting_mention', 'name': 'dc_meeting_mention_video_id_idx',           'def': '(video_id)', 'match': 'USING btree (video_id)'},
    {'rel': 'gold.data_center_meeting_mention', 'name': 'dc_meeting_mention_date_desc_idx',          'def': '(meeting_date desc nulls last, video_id)', 'match': 'USING btree (meeting_date DESC NULLS LAST, video_id)'},
    {'rel': 'gold.data_center_meeting_mention', 'name': 'dc_meeting_mention_evidence_fts_idx',       'def': "using gin (to_tsvector('english', evidence))", 'match': "USING gin (to_tsvector('english'::regconfig, evidence))"},
    {'rel': 'gold.event_meeting_document',      'name': 'event_meeting_document_served_fts_idx',     'def': "using gin (to_tsvector('english', coalesce(" ~ meeting_document_served_content_sql() ~ ", '') || ' ' || coalesce(meeting_title, '') || ' ' || coalesce(body_name, '')))", 'match': "data[[:space:]-]*cent(er|re)|hyperscale|server farm"}
] -%}

{%- do run_query("create extension if not exists pg_trgm") -%}

{%- set created = [] -%}
{%- set skipped = [] -%}
{%- for ix in indexes -%}
  {%- set check = run_query("select to_regclass('" ~ ix.rel ~ "') as r") -%}
  {%- if check and check.rows and check.rows[0][0] is not none -%}
    {%- if ix.match -%}
      {%- set present = run_query(
          "select 1 from pg_index i where i.indrelid = to_regclass('" ~ ix.rel ~ "') "
          ~ "and i.indisvalid and i.indpred is null "
          ~ "and position(lower('" ~ (ix.match | replace("'", "''")) ~ "') in lower(pg_get_indexdef(i.indexrelid))) > 0 limit 1") -%}
    {%- else -%}
      {%- set present = run_query("select to_regclass('gold." ~ ix.name ~ "') as r") -%}
    {%- endif -%}
    {%- if not (present and present.rows and present.rows[0][0] is not none) -%}
      {%- do created.append(ix.name) -%}
      {%- do run_query("create index if not exists " ~ ix.name ~ " on " ~ ix.rel ~ " " ~ ix.def) -%}
    {%- endif -%}
  {%- else -%}
    {%- do skipped.append(ix.name) -%}
  {%- endif -%}
{%- endfor -%}

{{ log("ensure_search_indexes: built " ~ (created | length) ~ " missing index(es): " ~ (created | join(', ') if created else 'none') ~ (" | skipped (table absent): " ~ (skipped | join(', ')) if skipped else ''), info=true) }}
{%- do return('') -%}
{% endmacro %}
