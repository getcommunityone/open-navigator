{{
    config(
        materialized='table',
        tags=['intermediate', 'transcripts', 'openpublica', 'meeting_key'],
        pre_hook="set local work_mem = '1GB'",
        indexes=[
            {'columns': ['op_id', 'rec_id'], 'unique': True},
            {'columns': ['rec_id']}
        ]
    )
}}

/*
    How much an Open Publica transcript and a YouTube or platform transcript of the same government say the same
    words (#3218): the evidence meeting_source_map merges copies of one meeting on.

    GRAIN: one row per candidate pair (op_id, rec_id) with at least one shared rare run.
      op_id  = 'openpublica:<meeting_id>' in int_recorded_meeting (it has a usable transcript);
      rec_id = a YouTube video id or '<platform>:<uid>' in int_recorded_meeting.
    CANDIDATES: the same government (jurisdiction_id), with the YouTube copy's date up to 45 days (dbt var
    meeting_copy_days_before) before the earliest of Open Publica's dates (its transcript date, its corrected date, its
    raw date) or after the latest. Open Publica's raw date is often the posting day, mostly 1 to 5 days after the meeting
    (#3218) and at times weeks after it, and our YouTube dates can be the upload day too, weeks later than theirs
    (#5709). The date only narrows the search: it never makes a match, and meeting_source_map takes a pair whose dates
    don't agree only on a strong overlap.

    SCORE: each transcript is cut to its first and last {{ head_tail_chars }} characters (about the first and last 10
    minutes of speech), lower-cased into words, and split into 6-word runs; one run in {{ sample_one_in }} is kept, chosen
    by its hash, so both copies keep the same runs and the table stays small. Runs found in more than
    {{ max_doc_frequency }} of the candidate transcripts are dropped: they are a place's set phrases (the pledge, "all
    in favor say aye", the usual opening), not evidence. score = shared runs / the smaller transcript's runs.
    Measured 2026-12-11 nationally: 18,680 candidate pairs, 2,998 with a shared run. Copies of one meeting mostly
    score 0.15 to 0.85; a different meeting of the same government a few days apart can reach 0.12 (shared boilerplate
    or a channel's set opening), which is why meeting_source_map also asks for agreeing dates below 0.20.

    No LLM. A table rebuilt on every run, after int_recorded_meeting and event_documents.
*/

{%- set days = var('meeting_copy_days_before', 45) -%}
{%- set head_tail_chars = 8000 -%}
{%- set max_doc_frequency = 3 -%}
{%- set sample_one_in = 4 -%}

with recorded as (
    select video_id as source_id, meeting_date, jurisdiction_id
    from {{ ref('int_recorded_meeting') }}
    where jurisdiction_id is not null
),

op as (
    select
        r.source_id,
        r.jurisdiction_id,
        least(r.meeting_date, o.meeting_date, o.openpublica_meeting_date)    as lo,
        greatest(r.meeting_date, o.meeting_date, o.openpublica_meeting_date) as hi
    from recorded as r
    join {{ ref('meeting_openpublica') }} as o on 'openpublica:' || o.meeting_id = r.source_id
    where r.source_id like 'openpublica:%'
),

-- Every day of each Open Publica meeting's window, so the candidate join is an equality join (place, day).
op_day as (
    select o.source_id, o.jurisdiction_id, d::date as meeting_date
    from op as o
    cross join lateral generate_series(o.lo - {{ days }}, o.hi + {{ days }}, interval '1 day') as d
    where o.hi - o.lo <= 60
),

candidate as (
    select distinct o.source_id as op_id, r.source_id as rec_id
    from op_day as o
    join recorded as r
        on r.jurisdiction_id = o.jurisdiction_id
       and r.meeting_date = o.meeting_date
    where r.source_id not like 'openpublica:%'
),

candidate_doc as (
    select op_id as source_id from candidate
    union
    select rec_id from candidate
),

doc as (
    select
        x.source_id,
        left(x.content, {{ head_tail_chars }})  as head_text,
        right(x.content, {{ head_tail_chars }}) as tail_text,
        row_number() over (order by x.source_id)::int as doc_no
    from (
        select distinct on (d.video_id) d.video_id as source_id, d.content
        from {{ ref('event_documents') }} as d
        join candidate_doc as c on c.source_id = d.video_id
        where d.document_type = 'transcript' and d.content is not null
        order by d.video_id, d.content_length desc nulls last
    ) as x
),

-- Each word of each end of a transcript as an int hash, in order. Ints keep the window sort small.
word as (
    select d.doc_no, v.part, u.ord::int as ord, hashtext(u.word) as w
    from doc as d
    cross join lateral (
        values (1, d.head_text), (2, d.tail_text)
    ) as v(part, txt)
    cross join lateral unnest(
        regexp_split_to_array(btrim(regexp_replace(lower(v.txt), '[^a-z0-9]+', ' ', 'g')), ' ')
    ) with ordinality as u(word, ord)
),

-- One hash per 6-word run: a polynomial over the word hashes, kept under 2^40 so bigint never overflows.
run as (
    select
        doc_no,
        ((((((((((w::bigint & 1099511627775) * 1000003 + lead(w, 1) over p) & 1099511627775) * 1000003
            + lead(w, 2) over p) & 1099511627775) * 1000003 + lead(w, 3) over p) & 1099511627775) * 1000003
            + lead(w, 4) over p) & 1099511627775) * 1000003 + lead(w, 5) over p) & 1099511627775 as h
    from word
    window p as (partition by doc_no, part order by ord)
),

-- Only one run in {{ sample_one_in }} is kept, chosen by its own hash, so two copies of a meeting keep the same runs.
run_hash as (
    select distinct doc_no, h
    from run
    where h is not null and h % {{ sample_one_in }} = 0
),

rare_run as (
    select r.doc_no, r.h
    from run_hash as r
    join (
        select h from run_hash group by h having count(*) <= {{ max_doc_frequency }}
    ) as rare on rare.h = r.h
),

run_total as (
    select d.source_id, d.doc_no, count(*) as runs
    from rare_run as r
    join doc as d on d.doc_no = r.doc_no
    group by d.source_id, d.doc_no
),

shared as (
    select c.op_id, c.rec_id, count(*) as shared_runs
    from candidate as c
    join run_total as da on da.source_id = c.op_id
    join run_total as db on db.source_id = c.rec_id
    join rare_run as a on a.doc_no = da.doc_no
    join rare_run as b on b.doc_no = db.doc_no and b.h = a.h
    group by c.op_id, c.rec_id
)

select
    s.op_id::text                                                                as op_id,
    s.rec_id::text                                                               as rec_id,
    s.shared_runs::integer                                                       as shared_runs,
    ta.runs::integer                                                             as op_runs,
    tb.runs::integer                                                             as rec_runs,
    round(s.shared_runs::numeric / nullif(least(ta.runs, tb.runs), 0), 4)::numeric as score
from shared as s
join run_total as ta on ta.source_id = s.op_id
join run_total as tb on tb.source_id = s.rec_id
