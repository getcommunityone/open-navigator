{{ config(
    post_hook=["analyze {{ this }}"],
    materialized='table',
    tags=['intermediate', 'trending_terms'],
    indexes=[{'columns': ['term_key']}, {'columns': ['state_code']}],
    pre_hook=["set local work_mem = '64MB'", "set local statement_timeout = '180min'"]
) }}

/*
    Meetings that said each kept candidate term (#1399), rolled up to one row per
    (term_key, state_code, jurisdiction_key, meeting_year). Read straight into the trending_term mart.

    Presence is read from the meeting's transcript full-text vector (event_documents.content_tsv, already built and
    GIN-indexed) for every counted meeting, with the stemmed phrase query of the term (term_tsquery, made by
    phraseto_tsquery, so no raw text becomes a query operator). Every meeting is read the same way: mixing turn text for
    some meetings with whole transcripts for others would move a term's share with turn coverage (1,297 meetings had
    turns in 2025, 2,875 in 2026), not with what people said. Only the rolled-up counts are stored, never a row per
    meeting and term.

    A full rebuild of every state at once spills past Postgres's 5 GB temp_file_limit (#1752). Pass
    trending_jy_state (a 2-letter code) to rebuild one state. The first state of a rebuild also sets
    trending_jy_keep_others false so stale rows from the previous catalog are dropped; later states keep the
    other states already written.
*/

{%- set batch = var('trending_jy_state', none) -%}
{%- set keep_others = var('trending_jy_keep_others', false) -%}
{%- if batch is not none -%}
  {%- set batch = batch | upper -%}
  {%- if not modules.re.match('^[A-Z]{2}$', batch) -%}
    {{ exceptions.raise_compiler_error("trending_jy_state must be a 2-letter state code") }}
  {%- endif -%}
{%- endif -%}
{%- set existing = execute and adapter.get_relation(
        database=this.database, schema=this.schema, identifier=this.identifier) is not none -%}

with doc as (
    select distinct on (d.video_id) d.video_id, d.content_tsv
    from {{ ref('event_documents') }} as d
    inner join {{ ref('int_trending_term__meeting') }} as m on m.video_id = d.video_id and m.counted
    where d.document_type = 'transcript' and d.content_tsv is not null
    {%- if batch %}
      and m.state_code = '{{ batch }}'
    {%- endif %}
    order by d.video_id, d.content_length desc nulls last
),

cand as (
    select term_key, term, n_words, name_allowed_as, term_tsquery::tsquery as q
    from {{ ref('int_trending_term__candidate') }}
    where drop_reason is null
),

batched as (
    select
        c.term_key::text                    as term_key,
        m.state_code::text                  as state_code,
        m.jurisdiction_key::text            as jurisdiction_key,
        m.meeting_year::int                 as meeting_year,
        count(*)::int                       as meetings,
        max(m.meeting_date)::date           as latest_meeting_date
    from doc as d
    inner join {{ ref('int_trending_term__meeting') }} as m on m.video_id = d.video_id
    inner join cand as c on d.content_tsv @@ c.q
    where {{ trending_official_state_match('c.term', 'c.n_words', 'c.name_allowed_as', 'm.state_code') }}
    {%- if batch %}
      and m.state_code = '{{ batch }}'
    {%- endif %}
    group by c.term_key, m.state_code, m.jurisdiction_key, m.meeting_year
)

{%- if batch and keep_others and existing %}
select
    term_key,
    state_code,
    jurisdiction_key,
    meeting_year,
    meetings,
    latest_meeting_date
from {{ this }}
where state_code is distinct from '{{ batch }}'
union all
{%- endif %}
select
    term_key,
    state_code,
    jurisdiction_key,
    meeting_year,
    meetings,
    latest_meeting_date
from batched
