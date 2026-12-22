{{ config(
    materialized='table',
    on_schema_change='fail',
    tags=['intermediate', 'bodies', 'speakers'],
    indexes=[
      {'columns': ['video_id', 'turn_no'], 'unique': True},
      {'columns': ['body_membership_id'], 'type': 'btree'}
    ]
) }}

/*
    int_meeting_turn_roster_match (#4677): rules-only matcher linking official speaker turns
    from meeting readings to body_membership roster rows for the meeting's own government.

    Grain: one row per (video_id, turn_no) matched. PK (video_id, turn_no).
    No model, no paid call, no voiceprint. Residents are never matched (public/student/flagged
    turns are excluded before matching). Ambiguous surnames within a government stay unmatched.

    Rules (in precedence order):
      1. self_intro          - official says "my name is / I am / I'm / this is <title> <surname>"
      2. roll_call           - previous turn calls "<title> <surname>" (not "by <title> <surname>")
                               and current official/staff turn (different speaker_label) gives a
                               short roll-call reply (here, present, aye, yea, yes, nay, no, abstain, pass)
      3. chair_call          - previous turn recognizes/calls on "<title> <surname>" or ends with
                               "<title> <surname>?", and current official turn has a different speaker_label
      4. roster_speaker_name - Pass 2 heard speaker_name on an official turn matches a unique roster
                               surname (and first name, when heard), excluding clerk item-reading lines
                               that start with "<title> <surname>," or ":"
*/

with latest as (
    select video_id, transcript_id, flags
    from {{ ref('stg_meeting_pass2') }}
    where is_latest_passed
),

reading as (
    select video_id, jurisdiction_id
    from {{ ref('meeting_reading') }}
    where jurisdiction_id is not null
),

turn_raw as (
    select
        t.video_id,
        r.jurisdiction_id,
        t.turn_no,
        t.turn_id,
        coalesce(nullif(trim(t.speaker_label), ''), '?') as speaker_label,
        {{ mr_turn_role('t.role') }}                     as speaker_role,
        nullif(trim(t.speaker_name), '')                 as heard_name,
        coalesce(trim(t.turn_text), '')                  as turn_text,
        t.turn_no - row_number() over (
            partition by t.video_id, coalesce(nullif(trim(t.speaker_label), ''), '?')
            order by t.turn_no
        )                                                as run_no
    from {{ ref('stg_meeting_pass2_turn') }} as t
    join latest as l on l.video_id = t.video_id and l.transcript_id = t.transcript_id
    join reading as r on r.video_id = t.video_id
),

flag as (
    select distinct l.video_id, f.value ->> 'turn_id' as turn_id
    from latest as l
    cross join lateral jsonb_array_elements(l.flags) as f(value)
),

flagged_turn as (
    select t.video_id, t.speaker_label, t.run_no, t.speaker_role
    from turn_raw as t
    join flag as f on f.video_id = t.video_id and f.turn_id = t.turn_id
),

student_speaker as (
    select distinct video_id, speaker_label
    from turn_raw
    where speaker_role = 'student'
),

-- Same privacy exclusion as meeting_reading_turn: never match students or flagged turns/runs.
kept as (
    select t.*
    from turn_raw as t
    where not exists (
        select 1 from student_speaker as s
        where s.video_id = t.video_id and s.speaker_label = t.speaker_label
    )
      and not exists (
        select 1 from flagged_turn as f
        where f.video_id = t.video_id
          and f.speaker_label = t.speaker_label
          and (f.run_no = t.run_no or f.speaker_role not in ('official', 'staff'))
    )
),

sequenced as (
    select
        video_id,
        jurisdiction_id,
        turn_no,
        speaker_label,
        speaker_role,
        heard_name,
        turn_text,
        lag(turn_no) over (partition by video_id order by turn_no)       as prev_turn_no,
        lag(speaker_label) over (partition by video_id order by turn_no) as prev_speaker_label,
        lag(speaker_role) over (partition by video_id order by turn_no)  as prev_speaker_role,
        lag(turn_text) over (partition by video_id order by turn_no)     as prev_turn_text
    from kept
),

-- Canonical roster row per person per government, stripping generational suffixes before surname.
roster_cleaned as (
    select
        bm.body_membership_id,
        bm.jurisdiction_id,
        coalesce(bm.person_id, lower(trim(bm.member_name)))              as person_key,
        lower(split_part(
            regexp_replace(trim(bm.member_name), ',?\s+(jr|sr|ii|iii|iv|v)\.?$', '', 'i'),
            ' ',
            1
        ))                                                               as first_name,
        lower(regexp_replace(
            regexp_replace(trim(bm.member_name), ',?\s+(jr|sr|ii|iii|iv|v)\.?$', '', 'i'),
            '^.*\s+',
            ''
        ))                                                               as last_name,
        bm.is_current,
        case bm.role
            when 'mayor' then 0
            when 'president' then 1
            when 'president_pro_tem' then 2
            when 'vice_mayor' then 3
            when 'chair' then 4
            when 'vice_chair' then 5
            else 6
        end                                                              as role_rank
    from {{ ref('body_membership') }} as bm
    where bm.jurisdiction_id is not null
      and bm.member_name is not null
      and trim(bm.member_name) <> ''
),

-- Keep only surnames that map to exactly one person in that government (ambiguous -> unmatched).
unique_surname as (
    select
        jurisdiction_id,
        last_name
    from roster_cleaned
    where length(last_name) >= 3
      and last_name ~ '^[a-z''-]+$'
    group by jurisdiction_id, last_name
    having count(distinct person_key) = 1
),

roster as (
    select distinct on (rc.jurisdiction_id, rc.last_name)
        rc.jurisdiction_id,
        rc.last_name,
        rc.first_name,
        rc.body_membership_id
    from roster_cleaned as rc
    join unique_surname as u
        on u.jurisdiction_id = rc.jurisdiction_id
       and u.last_name = rc.last_name
    order by rc.jurisdiction_id, rc.last_name, rc.is_current desc, rc.role_rank, rc.body_membership_id
),

-- 1. Self-introduction on an official turn.
self_intro_match as (
    select
        s.video_id,
        s.turn_no,
        r.body_membership_id,
        1                                                                as rule_rank,
        'self_intro'::text                                               as match_rule,
        left(regexp_replace(s.turn_text, '\s+', ' ', 'g'), 200)          as evidence_text
    from sequenced as s
    join roster as r on r.jurisdiction_id = s.jurisdiction_id
    where s.speaker_role = 'official'
      and s.turn_text ~* (
          '\y(my\s+name\s+is|i\s+am|i''m|this\s+is)\s+'
          || '(mayor|councilor|council\s+member|councilmember|councilman|councilwoman'
          || '|president\s+pro\s+tem(pore)?|council\s+president|president|vice\s+mayor'
          || '|commissioner|supervisor|alderman|alderwoman)\s+'
          || '([a-z]+\s+)?' || r.last_name || '\y'
      )
),

-- 2. Roll-call / vote-call prompt followed immediately by a short answer from a different official/staff turn.
roll_call_match as (
    select
        s.video_id,
        s.turn_no,
        r.body_membership_id,
        2                                                                as rule_rank,
        'roll_call'::text                                                as match_rule,
        left(
            regexp_replace(right(s.prev_turn_text, 140), '\s+', ' ', 'g')
            || ' -> '
            || regexp_replace(s.turn_text, '\s+', ' ', 'g'),
            200
        )                                                                as evidence_text
    from sequenced as s
    join roster as r on r.jurisdiction_id = s.jurisdiction_id
    where s.prev_turn_no is not null
      and s.turn_no = s.prev_turn_no + 1
      and s.prev_speaker_role in ('official', 'staff')
      and s.speaker_role in ('official', 'staff')
      and s.speaker_label <> s.prev_speaker_label
      and s.turn_text ~* '^\s*(here|present|aye|yea|yes|nay|no|abstain|pass|i\s+am)\y[\s.,!]*$'
      and s.prev_turn_text ~* (
          '(mayor|councilor|council\s+member|councilmember|councilman|councilwoman'
          || '|president\s+pro\s+tem(pore)?|council\s+president|president|vice\s+mayor'
          || '|commissioner|supervisor|alderman|alderwoman|mr\.?|ms\.?|mrs\.?)\s+'
          || '([a-z]+\s+)?' || r.last_name || '\s*[?.!,]*\s*$'
      )
      -- Exclude "moved and second by Ms. X" style phrasing where X moved the item rather than answering roll.
      and s.prev_turn_text !~* (
          '\yby\s+(the\s+)?'
          || '(mayor|councilor|council\s+member|councilmember|councilman|councilwoman'
          || '|president\s+pro\s+tem(pore)?|council\s+president|president|vice\s+mayor'
          || '|commissioner|supervisor|alderman|alderwoman|mr\.?|ms\.?|mrs\.?)\s+'
          || '([a-z]+\s+)?' || r.last_name || '\y'
      )
),

-- 3. Chair recognition or direct end-of-turn question addressed to the member.
chair_call_match as (
    select
        s.video_id,
        s.turn_no,
        r.body_membership_id,
        3                                                                as rule_rank,
        'chair_call'::text                                               as match_rule,
        left(
            regexp_replace(right(s.prev_turn_text, 120), '\s+', ' ', 'g')
            || ' -> '
            || regexp_replace(left(s.turn_text, 60), '\s+', ' ', 'g'),
            200
        )                                                                as evidence_text
    from sequenced as s
    join roster as r on r.jurisdiction_id = s.jurisdiction_id
    where s.prev_turn_no is not null
      and s.turn_no = s.prev_turn_no + 1
      and s.prev_speaker_role in ('official', 'staff')
      and s.speaker_role = 'official'
      and s.speaker_label <> s.prev_speaker_label
      and (
          s.prev_turn_text ~* (
              '\y(recogniz(e|es|ing)|recognis(e|es|ing)|turn(ing)?\s+(it\s+)?over\s+to'
              || '|hear\s+from|call\s+on|go\s+to|yield\s+to|back\s+to'
              || '|floor\s+(is\s+yours|goes\s+to)|question(s)?\s+(from|for)'
              || '|comment(s)?\s+from|starting\s+with|beginning\s+with|let''s\s+go\s+to)\s+(the\s+)?'
              || '(mayor|councilor|council\s+member|councilmember|councilman|councilwoman'
              || '|president\s+pro\s+tem(pore)?|council\s+president|president|vice\s+mayor'
              || '|commissioner|supervisor|alderman|alderwoman|mr\.?|ms\.?|mrs\.?)\s+'
              || '([a-z]+\s+)?' || r.last_name || '\y'
          )
          or s.prev_turn_text ~* (
              '(^|[.!?]\s+|,\s*)'
              || '(mayor|councilor|council\s+member|councilmember|councilman|councilwoman'
              || '|president\s+pro\s+tem(pore)?|council\s+president|president|vice\s+mayor'
              || '|commissioner|supervisor|alderman|alderwoman|mr\.?|ms\.?|mrs\.?)\s+'
              || '([a-z]+\s+)?' || r.last_name || '\s*\?\s*$'
          )
      )
),

-- 4. Pass 2 heard speaker_name on an official turn matching a unique roster surname (+ first name when heard).
speaker_name_norm as (
    select
        s.video_id,
        s.jurisdiction_id,
        s.turn_no,
        s.turn_text,
        s.heard_name,
        btrim(regexp_replace(
            regexp_replace(
                lower(s.heard_name),
                '^(mayor|councilor|council\s+member|councilmember|councilman|councilwoman'
                || '|president\s+pro\s+tem(pore)?|council\s+president|president|vice\s+mayor'
                || '|commissioner|supervisor|alderman|alderwoman|mr\.?|ms\.?|mrs\.?)\s+',
                ''
            ),
            ',?\s+(jr|sr|ii|iii|iv|v)\.?$',
            ''
        ))                                                               as cleaned_name
    from sequenced as s
    where s.speaker_role = 'official'
      and s.heard_name is not null
),

speaker_name_match as (
    select
        sn.video_id,
        sn.turn_no,
        r.body_membership_id,
        4                                                                as rule_rank,
        'roster_speaker_name'::text                                      as match_rule,
        left('[speaker_name=' || sn.heard_name || '] ' || regexp_replace(sn.turn_text, '\s+', ' ', 'g'), 200)
                                                                         as evidence_text
    from speaker_name_norm as sn
    join roster as r on r.jurisdiction_id = sn.jurisdiction_id
    where (
        sn.cleaned_name = r.last_name
        or (
            sn.cleaned_name ~ '^[a-z''-]+\s+[a-z''-]+$'
            and split_part(sn.cleaned_name, ' ', 1) = r.first_name
            and regexp_replace(sn.cleaned_name, '^.*\s+', '') = r.last_name
        )
    )
      -- Exclude clerk/chair turns reading an agenda item aloud ("Councilman Faile, approval of...").
      and sn.turn_text !~* (
          '^\s*(mayor|councilor|council\s+member|councilmember|councilman|councilwoman'
          || '|president\s+pro\s+tem(pore)?|council\s+president|president|vice\s+mayor'
          || '|commissioner|supervisor|alderman|alderwoman|mr\.?|ms\.?|mrs\.?)\s+'
          || '([a-z]+\s+)?' || r.last_name || '\s*[,:]'
      )
),

all_matches as (
    select * from self_intro_match
    union all
    select * from roll_call_match
    union all
    select * from chair_call_match
    union all
    select * from speaker_name_match
)

select distinct on (video_id, turn_no)
    video_id::text            as video_id,
    turn_no::integer          as turn_no,
    body_membership_id::text  as body_membership_id,
    match_rule::text          as match_rule,
    evidence_text::text       as evidence_text
from all_matches
order by video_id, turn_no, rule_rank, body_membership_id
