{{ config(materialized='view') }}

/*
    intermediate.int_topic_place_reason_speaker — the side-reason tags placed at each level a topic map shows (#3566,
    #3595). Grain: one row per (meeting_reading_side_id, reason_rank, place_level). Shared by topic_place_reason (the
    counts and the card per reason) and topic_place_reason_person (the people behind each card), so both count the same
    speakers.

      * place_level: national (place_key 'US'), state (place_key = state_code) or county (place_key = the county's 5-digit
        geoid: a county government by its own geoid, a city or town by jurisdiction_county_crosswalk, as the
        question-readings API places them; a government with no county has no county row).
      * voice: resident (speaker_check resident or unclear), applicant (applicant_or_agent: the applicant, the developer or
        someone speaking for them, shown on their own line, owner 2026-12-14), or official (speaker_group = 'official',
        never mixed with residents or applicants, #5967). Public sides the classifier says are official_or_staff, and
        official sides the classifier says are resident or applicant_or_agent, are left out.
      * reason_key: the reason_id, or 'other' (a reason not on the list), or 'no_reason_given' (the speaker took the side
        in that meeting and none of their tagged sides on the question gave a reason). Off-topic tags are left out.
      * decision_context (#5982): 'vote' when the meeting has a recorded vote on the topic in meeting_reading_vote
        (excluding no_vote / unclear; matches either the question slug's prefix topic or the parent topic it sits under,
        so cross-topic questions like local-taxation.abatement and water-fluoridation.p1-fluoridate match directly
        without leaking votes onto sibling questions), else 'discussion'. Appended at column 24 so CREATE OR REPLACE VIEW
        keeps columns 1–23 intact.

    cause and moral_evaluation (#3595) come from meeting_reading_side_reason, already limited there to sides whose main
    evidence quote is served. Covers public and official speakers' for and against sides on topic_question questions.
*/

with places as (
    select distinct p.jurisdiction_id, p.jurisdiction_type, p.geoid, p.state_code, p.jurisdiction_name
    from {{ ref('topic_place_reading') }} as p
),

voted_topic_meetings as (
    select distinct v.video_id, v.topic_id as topic_id
    from {{ ref('meeting_reading_vote') }} as v
    where v.topic_id is not null
      and coalesce(v.derived_outcome, 'no_vote') not in ('no_vote', 'unclear')
),

side as (
    select
        s.meeting_reading_side_id, s.video_id, s.speaker_label, s.speaker_display, s.speaker_group, s.video_url,
        s.proposition_slug, s.side, s.state_code, s.person_id, pl.jurisdiction_name,
        case
            when pl.jurisdiction_type = 'county' then pl.geoid
            when pl.jurisdiction_type in ('city', 'town', 'municipality') then x.county_fips
        end as county_key,
        case
            when exists (
                select 1 from voted_topic_meetings as vm
                where vm.video_id = s.video_id and vm.topic_id in (s.topic_id, q.topic_id)
            ) then 'vote'
            else 'discussion'
        end as decision_context
    from {{ ref('meeting_reading_side') }} as s
    join {{ ref('topic_question') }} as q on q.proposition_slug = s.proposition_slug
    left join places as pl on pl.jurisdiction_id = s.jurisdiction_id
    left join {{ ref('jurisdiction_county_crosswalk') }} as x on x.geoid = pl.geoid and x.state_code = pl.state_code
    where s.speaker_group in ('public', 'official') and s.side in ('for', 'against')
),

speaker_org as (
    select distinct on (c.video_id, c.speaker_label)
        c.video_id,
        c.speaker_label,
        c.speaker_org_name,
        case c.speaker_capacity
            when 'business_owner' then 'owner'
            when 'developer' then 'developer'
            when 'applicant' then 'applicant'
            else 'representative'
        end as representative_role,
        c.master_org_id
    from {{ ref('meeting_speaker_capacity') }} as c
    where c.speaker_org_name is not null
      and c.speaker_capacity in ('business_owner', 'applicant', 'developer', 'nonprofit', 'advocacy_group')
    order by
        c.video_id,
        c.speaker_label,
        (c.master_org_id is null),
        case c.speaker_capacity
            when 'business_owner' then 1
            when 'applicant' then 2
            when 'developer' then 3
            when 'nonprofit' then 4
            else 5
        end
),

tagged as (
    select
        s.meeting_reading_side_id, s.video_id, s.speaker_label, s.speaker_display, s.video_url,
        s.proposition_slug, s.side, s.state_code, s.jurisdiction_name, s.county_key,
        r.reason_rank, r.reason_kind, r.reason_id, r.evidence_quote_served, r.evidence_start_seconds, r.list_version,
        r.cause, r.moral_evaluation,
        case
            when s.speaker_group = 'official' then 'official'
            when r.speaker_check = 'applicant_or_agent' then 'applicant'
            else 'resident'
        end as voice,
        s.decision_context,
        case when s.speaker_group = 'official' then s.person_id end as person_id,
        case when s.speaker_group <> 'official' then coalesce(r.representing_organization, cap.speaker_org_name) end as representing_organization,
        case when s.speaker_group <> 'official' then coalesce(r.representative_role, cap.representative_role) end as representative_role,
        case when s.speaker_group <> 'official' then coalesce(r.master_org_id, cap.master_org_id) end as master_org_id
    from side as s
    join {{ ref('meeting_reading_side_reason') }} as r on r.meeting_reading_side_id = s.meeting_reading_side_id
    left join speaker_org as cap on cap.video_id = s.video_id and cap.speaker_label = s.speaker_label
    where r.reason_kind <> 'off_topic'
      and (
          (s.speaker_group = 'public' and r.speaker_check <> 'official_or_staff')
          or (s.speaker_group = 'official' and r.speaker_check not in ('resident', 'applicant_or_agent'))
      )
),

-- a speaker in a meeting is "no reason given" on a question and side only when none of their tagged sides gave one
speaker_gave as (
    select video_id, speaker_label, proposition_slug, side, voice, decision_context,
           bool_or(reason_kind in ('reason', 'other')) as gave
    from tagged
    group by 1, 2, 3, 4, 5, 6
),

keyed as (
    select
        t.*,
        case when t.reason_kind = 'reason' then t.reason_id else t.reason_kind end as reason_key
    from tagged as t
    join speaker_gave as g
        on g.video_id = t.video_id and g.speaker_label = t.speaker_label and g.proposition_slug = t.proposition_slug
       and g.side = t.side and g.voice = t.voice and g.decision_context = t.decision_context
    where t.reason_kind in ('reason', 'other') or not g.gave
)

select
    k.meeting_reading_side_id, k.video_id, k.speaker_label, k.speaker_display, k.video_url,
    k.proposition_slug, k.side, k.state_code, k.jurisdiction_name, k.county_key,
    k.reason_rank, k.reason_kind, k.reason_id, k.evidence_quote_served, k.evidence_start_seconds, k.list_version,
    k.cause, k.moral_evaluation, k.voice, k.reason_key,
    'national'::text as place_level, 'US'::text as place_key, null::text as place_state,
    k.decision_context::text as decision_context,
    k.person_id::text as person_id,
    k.representing_organization::text as representing_organization,
    k.representative_role::text as representative_role,
    k.master_org_id::text as master_org_id
from keyed as k
union all
select
    k.meeting_reading_side_id, k.video_id, k.speaker_label, k.speaker_display, k.video_url,
    k.proposition_slug, k.side, k.state_code, k.jurisdiction_name, k.county_key,
    k.reason_rank, k.reason_kind, k.reason_id, k.evidence_quote_served, k.evidence_start_seconds, k.list_version,
    k.cause, k.moral_evaluation, k.voice, k.reason_key,
    'state', k.state_code, k.state_code,
    k.decision_context::text,
    k.person_id::text,
    k.representing_organization::text,
    k.representative_role::text,
    k.master_org_id::text
from keyed as k where k.state_code is not null
union all
select
    k.meeting_reading_side_id, k.video_id, k.speaker_label, k.speaker_display, k.video_url,
    k.proposition_slug, k.side, k.state_code, k.jurisdiction_name, k.county_key,
    k.reason_rank, k.reason_kind, k.reason_id, k.evidence_quote_served, k.evidence_start_seconds, k.list_version,
    k.cause, k.moral_evaluation, k.voice, k.reason_key,
    'county', k.county_key, k.state_code,
    k.decision_context::text,
    k.person_id::text,
    k.representing_organization::text,
    k.representative_role::text,
    k.master_org_id::text
from keyed as k where k.county_key is not null
