{{ config(materialized='table', tags=['intermediate', 'data_centers', 'transcripts']) }}

/*
    The second in the meeting's recording where each data center public comment's quote is
    spoken (#1676). Grain: one row per public_comment_id of int_data_center__public_comment.

    The AI analysis often gives a comment no start time, so the quote (stance_evidence, the
    speaker's verbatim words) is placed in the meeting's timed captions, deterministically:
      1. quote and captions are normalised the same way: lower case, caption notes in [] or <>
         dropped, apostrophes dropped, every other non-letter/digit run becomes one space;
         (a note is dropped with nothing in its place, on both sides alike)
      2. the cues are joined in order, so a sentence split across cues is still one run of words;
      3. the quote's words must occur as consecutive whole words. Found exactly once: the match
         is placed at the start of the cue holding the quote's first word (match_kind
         whole_quote). Found more than once: no time (ambiguous), and its first words are
         not tried;
      4. only when the whole quote is not found, and it has more than 8 words, its first 8
         words are tried the same way and are accepted only if they occur exactly once in the
         meeting (match_kind first_words);
      5. a quote of fewer than 4 words is never placed, however often it is said: "Thank you."
         said once is as likely someone else's;
      6. otherwise no time. No fuzzy or similarity matching: a wrong moment is worse than none.
    match_status says why a row has no time: ambiguous, not_found, too_short,
    no_timed_transcript (the meeting has no video or no timed captions) or no_quote.
    The transcript is read from bronze (all meetings of these comments, not only those that say
    "data center", unlike stg_event_youtube_transcript__data_center); cue logic is the shared
    timed_transcript_cues macro.
    Design: web_docs/docs/development/data-center-who-spoke-up.md
*/

with comments as (
    select
        c.public_comment_id,
        m.video_id,
        c.stance_evidence                                  as quote,
        nullif(btrim(regexp_replace(lower(
            regexp_replace(coalesce(c.stance_evidence, ''), '\[[^]]*\]|<[^>]*>|[''’]', '', 'g')
        ), '[^[:alnum:]]+', ' ', 'g')), '')                as quote_norm
    from {{ ref('int_data_center__public_comment') }} as c
    left join (
        select event_meeting_id, video_id
        from (
            select
                event_meeting_id,
                nullif(trim(video_id), '') as video_id,
                row_number() over (partition by event_meeting_id order by extracted_at desc) as _rn
            from {{ ref('event_meeting') }}
        ) as x
        where _rn = 1
    ) as m on m.event_meeting_id = c.event_meeting_id
),

candidates as (
    select video_id, segments, caption_text_timed
    from (
        select
            trim(t.video_id)::text as video_id,
            case
                when jsonb_typeof(t.segments) = 'array' and jsonb_array_length(t.segments) > 0
                    then t.segments
            end as segments,
            nullif(trim(t.caption_text_timed), '') as caption_text_timed,
            row_number() over (partition by trim(t.video_id) order by t.last_updated desc nulls last, t.id desc) as _rn
        from {{ source('bronze', 'bronze_event_youtube_transcript') }} as t
        -- trim() keeps an index on video_id from being used, as in the staging models that read
        -- this table; the scan filters on the id before any caption text is read
        where trim(t.video_id) in (select video_id from comments where video_id is not null)
          and lower(coalesce(trim(t.transcript_source), '')) not like 'excluded:%'
          and lower(coalesce(trim(t.transcript_source), '')) not like 'tombstone:%'
    ) as x
    where _rn = 1
),

cues as (
    {{ timed_transcript_cues('candidates') | indent(4) }}
),

norm_cues as (
    select
        video_id, start_s, ord,
        btrim(regexp_replace(lower(
            regexp_replace(coalesce(cue_text, ''), '\[[^]]*\]|<[^>]*>|[''’]', '', 'g')
        ), '[^[:alnum:]]+', ' ', 'g')) as cue_norm
    from cues
),

-- cue_pos = 1-based position, in the joined text below, of the cue's first character
placed_cues as (
    select
        video_id, start_s, ord, cue_norm,
        2 + coalesce(sum(length(cue_norm) + 1) over (
            partition by video_id order by ord rows between unbounded preceding and 1 preceding
        ), 0) as cue_pos
    from norm_cues
    where cue_norm <> ''
),

transcripts as (
    select video_id, ' ' || string_agg(cue_norm, ' ' order by ord) || ' ' as joined
    from placed_cues
    group by 1
),

anchors as (
    select
        c.public_comment_id, c.video_id, t.joined,
        c.quote_norm,
        array_length(string_to_array(c.quote_norm, ' '), 1) as n_words,
        ' ' || c.quote_norm || ' ' as whole_needle,
        ' ' || array_to_string((string_to_array(c.quote_norm, ' '))[1:8], ' ') || ' ' as anchor_needle
    from comments as c
    left join transcripts as t on t.video_id = c.video_id
),

counted as (
    select
        a.*,
        strpos(a.joined, a.whole_needle)                                              as whole_pos,
        strpos(substr(a.joined, nullif(strpos(a.joined, a.whole_needle), 0) + 1), a.whole_needle) as whole_next,
        strpos(a.joined, a.anchor_needle)                                             as anchor_pos,
        strpos(substr(a.joined, nullif(strpos(a.joined, a.anchor_needle), 0) + 1), a.anchor_needle) as anchor_next
    from anchors as a
),

decided as (
    select
        *,
        case
            when quote_norm is null then 'no_quote'
            when joined is null then 'no_timed_transcript'
            when n_words < 4 then 'too_short'
            when whole_pos > 0 and whole_next = 0 then 'placed'
            when whole_pos > 0 then 'ambiguous'
            when n_words > 8 and anchor_pos > 0 and anchor_next = 0 then 'placed'
            when n_words > 8 and anchor_pos > 0 then 'ambiguous'
            else 'not_found'
        end as match_status,
        case
            when whole_pos > 0 then whole_pos + 1            -- first word starts after the leading space
            else anchor_pos + 1
        end as word_pos
    from counted
),

-- the cue holding the quote's first word: the last cue that starts at or before it (a join on
-- the video, so the cost grows with a meeting's cues, not with every meeting's)
starts as (
    select distinct on (d.public_comment_id)
        d.public_comment_id,
        pc.start_s
    from decided as d
    inner join placed_cues as pc
        on pc.video_id = d.video_id and pc.cue_pos <= d.word_pos
    where d.match_status = 'placed'
    order by d.public_comment_id, pc.cue_pos desc
)

select
    d.public_comment_id::text                                as public_comment_id,
    d.video_id::text                                         as video_id,
    d.match_status::text                                     as match_status,
    case when d.match_status = 'placed'
         then case when d.whole_pos > 0 then 'whole_quote' else 'first_words' end
    end::text                                                as match_kind,
    st.start_s::numeric(12, 3)                               as transcript_start_seconds
from decided as d
left join starts as st on st.public_comment_id = d.public_comment_id
