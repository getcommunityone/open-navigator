{{ config(materialized='table', tags=['meeting_comments', 'serving'],
          indexes=[{'columns': ['video_id']}, {'columns': ['state_code, meeting_date']}]) }}

/*
    One row per comment segmented from a meeting's captions (#1233, epic #1232), with the
    free keyword flags of int_meeting_comment__flags. Topic-agnostic: topic_ids says which
    curated topics the comment's own words name. No comment text is carried (privacy by
    construction); speaker_display_name is "First L." from the self-introduction, null for a
    possible minor or a name that isn't two clean words (speaker_display_name macro).
    speaker_key counts people (#3002): two different people heard as "John Smith" and "John Stevens" are both
    "John S." but get two keys; same_name_number (1, 2 ...) in order of first appearance lets a page say
    "John S. (2nd speaker)" without showing more of the surname.
    stance_shape / shape_cue_text (#1383) say HOW a position is stated (conditional, supports the idea but not
    this project, concerns only ...) from free cue rules; the cue is a short verbatim phrase, not the comment.
    A meeting recorded twice (two channels, or a clip) has the comments of one recording only (#3010).
    Which side (for / against) as a count still needs the per-comment classifier (phase 2, on hold).
*/

with f0 as (
    select
        fl.*,
        (case when fl.possible_minor then null
              else {{ speaker_display_name("regexp_replace(lower(fl.intro_name), '[^a-z]+', '_', 'g')", "null") }}
         end)::text as display_name,
        -- the whole name heard, to tell two "John S." apart (#3002). Never selected: only its first
        -- appearance feeds speaker_key, so no part of a private surname leaves this model.
        regexp_replace(lower(btrim(fl.intro_name)), '[^a-z]+', ' ', 'g') as heard_name
    from {{ ref('int_meeting_comment__flags') }} as fl
),

heard as (
    select video_id, display_name, heard_name, min(comment_index) as first_index,
           split_part(btrim(heard_name), ' ', 2) as surname
    from f0
    where display_name is not null
    group by video_id, display_name, heard_name
),

-- Captions spell one person several ways ("kettleson" / "ketelson"), so a heard name joins the earliest one with
-- the same "First L." unless both have a surname and the two surnames differ in at least 60% of their letters
-- ("price" / "phelps"). On 2026-12-09 that kept 50 of 255 same-"First L." pairs apart, nearly all real people.
-- A hash self-join on (video_id, display_name), grouped, rather than a correlated min() that scanned all of heard
-- once per heard name (#3654). Every heard name with a first_index joins itself, so no row is lost; one whose join
-- finds nothing (a null first_index) gets a null person_first_index from the left join in f1, as before.
person as (
    select
        h.video_id, h.display_name, h.heard_name,
        min(e.first_index) as person_first_index
    from heard as h
    inner join heard as e
        on e.video_id = h.video_id and e.display_name = h.display_name and e.first_index <= h.first_index
       and not (e.surname <> '' and h.surname <> ''
                and levenshtein(e.surname, h.surname)::numeric / greatest(length(e.surname), length(h.surname)) >= 0.6)
    group by h.video_id, h.display_name, h.heard_name
),

f1 as (
    select f0.*, p.person_first_index
    from f0
    left join person as p
        on p.video_id = f0.video_id and p.display_name = f0.display_name and p.heard_name = f0.heard_name
),

f as (
    select
        f1.*,
        case when f1.display_name is not null
             then md5(f1.video_id || '|person|' || f1.person_first_index::text) end as person_key,
        case when f1.display_name is not null
             then dense_rank() over (partition by f1.video_id, f1.display_name order by f1.person_first_index)
        end as same_name_number
    from f1
),

held_out as (
    -- #3009: a recap, highlight reel, news conference, ceremony or news programme is not a meeting of a public body.
    select video_id from {{ ref('int_not_a_meeting_recording') }}
    union
    -- #3322: a school board recording (the #3011 shared rule) is held out whole: its comments quote people who may be
    -- students, so none is served, named or not.
    select video_id from {{ ref('int_school_board_recording') }}
),

commented as (
    select
        v.video_id,
        exists (
            select 1 from {{ ref('stg_jev__speaker_topic_stance') }} as r
            where r.video_id = v.video_id and r.is_current_question_version and r.side <> 'off_topic'
        ) as is_read
    from (select distinct video_id from f0) as v
    where not exists (select 1 from held_out as h where h.video_id = v.video_id)
),

-- #3010: the same meeting on a second channel, or a clip of it, counts its speakers twice. The recording whose speakers
-- Jev has read is kept, else the longer, so a paid reading is never lost with the copy.
copy as (
    select distinct d.video_id
    from {{ ref('int_meeting_copy__youtube_direct') }} as d
    join commented as a on a.video_id = d.video_id
    join commented as b on b.video_id = d.other_id
    where (b.is_read and not a.is_read) or (b.is_read = a.is_read and d.is_shorter)
)

select
    f.comment_segment_id::text                       as meeting_comment_id,
    f.video_id::text                                 as video_id,
    m.meeting_date::date                             as meeting_date,
    m.jurisdiction_id::text                          as jurisdiction_id,
    m.jurisdiction_name::text                        as jurisdiction_name,
    m.state_code::text                               as state_code,
    m.state::text                                    as state,
    f.comment_index::int                             as comment_index,
    f.block_index::int                               as block_index,
    f.start_seconds::numeric(12, 3)                  as start_seconds,
    f.end_seconds::numeric(12, 3)                    as end_seconds,
    f.word_count::int                                as word_count,
    f.display_name::text                             as speaker_display_name,
    f.same_name_number::int                          as same_name_number,
    f.boundary_basis::text                           as boundary_basis,
    f.in_public_comment_section::boolean             as in_public_comment_section,
    f.is_public_comment::boolean                     as is_public_comment,
    f.possible_minor::boolean                        as possible_minor,
    f.topic_ids::int[]                               as topic_ids,
    f.concern_keys::text[]                           as concern_keys,
    f.company_keys::text[]                           as company_keys,
    f.person_keys::text[]                            as person_keys,
    f.mentions_ai::boolean                           as mentions_ai,
    f.role_keys::text[]                              as role_keys,
    f.segmenter_version::text                        as segmenter_version,
    tu.meeting_speaker_turn_id::text                 as meeting_speaker_turn_id,
    tu.meeting_speaker_id::text                      as meeting_speaker_id,
    coalesce(f.person_key, tu.meeting_speaker_id)::text as speaker_key,
    f.asks_question::boolean                         as asks_question,
    (case when f.possible_minor then null else f.question_text end)::text as question_text,
    sh.stance_shape::text                            as stance_shape,
    (case when f.possible_minor then null else sh.shape_cue_text end)::text as shape_cue_text
from f
inner join {{ ref('int_meeting_comment__stance_shape') }} as sh on sh.comment_segment_id = f.comment_segment_id
inner join {{ ref('int_meeting_comment__turns') }} as tu on tu.comment_segment_id = f.comment_segment_id
inner join {{ ref('meeting_speaker_turn') }} as mst on mst.meeting_speaker_turn_id = tu.meeting_speaker_turn_id
inner join {{ ref('segmented_meeting') }} as m on m.video_id = f.video_id
where not exists (select 1 from held_out as h where h.video_id = f.video_id)
  and not exists (select 1 from copy as c where c.video_id = f.video_id)
