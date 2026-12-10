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

f1 as (
    select
        f0.*,
        min(f0.comment_index) over (partition by f0.video_id, f0.heard_name) as person_first_index
    from f0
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
