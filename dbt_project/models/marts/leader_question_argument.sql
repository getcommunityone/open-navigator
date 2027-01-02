{{ config(materialized='table', tags=['marts', 'meetings', 'serving', 'leader_frames']) }}

/*
    public.leader_question_argument (#5940): sitting officials' spoken turns mapped at $0 API cost onto
    Boydstun-framed topic_question_reason definitions via local sentence embeddings.
    Grain: one row per (video_id, turn_id, reason_id) from each meeting's latest passed transcript.

    PRIVACY & NEUTRALITY (AGENTS.md):
      * Sitting officials only; any speaker mentioning 'candidate' is excluded.
      * Roster confirmation is strictly unique against person_government (office in government/county/school_board,
        is_current true, count(*) = 1 on (jurisdiction_id, last_name) agreeing with first name when heard, or unique
        exact full_name). Ambiguous or unheard names keep person_id null and is_roster_confirmed false.
      * Turns held back by meeting_reading_turn (text_filter = 'held_back') are excluded, and served text is preferred.

    PK : leader_question_argument_id = md5(video_id|turn_id|reason_id)
    FK : reason_id -> topic_question_reason; policy_frame_id -> policy_frame; jurisdiction_id -> jurisdictions
*/

with latest as (
    select video_id, transcript_id
    from {{ ref('stg_meeting_pass2') }}
    where is_latest_passed
),

matches as (
    select
        m.*,
        nullif(
            btrim(
                regexp_replace(
                    btrim(coalesce(m.speaker_name, '')),
                    '^(?:(?:(?:vice|interim|acting|deputy)\s+)?(?:mayor|council\s+member|councilmember|councilman|councilwoman|commissioner|chair|chairman|chairwoman|chairperson|president|alderman|alderwoman|supervisor|director|dr\.?|mr\.?|mrs\.?|ms\.?|member|judge|sheriff|trustee|rep\.?|representative|senator)(?:\s+pro\s+tem)?\s+)+',
                    '',
                    'i'
                )
            ),
            ''
        ) as speaker_name_clean
    from {{ ref('stg_official_turn_reason_match') }} as m
    join latest as l on l.video_id = m.video_id and l.transcript_id = m.transcript_id
    where lower(coalesce(m.speaker_name, '')) not like '%candidate%'
),

reading as (
    select distinct on (mr.video_id)
        mr.video_id,
        mr.jurisdiction_id,
        mr.state_code,
        mr.video_url
    from {{ ref('meeting_reading') }} as mr
    order by mr.video_id, mr.read_at desc nulls last
),

roster as (
    select
        p.jurisdiction_id,
        p.person_id,
        p.full_name,
        lower(btrim(p.full_name)) as full_name_norm,
        lower(regexp_replace(btrim(p.full_name), '^.*\s', '')) as last_name
    from {{ ref('person_government') }} as p
    where coalesce(p.is_current, true)
      and p.office in ('government', 'county', 'school_board')
      and p.full_name is not null
      and p.jurisdiction_id is not null
),

roster_unique_last as (
    select jurisdiction_id, last_name, min(person_id) as person_id, min(full_name) as full_name
    from roster
    group by jurisdiction_id, last_name
    having count(*) = 1
),

roster_unique_full as (
    select jurisdiction_id, full_name_norm, min(person_id) as person_id, min(full_name) as full_name
    from roster
    group by jurisdiction_id, full_name_norm
    having count(*) = 1
),

matched_roster as (
    select
        m.*,
        rd.jurisdiction_id,
        j.name as jurisdiction_name,
        rd.state_code,
        rd.video_url,
        t.text_filter,
        t.text as served_text,
        coalesce(rf_disp.person_id, rf.person_id, rl.person_id) as matched_person_id,
        coalesce(rf_disp.full_name, rf.full_name, rl.full_name) as matched_full_name
    from matches as m
    inner join {{ ref('meeting_reading_turn') }} as t
      on t.video_id = m.video_id
     and t.turn_id = m.turn_id
     and t.speaker_role = 'official'
     and t.text_filter <> 'held_back'
    left join reading as rd on rd.video_id = m.video_id
    left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = rd.jurisdiction_id
    left join roster_unique_full as rf_disp
      on rf_disp.jurisdiction_id = rd.jurisdiction_id
     and t.speaker_roster_confirmed
     and t.speaker_display is not null
     and rf_disp.full_name_norm = lower(btrim(t.speaker_display))
    left join roster_unique_full as rf
      on rf.jurisdiction_id = rd.jurisdiction_id
     and m.speaker_name_clean is not null
     and rf.full_name_norm = lower(m.speaker_name_clean)
    left join roster_unique_last as rl
      on rl.jurisdiction_id = rd.jurisdiction_id
     and m.speaker_name_clean is not null
     and rl.last_name = lower(regexp_replace(m.speaker_name_clean, '^.*\s', ''))
     and (
         m.speaker_name_clean !~ '^\S+\s+\S+'
         or lower(split_part(rl.full_name, ' ', 1)) = lower(split_part(m.speaker_name_clean, ' ', 1))
     )
)

select
    md5(mr.video_id || '|' || mr.turn_id || '|' || mr.reason_id)::text as leader_question_argument_id,
    mr.matched_person_id::text                                          as person_id,
    (mr.matched_person_id is not null)::boolean                         as is_roster_confirmed,
    coalesce(mr.matched_full_name, mr.speaker_name)::text               as speaker_name,
    mr.jurisdiction_id::text                                            as jurisdiction_id,
    mr.jurisdiction_name::text                                          as jurisdiction_name,
    mr.state_code::text                                                 as state_code,
    mr.video_id::text                                                   as video_id,
    mr.video_url::text                                                  as video_url,
    mr.turn_id::text                                                    as turn_id,
    mr.start_seconds::integer                                           as start_seconds,
    mr.proposition_slug::text                                           as proposition_slug,
    q.label::text                                                       as question_label,
    mr.side::text                                                       as side,
    r.reason_id::text                                                   as reason_id,
    r.label::text                                                       as reason_label,
    r.policy_frame_id::text                                             as policy_frame_id,
    pf.label::text                                                      as frame_label,
    r.everyday_frame::text                                              as everyday_frame,
    mr.match_score::double precision                                    as match_score,
    mr.margin_score::double precision                                   as margin_score,
    left(mr.served_text, 400)::text                                    as excerpt,
    mr.model_name::text                                                 as model_name,
    mr.matcher_version::text                                            as matcher_version,
    mr.matched_at::timestamptz                                          as matched_at
from matched_roster as mr
join {{ ref('topic_question_reason') }} as r on r.reason_id = mr.reason_id
join {{ ref('topic_question') }} as q on q.proposition_slug = mr.proposition_slug
join {{ ref('policy_frame') }} as pf on pf.frame_id = r.policy_frame_id
