{{ config(
    materialized='table',
    indexes=[
        {'columns': ['video_id'], 'unique': True}
    ],
    tags=['intermediate', 'meetings', 'meeting_reading']
) }}

/*
    int_meeting_reading_turn_input (#6078):
    Clock-free MD5 input fingerprint per latest passed meeting read (video_id) across every input
    that affects gold.meeting_reading_turn's rows, display names, or privacy redaction:
      - rule version literal (bump to force a full re-redaction after macro/filter changes)
      - stg_meeting_pass2: prompt_version, transcript_id, run_at, flags
      - meeting_reading: jurisdiction_id, state_code, state, video_url, body_heard, place_heard
      - stg_meeting_pass2_turn rows for (video_id, transcript_id)
      - int_meeting_turn_gave_address rows for video_id
      - int_meeting_reading_turn_phrase rows for video_id
      - int_meeting_reading_heard_name row for video_id
      - current person_government roster names for jurisdiction_id
      - jurisdictions (is_government) names for state_code

    Follows the int_meeting_passage_speaker_input (#3900) pattern so incremental builds stay
    strictly identical to a full rebuild without relying on loaded_at clock comparisons.
*/

with latest as (
    select
        l.video_id::text as video_id,
        l.prompt_version::text as prompt_version,
        l.transcript_id::text as transcript_id,
        l.run_at,
        md5(coalesce(l.flags::text, '')) as flags_hash
    from {{ ref('stg_meeting_pass2') }} as l
    where l.is_latest_passed
),

reading as (
    select
        r.video_id::text as video_id,
        r.prompt_version::text as prompt_version,
        r.jurisdiction_id::text as jurisdiction_id,
        r.state_code::text as state_code,
        md5(
            concat_ws(
                '|',
                coalesce(r.jurisdiction_id, ''),
                coalesce(r.state_code, ''),
                coalesce(r.state, ''),
                coalesce(r.video_url, ''),
                coalesce(r.body_heard, ''),
                coalesce(r.place_heard, '')
            )
        ) as reading_hash
    from {{ ref('meeting_reading') }} as r
    join latest as l
        on l.video_id = r.video_id and l.prompt_version = r.prompt_version
),

turns_hash as (
    select
        t.video_id::text as video_id,
        md5(
            string_agg(
                concat_ws(
                    '|',
                    t.turn_id,
                    coalesce(t.turn_no::text, ''),
                    coalesce(t.start_seconds::text, ''),
                    coalesce(t.speaker_label, ''),
                    coalesce(t.speaker_meeting_label, ''),
                    coalesce(t.role, ''),
                    coalesce(t.speaker_name, ''),
                    md5(coalesce(t.turn_text, ''))
                ),
                E'\n'
                order by t.turn_no, t.turn_id
            )
        ) as turns_sig
    from {{ ref('stg_meeting_pass2_turn') }} as t
    join latest as l
        on l.video_id = t.video_id and l.transcript_id = t.transcript_id
    group by t.video_id
),

addr_hash as (
    select
        ga.video_id::text as video_id,
        md5(
            string_agg(
                concat_ws('|', ga.turn_id, coalesce(ga.role, ''), coalesce(ga.role_read, '')),
                E'\n'
                order by ga.turn_id
            )
        ) as addr_sig
    from {{ ref('int_meeting_turn_gave_address') }} as ga
    group by ga.video_id
),

phrase_hash as (
    select
        p.video_id::text as video_id,
        md5(
            string_agg(
                concat_ws('|', p.turn_id, coalesce(p.phrase_alt, '')),
                E'\n'
                order by p.turn_id
            )
        ) as phrase_sig
    from {{ ref('int_meeting_reading_turn_phrase') }} as p
    group by p.video_id
),

heard_hash as (
    select
        h.video_id::text as video_id,
        md5(concat_ws('|', coalesce(h.nonofficial_full_alt, ''), coalesce(h.nonofficial_sur_alt, ''))) as heard_sig
    from {{ ref('int_meeting_reading_heard_name') }} as h
),

roster_hash as (
    select
        p.jurisdiction_id::text as jurisdiction_id,
        md5(string_agg(p.full_name, E'\n' order by p.full_name)) as roster_sig
    from {{ ref('person_government') }} as p
    where p.is_current and p.full_name is not null and p.jurisdiction_id is not null
    group by p.jurisdiction_id
),

us_state_hash as (
    select md5(coalesce(string_agg(distinct lower(trim(state_name)), E'\n' order by lower(trim(state_name))), '')) as us_state_sig
    from {{ ref('jurisdictions') }}
    where state_name is not null
),

state_allow_hash as (
    select
        j.state_code::text as state_code,
        md5(
            string_agg(
                concat_ws('|', coalesce(j.name, ''), coalesce(j.display_name, ''), coalesce(j.county_name, '')),
                E'\n'
                order by j.jurisdiction_id
            )
        ) as state_sig
    from {{ ref('jurisdictions') }} as j
    where j.is_government and j.state_code is not null
    group by j.state_code
)

select
    l.video_id::text as video_id,
    md5(
        concat_ws(
            '|',
            'v1',
            l.prompt_version,
            coalesce(l.transcript_id, ''),
            coalesce(l.run_at::text, ''),
            l.flags_hash,
            r.reading_hash,
            coalesce(th.turns_sig, ''),
            coalesce(ah.addr_sig, ''),
            coalesce(ph.phrase_sig, ''),
            coalesce(hh.heard_sig, ''),
            coalesce(rh.roster_sig, ''),
            coalesce(sh.state_sig, ''),
            uh.us_state_sig
        )
    )::text as input_hash
from latest as l
join reading as r
    on r.video_id = l.video_id and r.prompt_version = l.prompt_version
left join turns_hash as th on th.video_id = l.video_id
left join addr_hash as ah on ah.video_id = l.video_id
left join phrase_hash as ph on ph.video_id = l.video_id
left join heard_hash as hh on hh.video_id = l.video_id
left join roster_hash as rh on rh.jurisdiction_id = r.jurisdiction_id
left join state_allow_hash as sh on sh.state_code = r.state_code
cross join us_state_hash as uh
