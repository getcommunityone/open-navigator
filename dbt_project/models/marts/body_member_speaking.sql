{{ config(
    materialized='table',
    on_schema_change='fail',
    contract={'enforced': true},
    tags=['marts', 'bodies', 'speakers', 'api'],
    indexes=[
      {'columns': ['governing_body_id', 'body_membership_id'], 'unique': True},
      {'columns': ['jurisdiction_id'], 'type': 'btree'}
    ]
) }}

/*
    body_member_speaking (#4677): how many read meetings of a governing body each roster member
    spoke in, from rules-only official turn matches (int_meeting_turn_roster_match).

    Grain: one row per (governing_body_id, body_membership_id).
    PK (governing_body_id, body_membership_id).
    FKs: body_membership_id -> body_membership, jurisdiction_id -> jurisdictions.

    Rules:
      * meetings_read counts distinct video_id values linked to the body in meeting_body that
        have a passed speaker-turn reading (meeting_reading_turn).
      * meetings_spoke counts distinct read meetings where at least one matched official turn
        belongs to that member (keyed by person_id or lower(member_name) within the body so a
        member holding two roles on the same body gets the same count on both rows).
      * share_spoke is null when meetings_read < 20 (CLAUDE.md: 20-meeting minimum for shares).
      * Committees with no body_membership rows have no rows here; members are never inferred.
*/

with read_body_meetings as (
    select distinct
        mb.governing_body_id,
        t.video_id
    from {{ ref('meeting_reading_turn') }} as t
    join {{ ref('meeting_body') }} as mb
        on mb.video_id = t.video_id
),

body_read_counts as (
    select
        governing_body_id,
        count(*)::integer as meetings_read
    from read_body_meetings
    group by governing_body_id
),

matched_by_person as (
    select distinct
        rbm.governing_body_id,
        coalesce(bm.person_id, lower(trim(bm.member_name))) as person_key,
        rbm.video_id
    from read_body_meetings as rbm
    join {{ ref('int_meeting_turn_roster_match') }} as m
        on m.video_id = rbm.video_id
    join {{ ref('body_membership') }} as bm
        on bm.body_membership_id = m.body_membership_id
),

member_spoke_counts as (
    select
        governing_body_id,
        person_key,
        count(*)::integer as meetings_spoke
    from matched_by_person
    group by governing_body_id, person_key
)

select
    bm.governing_body_id::text                                        as governing_body_id,
    bm.body_membership_id::text                                       as body_membership_id,
    bm.jurisdiction_id::text                                          as jurisdiction_id,
    bm.member_name::text                                              as member_name,
    bm.role_title::text                                               as role_title,
    coalesce(brc.meetings_read, 0)::integer                           as meetings_read,
    coalesce(msc.meetings_spoke, 0)::integer                          as meetings_spoke,
    case
        when coalesce(brc.meetings_read, 0) >= 20
        then round(coalesce(msc.meetings_spoke, 0)::numeric / brc.meetings_read::numeric, 4)
        else null
    end::numeric(5, 4)                                                as share_spoke
from {{ ref('body_membership') }} as bm
left join body_read_counts as brc
    on brc.governing_body_id = bm.governing_body_id
left join member_spoke_counts as msc
    on msc.governing_body_id = bm.governing_body_id
   and msc.person_key = coalesce(bm.person_id, lower(trim(bm.member_name)))
