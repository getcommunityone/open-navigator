/*
    public.meeting_speaker_capacity - the capacity a speaker states in a meeting: resident, neighbor, business owner,
    nonprofit, advocacy group, applicant, developer, parent, veteran or other (#3390; rules in
    web_docs/docs/development/meeting-mentions.md, "Speaker capacity"). Grain: one row per (video_id, speaker_label,
    speaker_capacity), from the transcript the meeting's latest passed Pass 2 read used (the same transcript
    meeting_reading_turn serves, so evidence_turn_id is a turn of that model).

    PRIVACY (AGENTS.md "Privacy and data ethics"):
      * Only capacities whose evidence turn meeting_reading_turn serves (inner join): flagged turns, a flagged private
        speaker's turns and student turns have no row.
      * speaker_capacity is only the allowed list (accepted_values test), so no sensitive trait (health, religion, race,
        immigration status ...) can be served. `parent` keeps nothing about the child or the school.
      * speaker_org_name is kept only for business_owner, nonprofit and advocacy_group: an organization a speaker
        represents is public. For every other capacity it is null. No text, no name of a private person is here.

    Nonprofit match: the library says advocacy_group for a named group. Here it becomes `nonprofit` when the group's name,
    normalized with normalize_org_name (lower case, no punctuation, no "the" or Inc/LLC ...), equals the normalized name of
    exactly ONE IRS-registered nonprofit in mdm_organization (org_type 'nonprofit' with an EIN; org_name_norm). Zero or
    several matches keep advocacy_group and a null master_org_id. master_org_id is also set for a business_owner or nonprofit
    that matches uniquely by the same rule, so the group links to its organization page.

    When one speaker states the same capacity for two groups, a matched group wins, else the one named earliest.

    PK : meeting_speaker_capacity_id = md5(video_id|speaker_label|speaker_capacity), the capacity after the nonprofit match
    FK : (video_id, evidence_turn_id) -> meeting_reading_turn; master_org_id -> mdm_organization;
         jurisdiction_id -> jurisdictions
*/

with latest as (
    select video_id, transcript_id
    from {{ ref('stg_meeting_pass2') }}
    where is_latest_passed
),

cap as (
    select c.*
    from {{ ref('stg_meeting_speaker_capacity') }} as c
    join latest as l on l.video_id = c.video_id and l.transcript_id = c.transcript_id
),

served as (
    select c.*, t.jurisdiction_id, t.state_code, t.state
    from cap as c
    join {{ ref('meeting_reading_turn') }} as t
      on t.video_id = c.video_id and t.transcript_id = c.transcript_id and t.turn_id = c.evidence_turn_id
),

named as (
    select s.*,
           case when s.speaker_capacity in ('business_owner', 'nonprofit', 'advocacy_group', 'applicant', 'developer')
                then s.speaker_org_name end as org_name_kept
    from served as s
),

named_norm as (
    select named.*, {{ normalize_org_name('named.org_name_kept') }} as org_norm
    from named
),

distinct_orgs as (
    select distinct org_norm
    from named_norm
    where org_norm is not null
),

mdm_scoped as (
    select
        o.master_org_id,
        o.org_name_norm,
        o.state_code,
        o.org_type,
        o.ein
    from {{ ref('mdm_organization') }} as o
    join distinct_orgs as d on d.org_norm = o.org_name_norm
),

irs_nonprofit as (
    select
        o.org_name_norm,
        min(o.master_org_id) as master_org_id,
        count(*)             as n
    from mdm_scoped as o
    where o.org_type = 'nonprofit' and o.ein is not null
    group by o.org_name_norm
),

org_by_state as (
    select
        o.org_name_norm,
        o.state_code,
        min(o.master_org_id) as master_org_id,
        count(*)             as n
    from mdm_scoped as o
    where o.state_code is not null
    group by o.org_name_norm, o.state_code
),

org_national as (
    select
        o.org_name_norm,
        min(o.master_org_id) as master_org_id,
        count(*)             as n
    from mdm_scoped as o
    group by o.org_name_norm
),

matched as (
    select
        x.*,
        coalesce(
            case when n.n = 1 then n.master_org_id end,
            case when obs.n = 1 then obs.master_org_id end,
            case when onat.n = 1 then onat.master_org_id end
        ) as matched_org_id,
        case when x.speaker_capacity = 'advocacy_group' and n.n = 1 then 'nonprofit'
             else x.speaker_capacity end           as final_capacity
    from named_norm as x
    left join irs_nonprofit as n on n.org_name_norm = x.org_norm
    left join org_by_state as obs on obs.org_name_norm = x.org_norm and obs.state_code = x.state_code
    left join org_national as onat on onat.org_name_norm = x.org_norm
),

one as (
    -- one row per speaker and (final) capacity: a matched group first, then a named group, then the earliest named
    select distinct on (m.video_id, m.speaker_label, m.final_capacity) m.*
    from matched as m
    order by m.video_id, m.speaker_label, m.final_capacity,
             (m.matched_org_id is null), (m.org_name_kept is null),
             m.start_seconds nulls last, m.evidence_turn_id, m.org_key
)

select
    md5(o.video_id || '|' || o.speaker_label || '|' || o.final_capacity)::text as meeting_speaker_capacity_id,
    o.video_id::text                                  as video_id,
    o.speaker_label::text                             as speaker_label,
    o.final_capacity::text                            as speaker_capacity,
    o.org_name_kept::text                             as speaker_org_name,
    o.matched_org_id::text                            as master_org_id,
    o.evidence_turn_id::text                          as evidence_turn_id,
    o.rule::text                                      as rule,
    o.jurisdiction_id::text                           as jurisdiction_id,
    o.state_code::text                                as state_code,
    o.state::text                                     as state
from one as o
