{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key=['topic_id', 'bill_uid'],
        on_schema_change='append_new_columns',
        indexes=[
            {'columns': ['topic_id'], 'type': 'btree'},
            {'columns': ['bill_uid'], 'type': 'btree'}
        ],
        pre_hook=[
            "{{ topic_bill_match_scan_table() }}",
            "set local jit = off",
            "set local work_mem = '128MB'",
            "set local enable_mergejoin = off",
            "set local statement_timeout = '2h'"
        ],
        post_hook=["{{ topic_bill_match_sync() }}"],
        tags=['intermediate', 'legislation', 'topic', 'incremental']
    )
}}
{#- #2698: incremental keyword + scope match over state bills, following the #2510/#2660 pattern from
    int_transcript_keyword_topic. --vars '{full_run: true}' rescans everything without a table swap. -#}
{%- set full_scan = (not is_incremental()) or var('full_run', false) -%}
{%- set scanned_through = "'1900-01-01'::timestamp" -%}
{%- if execute and not full_scan -%}
  {%- set hw = run_query("select coalesce(max(bill_updated_at), '1900-01-01'::timestamp)::text from " ~ this) -%}
  {%- set scanned_through = "'" ~ hw.columns[0].values()[0] ~ "'::timestamp" -%}
{%- endif -%}
{%- set changed_topics -%}
array(
    select h.topic_id
    from {{ ref('int_topic_bill_match_hash') }} h
    where not exists (
        select 1 from {{ this.schema }}.int_topic_bill_match_scan l
        where l.topic_id = h.topic_id and l.topic_match_hash = h.topic_match_hash
    )
      and not exists (
        select 1 from {{ this }} t
        where t.topic_id = h.topic_id and t.topic_match_hash = h.topic_match_hash
    )
)
{%- endset -%}

/*
    int_topic_bill_match (#2698) — incremental keyword + scope match of state bills (gold.bills +
    stg_openstates__bill_abstract) against curated_topics + topic_legislation_scope.

    GRAIN: one row per (topic_id, bill_uid).
    Incremental runs scan only:
      - Leg 1: bills whose dbt_loaded_at::timestamp > scanned_through, against all topics; and
      - Leg 2: all state bills against topics whose topic_match_hash changed (int_topic_bill_match_hash).
    topic_bill_match_sync() then removes deleted bills, stale topic hashes, and stale matches on re-loaded bills,
    and updates int_topic_bill_match_scan.
*/

with

topics as (
    select
        t.topic_id::integer as topic_id,
        t.query_id::text    as topic_query_id,
        h.topic_match_hash  as topic_match_hash,
        lower(trim(k))      as keyword
    from {{ ref('curated_topics') }} t
    join {{ ref('int_topic_bill_match_hash') }} h on h.topic_id = t.topic_id::integer
    cross join lateral regexp_split_to_table(t.keywords, '\|') k
    left join {{ ref('topic_legislation_scope') }} sc on sc.topic_query_id = t.query_id
    where trim(k) <> ''
      and lower(trim(k)) not in (
            select lower(trim(d))
            from regexp_split_to_table(coalesce(sc.drop_keywords, ''), '\|') d
      )
),

escaped as materialized (
    select
        topic_id,
        topic_query_id,
        topic_match_hash,
        keyword,
        regexp_replace(keyword, '([.^$*+?()\[\]{}|\\-])', '\\\1', 'g') as kw_re,
        (
            select array_agg(tok)
            from unnest(regexp_split_to_array(keyword, '[^a-z0-9]+')) tok
            where tok <> ''
        ) as toks
    from topics
),

-- #4724: exact-superset anchor-token hash join replaces the 16KB all_regex + full-scan
-- topic_regex nested loop (which ran >41m without finishing on 1.557M bills).
-- Every match of \m(kw)(s|es)?\M contains kw's longest alphanumeric token (plus optional
-- 's'/'es' when that token is the last token of kw). strpos() rejects non-matches in C
-- before the single-keyword regex confirms word boundaries.
anchors as materialized (
    select distinct
        e.topic_id,
        e.keyword,
        '\m' || e.kw_re || '(s|es)?\M' as kw_rx,
        v.tok_variant as anchor
    from escaped e
    cross join lateral (
        select
            t,
            ord,
            (ord = array_length(e.toks, 1)) as is_last,
            row_number() over (order by length(t) desc, ord desc) as rn
        from unnest(e.toks) with ordinality as u(t, ord)
    ) pick
    cross join lateral (
        select pick.t as tok_variant
        union all select pick.t || 's' where pick.is_last
        union all select pick.t || 'es' where pick.is_last
    ) v
    where array_length(e.toks, 1) is not null
      and pick.rn = 1
),

-- Safety fallback if a future keyword contains zero alphanumeric characters.
no_anchor_topics as materialized (
    select
        e.topic_id,
        '\m(' || string_agg(e.kw_re, '|' order by length(e.kw_re) desc, e.kw_re) || ')(s|es)?\M' as rx
    from escaped e
    where array_length(e.toks, 1) is null
    group by e.topic_id
),

topic_regex as materialized (
    select topic_id, topic_query_id, topic_match_hash,
           '\m(' || string_agg(kw_re, '|' order by length(kw_re) desc, kw_re) || ')(s|es)?\M' as rx
    from escaped
    group by topic_id, topic_query_id, topic_match_hash
),

-- Leg 1: new or updated bills against all topics (all bills on full_scan).
-- MATERIALIZED prevents Postgres from inlining subject/abstract SubPlans per candidate check.
new_bill_text as materialized (
    select
        b.bill_uid,
        (b.dbt_loaded_at at time zone 'UTC') as bill_updated_at,
        lower(coalesce(b.title, '') || ' ' || coalesce(a.abstract_text, '')) as cat_txt,
        lower(
            coalesce((
                select string_agg(sj, ' ')
                from jsonb_array_elements_text(
                    case when jsonb_typeof(b.subject) = 'array' then b.subject else '[]'::jsonb end
                ) sj
            ), '')
            || ' ' || coalesce(b.title, '') || ' ' || coalesce(a.abstract_text, '')
        ) as txt
    from {{ ref('bills') }} b
    left join {{ ref('stg_openstates__bill_abstract') }} a on a.ocd_bill_id = b.ocd_bill_id
    where b.state_code is not null
      and coalesce(b.identifier, '') !~ '^GM '
      {% if not full_scan %}
      and (b.dbt_loaded_at at time zone 'UTC') > {{ scanned_through }}
      {% endif %}
),

new_hits as (
    -- #4724: carry bill_updated_at/txt/cat_txt directly through to avoid self-joining
    -- new_bill_text; enable_mergejoin = off forces an in-memory Hash Join on anchors
    -- instead of sorting ~40M token rows (which exceeded temp_file_limit = 5GB).
    select bt.bill_uid, a.topic_id, bt.bill_updated_at, bt.txt, bt.cat_txt
    from new_bill_text bt
    cross join lateral unnest(regexp_split_to_array(bt.txt, '[^a-z0-9]+')) as tok
    join anchors a on a.anchor = tok
    where case when a.anchor = tok then strpos(bt.txt, a.keyword) > 0 and bt.txt ~ a.kw_rx else false end
    union
    select bt.bill_uid, na.topic_id, bt.bill_updated_at, bt.txt, bt.cat_txt
    from new_bill_text bt
    join no_anchor_topics na on bt.txt ~ na.rx
    where exists (select 1 from no_anchor_topics)
),

leg_new as (
    select
        tr.topic_id,
        tr.topic_query_id,
        h.bill_uid,
        (regexp_match(h.txt, tr.rx))[1] as matched_term,
        tr.topic_match_hash,
        h.bill_updated_at,
        h.txt,
        h.cat_txt
    from new_hits h
    join topic_regex tr on tr.topic_id = h.topic_id
)
{% if not full_scan %}
,
changed_topic_ids as materialized (
    select unnest({{ changed_topics }}) as topic_id
),

changed_anchors as materialized (
    select a.*
    from anchors a
    join changed_topic_ids ct on ct.topic_id = a.topic_id
),

changed_no_anchor_topics as materialized (
    select na.*
    from no_anchor_topics na
    join changed_topic_ids ct on ct.topic_id = na.topic_id
),

changed_topic_regex as materialized (
    select tr.*
    from topic_regex tr
    join changed_topic_ids ct on ct.topic_id = tr.topic_id
),

changed_bill_text as materialized (
    select
        b.bill_uid,
        (b.dbt_loaded_at at time zone 'UTC') as bill_updated_at,
        lower(coalesce(b.title, '') || ' ' || coalesce(a.abstract_text, '')) as cat_txt,
        lower(
            coalesce((
                select string_agg(sj, ' ')
                from jsonb_array_elements_text(
                    case when jsonb_typeof(b.subject) = 'array' then b.subject else '[]'::jsonb end
                ) sj
            ), '')
            || ' ' || coalesce(b.title, '') || ' ' || coalesce(a.abstract_text, '')
        ) as txt
    from {{ ref('bills') }} b
    left join {{ ref('stg_openstates__bill_abstract') }} a on a.ocd_bill_id = b.ocd_bill_id
    where exists (select 1 from changed_topic_ids)
      and b.state_code is not null
      and coalesce(b.identifier, '') !~ '^GM '
      and (b.dbt_loaded_at at time zone 'UTC') <= {{ scanned_through }}
),

changed_hits as (
    select bt.bill_uid, a.topic_id, bt.bill_updated_at, bt.txt, bt.cat_txt
    from changed_bill_text bt
    cross join lateral unnest(regexp_split_to_array(bt.txt, '[^a-z0-9]+')) as tok
    join changed_anchors a on a.anchor = tok
    where case when a.anchor = tok then strpos(bt.txt, a.keyword) > 0 and bt.txt ~ a.kw_rx else false end
    union
    select bt.bill_uid, na.topic_id, bt.bill_updated_at, bt.txt, bt.cat_txt
    from changed_bill_text bt
    join changed_no_anchor_topics na on bt.txt ~ na.rx
    where exists (select 1 from changed_no_anchor_topics)
),

leg_changed as (
    select
        tr.topic_id,
        tr.topic_query_id,
        h.bill_uid,
        (regexp_match(h.txt, tr.rx))[1] as matched_term,
        tr.topic_match_hash,
        h.bill_updated_at,
        h.txt,
        h.cat_txt
    from changed_hits h
    join changed_topic_regex tr on tr.topic_id = h.topic_id
)
{% endif %}
,
matched as (
    select * from leg_new
    {% if not full_scan %}
    union all
    select * from leg_changed
    {% endif %}
),

scoped as (
    select m.*
    from matched m
    left join {{ ref('topic_legislation_scope') }} s on s.topic_query_id = m.topic_query_id
    left join {{ ref('topic_legislation_scope') }} g on g.topic_query_id = '*'
    where (nullif(s.require_pattern, '') is null or m.txt ~ s.require_pattern)
      and (nullif(s.exclude_pattern, '') is null or m.cat_txt !~ s.exclude_pattern)
      and (nullif(g.exclude_pattern, '') is null or m.cat_txt !~ g.exclude_pattern)
)

select
    topic_id::integer                       as topic_id,
    topic_query_id::text                    as topic_query_id,
    bill_uid::text                          as bill_uid,
    matched_term::text                      as matched_term,
    topic_match_hash::text                  as topic_match_hash,
    bill_updated_at::timestamp              as bill_updated_at,
    '{{ run_started_at }}'::timestamptz     as _scanned_at
from scoped
