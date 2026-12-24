{% macro openpublica_start_second_rows(video_sql) -%}
{#-
    #2733: the second at which each Open Publica topic link's first keyword is said, for the videos in `video_sql`
    (a query returning video_id). One row per link: topic_transcript_link_id, start_seconds.

    The captions are joined once per meeting, the first keyword is found in one pass, and its position is mapped back to
    the caption it starts in, so a phrase split across two captions counts. Testing each caption on its own timed out
    on 200 meetings; this takes about a quarter of a second a meeting. Null where no caption holds a keyword.
-#}
with q as materialized (
    select t.topic_id,
        string_agg(distinct '\m' || regexp_replace(regexp_replace(trim(kw.elem), '([.^$*+?()\[\]{}|\\])', '\\\1', 'g'), '\s+', '\\s+', 'g'), '|') as kw_regex
    from {{ ref('civicsearch_topic') }} t
    cross join lateral jsonb_array_elements_text(t.keyword_stats) as kw(elem)
    where t.source = 'curated'
    group by t.topic_id
),
l as materialized (
    select topic_transcript_link_id, topic_id, video_id
    from {{ ref('topic_transcript_link') }}
    where start_seconds is null
      and video_id like 'openpublica:%'
      and video_id in ({{ video_sql }})
),
v as materialized (
    -- One lookup by key per meeting. A join to this view reads and cuts all ~66,000 transcripts for every batch.
    select u.video_id,
        (select s.segments from {{ ref('stg_openpublica__transcript') }} s where s.meeting_id = split_part(u.video_id, ':', 2)) as segments
    from (select distinct video_id from l) u
),
cap as materialized (
    select v.video_id, e.ordinality as n, (e.value ->> 'start')::numeric as cue_start, coalesce(e.value ->> 'text', '') as own_text
    from v
    cross join lateral jsonb_array_elements(v.segments) with ordinality as e(value, ordinality)
),
pos as materialized (
    -- The characters each caption covers in the joined text, the space after it included.
    select video_id, cue_start, ends_at - length(own_text) as starts_at, ends_at
    from (select *, sum(length(own_text) + 1) over (partition by video_id order by n) as ends_at from cap) c
),
body as materialized (
    select video_id, string_agg(own_text, ' ' order by n) as full_text from cap group by video_id
),
hit as materialized (
    select l.topic_transcript_link_id, l.video_id, regexp_instr(body.full_text, q.kw_regex, 1, 1, 0, 'i') as at
    from l
    join q on q.topic_id = l.topic_id
    join body on body.video_id = l.video_id
)
select h.topic_transcript_link_id, p.cue_start as start_seconds
from hit h
join pos p on p.video_id = h.video_id and h.at between p.starts_at and p.ends_at
where h.at > 0
{%- endmacro %}

{% macro recut_openpublica_start_seconds(batch=100, max_batches=0, dry_run=false) -%}
{#-
    #2733: give Open Publica topic links with no start time the second their topic comes up, from Open Publica's own
    timed segments, so the quote's recording plays from the quote. Newest meetings first, `batch` meetings at a time,
    each batch committed, so a stopped run keeps what it did and a second run goes on. `max_batches` 0 = all.

    Run:  dbt run-operation recut_openpublica_start_seconds --args '{dry_run: true}'      (count only)
          dbt run-operation recut_openpublica_start_seconds --args '{max_batches: 40}'
-#}
{%- if execute -%}
    {%- set todo_sql -%}
        select video_id, row_number() over (order by max(event_date) desc nulls last, video_id) as n, count(*) as links
        from {{ ref('topic_transcript_link') }}
        where start_seconds is null and video_id like 'openpublica:%'
        group by video_id
    {%- endset -%}
    {%- if dry_run -%}
        {%- set res = run_query("select count(*), coalesce(sum(links), 0) from (" ~ todo_sql ~ ") t") -%}
        {{ log("recut_openpublica_start_seconds (dry run): " ~ res.rows[0][1] ~ " links in " ~ res.rows[0][0] ~ " meetings have no start time", info=true) }}
    {%- else -%}
        {%- do run_query("create temp table openpublica_start_todo as " ~ todo_sql) -%}
        {%- do run_query("create unique index on openpublica_start_todo (n)") -%}
        {%- do run_query("analyze openpublica_start_todo") -%}
        {%- do run_query("commit") -%}
        {%- set total = run_query("select count(*) from openpublica_start_todo").rows[0][0] | int -%}
        {%- set batches = (total / (batch | int)) | round(0, 'ceil') | int -%}
        {%- if (max_batches | int) > 0 -%}{%- set batches = [batches, max_batches | int] | min -%}{%- endif -%}
        {%- set done = namespace(links=0) -%}
        {%- for b in range(batches) -%}
            {%- set videos = "select video_id from openpublica_start_todo where n > " ~ (b * (batch | int)) ~ " and n <= " ~ ((b + 1) * (batch | int)) -%}
            {%- set res = run_query(
                "with s as materialized (" ~ openpublica_start_second_rows(videos) ~ ") update " ~ ref('topic_transcript_link')
                ~ " l set start_seconds = s.start_seconds from s where s.topic_transcript_link_id = l.topic_transcript_link_id"
                ~ " and s.start_seconds is not null returning 1") -%}
            {%- do run_query("commit") -%}
            {%- set done.links = done.links + (res.rows | length) -%}
            {{ log("recut_openpublica_start_seconds: batch " ~ (b + 1) ~ " of " ~ batches ~ ", " ~ done.links ~ " links have a start time", info=true) }}
        {%- endfor -%}
    {%- endif -%}
{%- endif -%}
{%- endmacro %}
