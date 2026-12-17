{{ config(materialized='table', tags=['meeting_reading', 'privacy']) }}

/*
    Who gave a home address at the microphone (#4085; owner, 2026-12-16: an address marks a resident, "I live in District
    2" doesn't). One row per turn, in the transcript the latest passed read used, that belongs to a speaker who gave
    one. role is the speaker's role after the check: public when the read called them anything else.

    WHY. For a meeting read from audio the role is the model's own judgement. It sometimes puts a resident under the
    chair's voice label, so the resident's side is not counted as a resident's, and their words get the looser name rules
    an official's get. OpenPublica transcripts already have this rule (llm.openpublica.turns.apply_role_rules).

    AN ADDRESS IS
      * 'home': "I live at 12 ...", "I reside in ... County, 12 ... Road", "resident of 12 ... Lane";
      * 'stated': a name and then an address ("My name is Jane Doe, 12 ... Street"), or "my address is 12 ...". Not when
        the turn sounds like business (a suite, a firm, an attorney, an engineer, an applicant, "on behalf of").
    Never an address alone: staff and chairs read out property addresses all evening. Never a district, a
    neighbourhood, a town or a street with no number.

    WHOSE ROLE CHANGES. A speaker the read called official, staff or nothing, unless they
      * give a title or public job with their name ("I'm the assistant city attorney"), or
      * have a surname on the current roster of the meeting's own government (person_government).
    Only their stretch at the microphone changes, never the whole voice label: from the turn with the address (or the
    name, up to two turns before) to the end of the unbroken run of turns, for at most 5 minutes, or until the chair is
    heard again under the same label ("all in favor", "next speaker").

    PRIVACY (AGENTS.md): only the fact that an address was given is kept, never the address. Internal, not published.

    PK : (video_id, turn_id)
*/

{#- case-sensitive, so "a 45 minute drive" is no address -#}
{%- set address -%}\m[0-9]{1,5}[,.]?\s+(?:[A-Z0-9][A-Za-z0-9''’]*\.?\s+){1,4}(?:Street|St|Road|Rd|Avenue|Ave|Drive|Dr|Lane|Ln|Boulevard|Blvd|Court|Ct|Way|Circle|Cir|Highway|Hwy|Parkway|Pkwy|Place|Pl|Terrace|Trail|Loop|Cove|Trace)\M{%- endset -%}
{%- set filler -%}(?:(?:um|uh|and|the|my|i|I|is|at|live|address|am|here|Um|Uh)[,.]?\s+){0,5}{%- endset -%}
{%- set home_re -%}\m[IW]e?\s+(?:(?:also|currently|still|now|do|um|uh),?\s+)*(?:live|reside|stay)\s+(?:(?:over|out|right|here|down)\s+)?(?:at\s+[0-9]|(?:at|on|in)\s+[^.?!]{0,40}{{ address }})|\m(?:[Rr]esident|[Hh]ome\s?owner)\s+(?:at|of)\s+{{ address }}|\m[Mm]y\s+home\s+address\s+(?:is\s+)?[0-9]{%- endset -%}
{#- case-insensitive -#}
{%- set my_address_re -%}\mmy\s+address,?\s+(?:(?:is|um|uh),?\s+)*[0-9]{1,5}\M{%- endset -%}
{%- set business_re -%}\m(?:suite|ste|law|firm|attorney|engineers?|engineering|architects?|llc|inc|represent(?:s|ing)?|on\s+behalf|petition(?:ing|er)|applicant|developers?|development|company|construction|realty|capital|bank|partners|group|our\s+address|rezon(?:e|ing))\M{%- endset -%}
{#- case-sensitive: a name is capitalised words -#}
{%- set name_re -%}(?:[Mm]y\s+name(?:\s+is|[''’]s)|[Nn]ame\s+is|I[''’]m|I\s+am)\s+(?:(?:um|uh|Dr|Mr|Mrs|Ms)[,.]*\s+)*([A-Z][a-zA-Z''’-]+(?:\s+[A-Z][a-zA-Z.''’-]*){1,3}){%- endset -%}
{%- set name_address_re -%}{{ name_re }}[,.]*\s+{{ filler }}{{ address }}{%- endset -%}
{%- set job_re -%}\m(?:i[''’]m|i\s+am|my\s+name\s+is|this\s+is)\M[^.?!]{0,80}\m(?:(?:city|town|county|village|township|assistant|deputy|district)\s+(?:attorney|engineer|manager|clerk|administrator|planner|commissioner)|council\s?(?:man|woman|member|or)|commissioner|mayor|alder(?:man|woman)|trustee|supervisor|superintendent|sheriff|chief\s+of|director\s+of)\M{%- endset -%}
{#- what only the chair or clerk says: the speaker's stretch ended before it -#}
{%- set chair_re -%}\m(?:next speaker|all in favor|all those in favor|entertain a motion|(?:is there|do i have|have) an? (?:motion|second)|motion (?:carries|passes)|roll call|anyone else|anybody else|signed up to speak|speak for or against|clos(?:e|ed|ing) (?:the )?public|public hearing (?:is|on))\M{%- endset %}

with latest as (
    select video_id, transcript_id
    from {{ ref('stg_meeting_pass2') }}
    where is_latest_passed
    group by video_id, transcript_id
),

turn as (
    select
        t.video_id, t.turn_id, t.turn_no, t.start_seconds, t.turn_text,
        {{ mr_turn_role('t.role') }}                                            as role_read,
        coalesce(nullif(trim(t.speaker_label), ''), '?')                        as speaker_label,
        nullif(trim(t.speaker_name), '')                                        as speaker_name,
        t.turn_no - row_number() over (
            partition by t.video_id, coalesce(nullif(trim(t.speaker_label), ''), '?') order by t.turn_no
        )                                                                       as run_no
    from {{ ref('stg_meeting_pass2_turn') }} as t
    join latest as l on l.video_id = t.video_id and l.transcript_id = t.transcript_id
),

-- only turns with a number or "home address" can match: the cheap test first
said as materialized (
    select
        t.video_id, t.turn_id, t.turn_no, t.start_seconds, t.speaker_label, t.run_no, t.speaker_name,
        case
            when t.turn_text ~ '{{ home_re }}' then 'home'
            when (t.turn_text ~* '{{ my_address_re }}' or t.turn_text ~ '{{ name_address_re }}')
                 and t.turn_text !~* '{{ business_re }}' then 'stated'
        end                                                                     as address_kind
    from turn as t
    where t.turn_text ~ '[0-9]' or t.turn_text ~* 'home address'
),

gave as (
    select distinct on (video_id, speaker_label, run_no)
        video_id, speaker_label, run_no, turn_no as address_turn_no, start_seconds as address_seconds, address_kind
    from said
    where address_kind is not null
    order by video_id, speaker_label, run_no, (address_kind = 'home') desc, turn_no
),

stretch as (
    select
        t.video_id, t.turn_id, t.turn_no, t.role_read, t.speaker_label, t.run_no, t.turn_text, t.speaker_name,
        g.address_kind, g.address_turn_no,
        substring(t.turn_text from '{{ name_re }}')                             as said_name,
        (t.turn_text ~* '{{ job_re }}')                                         as gives_job
    from gave as g
    join turn as t
        on t.video_id = g.video_id and t.speaker_label = g.speaker_label and t.run_no = g.run_no
       and t.turn_no >= g.address_turn_no - 2
       and coalesce(t.start_seconds, 0) <= coalesce(g.address_seconds, 0) + 300
),

mine as (
    select
        s.*,
        -- a turn before the address belongs to the speaker only from the one that gives their name
        bool_or(s.said_name is not null or s.turn_no >= s.address_turn_no) over (
            partition by s.video_id, s.speaker_label, s.run_no order by s.turn_no
        )
        -- and it ends when the chair is heard again under the same label
        and not bool_or(s.turn_no > s.address_turn_no and s.turn_text ~* '{{ chair_re }}') over (
            partition by s.video_id, s.speaker_label, s.run_no order by s.turn_no
        )                                                                       as is_theirs
    from stretch as s
),

roster as (
    select distinct m.video_id, lower(regexp_replace(trim(p.full_name), '^.*\s', '')) as last_name
    from {{ ref('meeting_reading') }} as m
    join {{ ref('person_government') }} as p on p.jurisdiction_id = m.jurisdiction_id
    where p.is_current and p.full_name is not null
),

speaker as (
    select
        s.video_id, s.speaker_label, s.run_no,
        bool_or(s.gives_job)                                                    as gives_job,
        bool_or(r.last_name is not null)                                        as on_roster
    from mine as s
    left join roster as r
        on r.video_id = s.video_id
       and r.last_name in (
            lower(regexp_replace(trim(coalesce(s.said_name, '')), '^.*\s', '')),
            lower(regexp_replace(trim(coalesce(s.speaker_name, '')), '^.*\s', ''))
       )
    where s.is_theirs
    group by s.video_id, s.speaker_label, s.run_no
)

select
    s.video_id::text                                                            as video_id,
    s.turn_id::text                                                             as turn_id,
    s.speaker_label::text                                                       as speaker_label,
    s.address_kind::text                                                        as address_kind,
    s.role_read::text                                                           as role_read,
    (case
        when s.role_read in ('public', 'student') or sp.gives_job or sp.on_roster then s.role_read
        else 'public'
    end)::text                                                                  as role
from mine as s
join speaker as sp using (video_id, speaker_label, run_no)
where s.is_theirs
