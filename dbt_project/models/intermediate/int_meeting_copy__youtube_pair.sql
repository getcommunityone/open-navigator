{{
    config(
        materialized='table',
        tags=['intermediate', 'transcripts', 'meeting_key', 'data_centers'],
        pre_hook="set local work_mem = '1GB'",
        indexes=[
            {'columns': ['kept_video_id', 'duplicate_video_id'], 'unique': True},
            {'columns': ['duplicate_video_id']}
        ]
    )
}}

{%- set head_tail_chars = 8000 -%}
{%- set max_doc_frequency = 3 -%}
{%- set sample_one_in = 4 -%}
{%- set date_days = 3 -%}
{%- set min_shared = 15 -%}

/*
    How much two YouTube recordings of the same government say the same words (#3010): the evidence that one meeting
    uploaded on two channels is counted twice. The YouTube-against-YouTube twin of int_meeting_copy__overlap (#3218),
    which scores Open Publica against YouTube; the scoring below is the same, so read that model's header for the why.

    GRAIN: one row per candidate pair (kept_video_id, duplicate_video_id) with at least {{ min_shared }} shared rare runs.
    PK   : (kept_video_id, duplicate_video_id).
    CANDIDATES: two YouTube recordings in the catalog (event_youtube_with_jurisdiction; not Open Publica or platform ids) of the same
    government (jurisdiction_id) whose dates are at most {{ date_days }} days apart, both with a transcript in
    event_documents. The window only narrows the search; it never makes a match.
    KEPT: of the two, the recording with the longer transcript (event_documents.content_length), then the smaller
    video id. (int_recorded_meeting has no upload time, so the id is the last, arbitrary but stable, tie-break.) The
    other is the duplicate: linked to the kept one here, never deleted from any source table.

    SCORE: as int_meeting_copy__overlap: each transcript is cut to its first and last {{ head_tail_chars }} characters,
    lower-cased into words and split into 6-word runs; one run in {{ sample_one_in }} is kept by its hash; runs found
    in more than {{ max_doc_frequency }} of the candidate transcripts are dropped (a place's set phrases are not
    evidence); score = shared runs / the smaller transcript's runs. The copy of the SQL below is deliberate (a shared
    macro would make a 150-line macro for two callers); keep the two in step.

    int_duplicate_youtube_recording applies the threshold and picks one kept recording per duplicate.
    No LLM. Rebuilt on every run, after event_youtube_with_jurisdiction and event_documents.
*/


-- The YouTube catalog (a pair needs a transcript in event_documents below), placed as int_recorded_meeting places it (event_youtube_with_jurisdiction,
-- a place only when jurisdictions knows it). int_recorded_meeting itself is not read: it is downstream of
-- student_event_video, which reads data_center_meeting_mention, and the mention mart reads this model's duplicates.
with recorded as (
    select distinct on (e.video_id)
        e.video_id,
        e.event_date as meeting_date,
        e.jurisdiction_id,
        nullif(trim(e.state_code), '') as state_code
    from {{ ref('event_youtube_with_jurisdiction') }} as e
    join {{ ref('jurisdictions') }} as j on j.jurisdiction_id::text = nullif(trim(e.jurisdiction_id), '')
    where nullif(trim(e.video_id), '') is not null
      and e.event_date is not null
      and e.event_date <= current_date
    order by e.video_id, e.event_date desc nulls last
),

candidate as (
    select a.video_id as id_a, b.video_id as id_b, a.jurisdiction_id, a.state_code,
           (a.meeting_date = b.meeting_date) as same_date
    from recorded as a
    join recorded as b
        on b.jurisdiction_id = a.jurisdiction_id
       and b.video_id > a.video_id
       and b.meeting_date between a.meeting_date - {{ date_days }} and a.meeting_date + {{ date_days }}
),

candidate_doc as (
    select id_a as source_id from candidate
    union
    select id_b from candidate
),

doc as (
    select
        x.source_id,
        x.content_length,
        left(x.content, {{ head_tail_chars }})  as head_text,
        right(x.content, {{ head_tail_chars }}) as tail_text,
        row_number() over (order by x.source_id)::int as doc_no
    from (
        select distinct on (d.video_id) d.video_id as source_id, d.content, d.content_length
        from {{ ref('event_documents') }} as d
        join candidate_doc as c on c.source_id = d.video_id
        where d.document_type = 'transcript' and d.content is not null
        order by d.video_id, d.content_length desc nulls last
    ) as x
),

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

run as (
    select
        doc_no,
        ((((((((((w::bigint & 1099511627775) * 1000003 + lead(w, 1) over p) & 1099511627775) * 1000003
            + lead(w, 2) over p) & 1099511627775) * 1000003 + lead(w, 3) over p) & 1099511627775) * 1000003
            + lead(w, 4) over p) & 1099511627775) * 1000003 + lead(w, 5) over p) & 1099511627775 as h
    from word
    window p as (partition by doc_no, part order by ord)
),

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
    select d.source_id, d.doc_no, d.content_length, count(*) as runs
    from rare_run as r
    join doc as d on d.doc_no = r.doc_no
    group by d.source_id, d.doc_no, d.content_length
),

shared as (
    select c.id_a, c.id_b, c.jurisdiction_id, c.state_code, c.same_date, count(*) as shared_runs
    from candidate as c
    join run_total as da on da.source_id = c.id_a
    join run_total as db on db.source_id = c.id_b
    join rare_run as a on a.doc_no = da.doc_no
    join rare_run as b on b.doc_no = db.doc_no and b.h = a.h
    group by c.id_a, c.id_b, c.jurisdiction_id, c.state_code, c.same_date
),

scored as (
    select
        s.*,
        ta.runs as runs_a, tb.runs as runs_b,
        ta.content_length as len_a, tb.content_length as len_b
    from shared as s
    join run_total as ta on ta.source_id = s.id_a
    join run_total as tb on tb.source_id = s.id_b
    where s.shared_runs >= {{ min_shared }}
),

ordered as (
    select
        *,
        (coalesce(len_a, 0) > coalesce(len_b, 0)
         or (coalesce(len_a, 0) = coalesce(len_b, 0) and id_a < id_b)) as a_is_kept
    from scored
)

select
    (case when a_is_kept then id_a else id_b end)::text                          as kept_video_id,
    (case when a_is_kept then id_b else id_a end)::text                          as duplicate_video_id,
    jurisdiction_id::text                                                        as jurisdiction_id,
    state_code::text                                                             as state_code,
    same_date::boolean                                                           as same_date,
    shared_runs::integer                                                         as shared_runs,
    (case when a_is_kept then runs_a else runs_b end)::integer                   as kept_runs,
    (case when a_is_kept then runs_b else runs_a end)::integer                   as duplicate_runs,
    round(shared_runs::numeric / nullif(least(runs_a, runs_b), 0), 4)::numeric   as score
from ordered
