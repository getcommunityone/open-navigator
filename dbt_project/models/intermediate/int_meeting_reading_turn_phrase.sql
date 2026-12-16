{{ config(materialized='table', tags=['meeting_reading', 'privacy']) }}

/*
    The place, business and project names a transcript turn may show in full (#3357). One row per (video_id, turn_id)
    that has at least one, from the turn's own mentions (stg_meeting_mention, #3264). phrase_alt is a regex alternation,
    longest first, that meeting_reading_turn sets aside before its name scan and puts back after it
    (macros/meeting_reading_turn_filter.sql, mr_hide_phrases). Internal, never published.

    WHOLE PHRASES, NOT WORDS. "Johnson Park" in a turn frees those two words together, there and nowhere else, so "my
    neighbor Johnson" is still masked.

    WHICH MENTIONS COUNT
      * found by a rule or the gazetteer, never an NER guess, which can take a person for a place;
      * places, organizations and projects of two words or more (a government's one-word name is already allowed by the
        name filter); a one-word organization only from the gazetteer ("Starbucks");
      * a road only when an official or staff member said it: a resident's own street stays masked (AGENTS.md: no precise
        home location);
      * from anyone else, no church, school, college, hospital or clinic: it can tell where a resident worships, studies
        or is treated.
    WHICH ARE LEFT OUT, because the phrase can be a person
      * one with a person's given name before its last word ("Susan Park", "Donald Smith Company"). A given name is a
        word at least 3 officials have as a first name, and more have first than last (person_government): "Johnson" and
        "Jackson" are not;
      * one that holds, or sits inside, a full name the meeting's mentions tagged as a person;
      * one that holds a word of any speaker's heard name, whatever the role (civic words aside).

    PK : (video_id, turn_id)
*/

with latest as (
    select video_id, transcript_id
    from {{ ref('stg_meeting_pass2') }}
    where is_latest_passed
    group by video_id, transcript_id
),

turn as (
    select
        t.video_id,
        t.turn_id,
        t.turn_text,
        nullif(trim(t.speaker_name), '')                               as speaker_name,
        -- a speaker who gave a home address is a resident, whatever the read called them (#4085)
        (coalesce(ga.role, {{ mr_turn_role('t.role') }}) in ('official', 'staff')) as is_official_voice
    from {{ ref('stg_meeting_pass2_turn') }} as t
    join latest as l on l.video_id = t.video_id and l.transcript_id = t.transcript_id
    left join {{ ref('int_meeting_turn_gave_address') }} as ga on ga.video_id = t.video_id and ga.turn_id = t.turn_id
),

mention as (
    select
        mm.video_id, mm.turn_id, mm.mention_kind, mm.match_method,
        trim(mm.mention_text) as phrase,
        regexp_split_to_array(lower(trim(mm.mention_text)), '[^[:alpha:]''’]+') as words
    from {{ ref('stg_meeting_mention') }} as mm
    join latest as l on l.video_id = mm.video_id and l.transcript_id = mm.transcript_id
    where nullif(trim(mm.mention_text), '') is not null
),

official_name as (
    select
        lower(split_part(trim(full_name), ' ', 1))            as first_word,
        lower(regexp_replace(trim(full_name), '^.*\s', ''))   as last_word
    from (select distinct full_name from {{ ref('person_government') }} where full_name ~ '\S\s+\S') as p
),

given_name as (
    select f.first_word as word
    from (select first_word, count(*) as n from official_name group by first_word) as f
    left join (select last_word, count(*) as n from official_name group by last_word) as l
        on l.last_word = f.first_word
    where f.n >= 3 and f.n > coalesce(l.n, 0)
),

person_phrase as (
    select distinct video_id, lower(phrase) as name
    from mention
    where mention_kind = 'person' and phrase ~ '\S\s+\S'
),

heard_word as (
    select distinct t.video_id, w.word
    from turn as t
    cross join lateral regexp_split_to_table(lower(t.speaker_name), '[^[:alpha:]''’]+') as w(word)
    where t.speaker_name is not null
      and length(w.word) > 1
      and w.word <> all (array[{{ (mr_civic_words() + mr_run_proof_words()) | map('tojson') | join(',') | replace('"', "'") }}])
),

candidate as (
    select m.video_id, m.turn_id, m.phrase, m.words
    from mention as m
    join turn as t on t.video_id = m.video_id and t.turn_id = m.turn_id
    where position(m.phrase in t.turn_text) > 0
      and m.phrase ~ '^[[:upper:]]'
      -- "Reverend Dr. King", "Greater St. John": a title or a saint, not a Drive or a Street
      and m.phrase !~ '\m(Dr|St)\.?$'
      and (
            (m.mention_kind in ('place', 'organization', 'project')
             and m.match_method in ('pattern', 'gazetteer')
             and (m.phrase ~ '\S\s+\S' or (m.mention_kind = 'organization' and m.match_method = 'gazetteer'))
             -- a whole government name is the name filter's own business ("Phil Campbell" is a town and a person)
             and not (m.mention_kind = 'place' and m.match_method = 'gazetteer'))
         or (m.mention_kind = 'road_address' and m.match_method in ('pattern', 'gazetteer') and t.is_official_voice)
      )
      and (
            t.is_official_voice
         or m.phrase !~* '\m(church|chapel|temple|mosque|synagogue|ministry|ministries|parish|school|academy|college|university|campus|hospital|clinic|medical|health|rehab|rehabilitation|hospice)\M'
      )
),

safe as (
    select distinct c.video_id, c.turn_id, c.phrase
    from candidate as c
    where not exists (
        select 1
        from unnest(c.words[1:greatest(cardinality(c.words) - 1, 1)]) as w(word)
        join given_name as g on g.word = w.word
    )
      and not exists (
        select 1 from person_phrase as p
        where p.video_id = c.video_id
          and (position(p.name in lower(c.phrase)) > 0 or position(lower(c.phrase) in p.name) > 0)
    )
      and not exists (
        select 1 from heard_word as h where h.video_id = c.video_id and h.word = any (c.words)
    )
)

select
    video_id::text                                             as video_id,
    turn_id::text                                              as turn_id,
    count(*)::integer                                          as n_phrases,
    string_agg(
        regexp_replace(regexp_replace(phrase, '([^[:alnum:][:space:]])', '\\\1', 'g'), '\s+', '\\s+', 'g'),
        '|' order by length(phrase) desc, phrase
    )::text                                                    as phrase_alt
from safe
group by video_id, turn_id
