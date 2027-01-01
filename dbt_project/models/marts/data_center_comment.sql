{{ config(materialized='table', tags=['data_centers', 'meeting_comments', 'serving'],
          indexes=[{'columns': ['state_code, meeting_date']}]) }}

/*
    Public comments about a data center (#1233, epic #1232): topic_comment's data center rows (#6053) with meeting_comment's
    columns. Grain: one row per comment. Which comments count, and why (own_words or same_block), is decided in
    topic_comment, so the topic and this table can't disagree. Rebuild topic_comment first.
    concern_keys keep only the data-center concern list; reference_concern_count counts the
    categories on the reference list (in_reference_list, the categories the comparison uses).
    Known misses: comments without a self-introduction or chair call; meetings without timed
    captions; a period where the project is never called a data center.
    county_fips (#1260) is the county of the government whose meeting it was: its own for a county or a town, and the one
    holding a city's centre for a city. Null when the government is unknown. It links a comment to county_political_context.
*/

-- Grain of jurisdiction_county_crosswalk: one row per city, so neither join can repeat a comment.
with county as (
    select j.jurisdiction_id, k.county_fips
    from {{ ref('jurisdictions') }} as j
    left join {{ ref('jurisdiction_county_crosswalk') }} as x
        on j.jurisdiction_category = 'municipality' and x.geoid = j.geoid
    inner join {{ ref('county_political_context') }} as k
        on k.county_fips = case when j.jurisdiction_category in ('county', 'township') then left(j.geoid, 5) else x.county_fips end
)

select
    s.meeting_comment_id::text              as data_center_comment_id,
    s.meeting_comment_id::text                as meeting_comment_id,
    s.video_id::text                          as video_id,
    s.meeting_date::date                      as meeting_date,
    s.jurisdiction_id::text                 as jurisdiction_id,
    s.jurisdiction_name::text                 as jurisdiction_name,
    county.county_fips::text                as county_fips,
    s.state_code::text                        as state_code,
    s.state::text                             as state,
    s.start_seconds::numeric(12, 3)           as start_seconds,
    s.end_seconds::numeric(12, 3)             as end_seconds,
    s.word_count::int                         as word_count,
    s.speaker_display_name::text              as speaker_display_name,
    tc.match_basis::text                      as match_basis,
    tc.concern_keys::text[]                   as concern_keys,
    tc.concern_count::int         as concern_count,
    tc.reference_concern_count::int            as reference_concern_count,
    s.company_keys::text[]                    as company_keys,
    s.person_keys::text[]                     as person_keys,
    s.mentions_ai::boolean                    as mentions_ai,
    s.role_keys::text[]                       as role_keys,
    s.possible_minor::boolean                 as possible_minor,
    s.meeting_speaker_id::text                as meeting_speaker_id,
    s.stance_shape::text                      as stance_shape,
    s.shape_cue_text::text                    as shape_cue_text
from {{ ref('topic_comment') }} as tc
inner join {{ ref('meeting_comment') }} as s on s.meeting_comment_id = tc.meeting_comment_id
left join county on county.jurisdiction_id = s.jurisdiction_id
where tc.topic_id = 100001  -- Data centers
