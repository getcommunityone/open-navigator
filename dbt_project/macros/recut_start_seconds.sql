{% macro recut_start_seconds(since_hours=36, dry_run=false) -%}
{#-
    #2742: after the nightly fetches timed captions for newly quoted videos (`scrapers.youtube.fetch_quoted_captions`),
    give their topic links a start time, so the quote's video plays from the quote (#2550).

    The incremental topic_transcript_link sets start_seconds only when it cuts a link. A transcript that gains timed
    captions later keeps a null start. This re-cuts just those links: every topic's link whose start is null and whose
    transcript got segments in the last `since_hours`. Same rule as the model: the first caption holding one of the
    topic's keywords, else the first caption pair spanning one. A few videos a night, so seconds, not the hours of the
    one-time per-topic backfill.

    Run:  dbt run-operation recut_start_seconds                       (default: the last 36 hours)
          dbt run-operation recut_start_seconds --args '{dry_run: true}'   (count only)
-#}
{%- set kw_regex_sql -%}
    string_agg(distinct '\m' || regexp_replace(regexp_replace(trim(kw.elem), '([.^$*+?()\[\]{}|\\])', '\\\1', 'g'), '\s+', '\\s+', 'g'), '|')
{%- endset -%}
{%- set body -%}
with q as (
    select t.topic_id, {{ kw_regex_sql }} as kw_regex
    from {{ ref('civicsearch_topic') }} t
    cross join lateral jsonb_array_elements_text(t.keyword_stats) as kw(elem)
    where t.source = 'curated'
    group by t.topic_id
),
d as (
    select distinct on (video_id) video_id, segments
    from {{ ref('stg_bronze_event_youtube_transcript') }}
    where jsonb_typeof(segments) = 'array' and jsonb_array_length(segments) > 0
      and last_updated >= now() - interval '{{ since_hours | int }} hours'
    order by video_id, jsonb_array_length(segments) desc
),
s as (
    select l.topic_transcript_link_id, st.start_seconds
    from {{ ref('topic_transcript_link') }} l
    join d on d.video_id = l.video_id
    join q on q.topic_id = l.topic_id
    cross join lateral (
        select coalesce(
            min(c.cue_start) filter (where c.own_text ~* q.kw_regex),
            min(c.cue_start) filter (where c.pair_text ~* q.kw_regex)
        ) as start_seconds
        from (
            select case when (e.value->>'start') ~ '^[0-9]+(\.[0-9]+)?$' then (e.value->>'start')::numeric end as cue_start,
                   coalesce(e.value->>'text', '') as own_text,
                   coalesce(e.value->>'text', '') || ' ' || coalesce(lead(e.value->>'text') over (order by e.ordinality), '') as pair_text
            from jsonb_array_elements(d.segments) with ordinality as e(value, ordinality)
        ) c
    ) st
    where l.start_seconds is null
)
{%- endset -%}
{%- if dry_run -%}
    {%- set res = run_query(body ~ " select count(*) as links, count(start_seconds) as with_start from s") -%}
    {{ log("recut_start_seconds (dry run): " ~ res.columns[0].values()[0] ~ " links with new timings, " ~ res.columns[1].values()[0] ~ " would get a start", info=true) }}
{%- else -%}
    {%- set res = run_query(body ~ " update " ~ ref('topic_transcript_link') ~ " l set start_seconds = s.start_seconds from s where s.topic_transcript_link_id = l.topic_transcript_link_id and s.start_seconds is not null returning 1") -%}
    {%- do run_query("commit") -%}
    {{ log("recut_start_seconds: " ~ (res.rows | length) ~ " links got a start time", info=true) }}
{%- endif -%}
{%- endmacro %}
