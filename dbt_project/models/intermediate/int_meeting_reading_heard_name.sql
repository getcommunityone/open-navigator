{{ config(materialized='table', tags=['meeting_reading', 'privacy']) }}

/*
    Names the transcript heard in a meeting Pass 2 read (#3085, parent #3076). One row per video_id, from the turns of
    the transcript the latest passed read used. Role words and titles ("Mayor", "Dr.") are dropped from a heard name
    before it is used. A name heard on any turn whose role is not official or staff counts as a private person's name
    (nonofficial_*); a name heard only on official or staff turns is an official voice (official_alt), which the quote
    filter leaves alone. The *_alt columns are regex alternations (Postgres ARE) the meeting_reading_side name filter
    applies; they are internal and never published. Heard names stay whole here (bronze/gold keep the source whole);
    the filter applies the privacy rule where the quote is served.
*/

with latest as (
    select video_id, transcript_id
    from {{ ref('stg_meeting_pass2') }}
    where is_latest_passed
    group by video_id, transcript_id
),

turns as (
    -- a speaker who gave a home address is a private person, whatever the read called them (#4085)
    select t.video_id, coalesce(ga.role, t.role) as role,
           nullif(trim(t.speaker_name), '') as speaker_name
    from {{ ref('stg_meeting_pass2_turn') }} as t
    join latest as l on l.video_id = t.video_id and l.transcript_id = t.transcript_id
    left join {{ ref('int_meeting_turn_gave_address') }} as ga on ga.video_id = t.video_id and ga.turn_id = t.turn_id
),

tokens as (
    select
        t.video_id,
        t.role,
        array(
            select u.w
            from unnest(regexp_split_to_array(regexp_replace(t.speaker_name, '[.,]', ' ', 'g'), '\s+'))
                 with ordinality as u(w, i)
            where u.w <> '' and u.w <> '-'
              and lower(u.w) <> all (array[
                  'mayor', 'councilman', 'councilwoman', 'councilmember', 'councilor', 'council', 'commissioner',
                  'chair', 'chairman', 'chairwoman', 'chairperson', 'president', 'vice', 'pro', 'tem', 'director',
                  'dr', 'mr', 'mrs', 'ms', 'judge', 'sheriff', 'member', 'alderman', 'alderwoman', 'supervisor',
                  'manager', 'attorney', 'clerk', 'chief', 'captain', 'sergeant', 'officer', 'superintendent',
                  'representative', 'senator', 'rev', 'pastor', 'reverend', 'speaker', 'resident', 'citizen',
                  'public', 'unknown', 'staff', 'official', 'secretary', 'treasurer'
              ])
            order by u.i
        ) as toks
    from turns as t
    where t.speaker_name is not null
),

esc as (
    select
        video_id,
        (role is null or role not in ('official', 'staff')) as nonofficial_voice,
        toks,
        array(select regexp_replace(w, '([^[:alnum:] ])', '\\\1', 'g') from unnest(toks) as w) as etoks
    from tokens
    where cardinality(toks) >= 1
),

names as (
    select
        video_id,
        bool_or(nonofficial_voice) as nonofficial_voice,
        toks, etoks
    from esc
    group by video_id, toks, etoks
),

parts as (
    select
        video_id,
        nonofficial_voice,
        case when cardinality(toks) >= 2 then
            etoks[1] || '\s+(?:[[:alpha:]]\.?\s+)?' || etoks[cardinality(etoks)]
            || case when cardinality(toks) >= 3 then '|' || array_to_string(etoks, '\s+') else '' end
        end as full_re,
        case
            when cardinality(toks) >= 2 and length(toks[cardinality(toks)]) >= 3 then etoks[cardinality(etoks)]
            when cardinality(toks) = 1 and length(toks[1]) >= 4 and toks[1] ~ '^[[:upper:]]' then etoks[1]
        end as sur_re
    from names
)

select
    video_id::text as video_id,
    string_agg(full_re, '|') filter (where nonofficial_voice and full_re is not null)::text as nonofficial_full_alt,
    string_agg(distinct sur_re, '|') filter (where nonofficial_voice and sur_re is not null)::text as nonofficial_sur_alt,
    string_agg(full_re, '|') filter (where not nonofficial_voice and full_re is not null)::text as official_alt,
    count(*) filter (where nonofficial_voice)::integer as nonofficial_names
from parts
group by video_id
