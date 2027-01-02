{%- set full_scan = (not is_incremental()) or var('full_run', false) -%}
{{ config(
    pre_hook=[
        "{% if is_incremental() and not var('full_run', false) %}delete from {{ this }} as t where not exists (select 1 from {{ ref('stg_meeting_pass2') }} as l where l.is_latest_passed and l.video_id = t.video_id and l.prompt_version = t.prompt_version and l.transcript_id = t.transcript_id){% endif %}"
    ]
) }}
/*
    public.meeting_reading_turn — the speaker-turn transcript of a meeting Claude Pass 2 read, for the meeting page
    (#3090 part 2, data #3076, privacy #3085). Grain: one row per (video_id, turn_id), from the transcript the meeting's
    latest passed read used (meeting_reading). turn_id is Pass 2's T1, T2 ... time-order number.

    end_seconds is the next turn's start in the whole transcript (before anything is left out); null for the last turn.

    PRIVACY (AGENTS.md "Privacy and data ethics"), in this order:
      1. Left out (no row):
         * a turn Pass 2 flagged (possible minor, student, a speaker's own illness or personal case);
         * the rest of the same speaker's unbroken run of turns around a flagged turn (one person's words are split into
           sentence turns);
         * every turn of a speaker who is not official or staff and was flagged on any turn (as meeting_reading_side
           drops a flagged speaker's sides);
         * every turn of a speaker (speaker_label) Pass 2 gave the role 'student' on any turn.
      2. speaker_display: an official or staff speaker's roster name, only when the heard surname matches exactly one
         current person_government row of the meeting's own government (and a heard first name agrees); anyone else "First
         L." when a first and last name were heard, else null. The same rule as meeting_reading_side.
      3. text goes through the quote name filter (macros/meeting_reading_name_filter.sql): contact details scrubbed, names
         the transcript heard for private people cut to "First L.", then the ALLOWLIST scan. Since #3191 the capitalised
         words it can't prove safe (an unsafe run, or a name chain such as "Lee, Henry") are replaced by "[name]" and the
         rest of the turn is served (text_filter 'redacted'); the redacted text must pass the same check again. A turn is
         held back whole (text null, 'held_back') only when the filter can't tell which words are the name (all caps, a
         lower-case "i", lookalike letters, "my name is" before a lower-case word) or the re-check fails. An official's
         turn may also hold the meeting's roster and heard official names. Since #3357 a place, business or project name
         the extractor found in this very turn is set aside whole before the scan and put back after it, so "River Run
         Park" is served, not "[name]", while a lone "Johnson" stays masked even beside "Johnson Park"
         (int_meeting_reading_turn_phrase says which phrases count). The raw turn text is not in this model (it stays
         in bronze).
    speaker_meeting_label (#3396) is the meeting-wide label (S1, S2 ...) the text-cue stitch gave the slice-local
    speaker_label, by names heard and roles only (never voice); null without a speaker map. speaker_label stays for audit.
    speaker_role is the role Pass 2 gave the speaker (official, staff, public, or unknown for anything else), except that
    a speaker who gives a home address, with no title and not on the roster, is public (#4085,
    int_meeting_turn_gave_address). No trait is inferred.

    SOURCE: video_id and video_url point to the recording; transcript_id and loaded_at say which transcript and when it
    reached bronze (AGENTS.md, context).

    PK : (video_id, turn_id)
    FK : (video_id, prompt_version) -> meeting_reading (its primary key is the pair); jurisdiction_id -> jurisdictions
*/

with
{% if not full_scan %}
existing_videos as (
    select
        video_id,
        max(loaded_at) as max_loaded_at,
        min(jurisdiction_id) as jurisdiction_id
    from {{ this }}
    group by video_id
),

dirty_turns as (
    select t.video_id, max(t.loaded_at) as max_loaded_at
    from {{ ref('stg_meeting_pass2_turn') }} as t
    join {{ ref('stg_meeting_pass2') }} as l
        on l.is_latest_passed and l.video_id = t.video_id and l.transcript_id = t.transcript_id
    group by t.video_id
),

changed_videos as (
    select l.video_id
    from {{ ref('stg_meeting_pass2') }} as l
    left join existing_videos as ex on ex.video_id = l.video_id
    left join dirty_turns as dt on dt.video_id = l.video_id
    left join {{ ref('meeting_reading') }} as mr
        on mr.video_id = l.video_id and mr.prompt_version = l.prompt_version
    where l.is_latest_passed
      and (
          ex.video_id is null
          or dt.max_loaded_at > ex.max_loaded_at
          or mr.loaded_at > ex.max_loaded_at
          or mr.jurisdiction_id is distinct from ex.jurisdiction_id
      )
),
{% endif %}

latest as (
    select video_id, prompt_version, transcript_id, flags
    from {{ ref('stg_meeting_pass2') }}
    where is_latest_passed
    {% if not full_scan %}
      and video_id in (select video_id from changed_videos)
    {% endif %}
),

turn as (
    select
        t.video_id,
        l.prompt_version,
        t.transcript_id,
        t.turn_id,
        t.turn_no,
        t.start_seconds,
        lead(t.start_seconds) over (partition by t.video_id order by t.turn_no) as next_start,
        coalesce(nullif(trim(t.speaker_label), ''), '?')                        as speaker_label,
        t.speaker_meeting_label,
        coalesce(ga.role, {{ mr_turn_role('t.role') }})                         as speaker_role,
        -- the read called them an official: their voice label may be the chair's, so only their own turns follow them
        coalesce(ga.role_read in ('official', 'staff') and ga.role = 'public', false) as role_corrected,
        nullif(trim(t.speaker_name), '')                                        as heard_name,
        t.turn_text,
        t.loaded_at,
        -- one speaker's unbroken run of turns (islands on turn_no)
        t.turn_no - row_number() over (
            partition by t.video_id, coalesce(nullif(trim(t.speaker_label), ''), '?') order by t.turn_no
        )                                                                       as run_no
    from {{ ref('stg_meeting_pass2_turn') }} as t
    join latest as l on l.video_id = t.video_id and l.transcript_id = t.transcript_id
    left join {{ ref('int_meeting_turn_gave_address') }} as ga on ga.video_id = t.video_id and ga.turn_id = t.turn_id
),

flag as (
    select distinct l.video_id, f.value ->> 'turn_id' as turn_id
    from latest as l
    cross join lateral jsonb_array_elements(l.flags) as f(value)
),

flagged_turn as (
    select t.video_id, t.turn_id, t.speaker_label, t.run_no, t.speaker_role, t.role_corrected
    from turn as t
    join flag as f on f.video_id = t.video_id and f.turn_id = t.turn_id
),

student_speaker as (
    select distinct video_id, speaker_label from turn where speaker_role = 'student'
),

kept as (
    select t.*
    from turn as t
    where not exists (
        select 1 from student_speaker as s where s.video_id = t.video_id and s.speaker_label = t.speaker_label
    )
      and not exists (
        select 1 from flagged_turn as f
        where f.video_id = t.video_id
          and f.speaker_label = t.speaker_label
          and (
                f.run_no = t.run_no
                -- a resident found under the chair's label (#4085) takes out their own turns, not the chair's
                or (f.speaker_role not in ('official', 'staff') and (not f.role_corrected or t.role_corrected))
          )
    )
),

reading as (
    select video_id, prompt_version, jurisdiction_id, state_code, state, video_url, body_heard, place_heard
    from {{ ref('meeting_reading') }}
),

roster_unique as (
    select jurisdiction_id, last_name, min(full_name) as full_name
    from (
        select
            p.jurisdiction_id,
            lower(regexp_replace(trim(p.full_name), '^.*\s', '')) as last_name,
            p.full_name
        from {{ ref('person_government') }} as p
        where p.is_current and p.full_name is not null and p.jurisdiction_id is not null
    ) as r
    group by jurisdiction_id, last_name
    having count(*) = 1
),

heard as (
    select * from {{ ref('int_meeting_reading_heard_name') }}
),

-- words an OFFICIAL turn may hold besides the allowlist (#3162): the meeting's roster names, the names heard on the
-- official and staff turns and a resident's first name (the heard-name cut leaves "Jane D."), plus the letters
roster_words as (
    select p.jurisdiction_id, array_agg(distinct w.word) as words
    from {{ ref('person_government') }} as p
    cross join lateral regexp_split_to_table(lower(p.full_name), '[^[:alpha:]''’]+') as w(word)
    where p.is_current and p.full_name is not null and p.jurisdiction_id is not null and w.word <> ''
    group by p.jurisdiction_id
),

heard_words as (
    select t.video_id, array_agg(distinct w.word) as words
    from turn as t
    cross join lateral regexp_split_to_table(lower(coalesce(t.heard_name, '')), '[^[:alpha:]''’]+') with ordinality as w(word, n)
    where w.word <> '' and (t.speaker_role in ('official', 'staff') or w.n = 1)
    group by t.video_id
),

{{ mr_state_allow_ctes() }},

civic as (
    select array[{{ mr_civic_words() | map('tojson') | join(',') | replace('"', "'") }}]::text[] as words
),

-- per meeting: the allowlist and the official extras, built once
meeting_words_base as (
    select
        r.video_id,
        sa.names as safe_names,
        (
            coalesce(sa.words, array[]::text[]) || c.words
            || regexp_split_to_array(lower(coalesce(r.body_heard, '') || ' ' || coalesce(r.place_heard, '')), '[^[:alpha:]''’]+')
        ) as safe_words,
        (
            coalesce(rw.words, array[]::text[]) || coalesce(hw.words, array[]::text[])
            || array['a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z']
        ) as official_extra_words
    from reading as r
    cross join civic as c
    left join state_allow as sa on sa.state_code = r.state_code
    left join roster_words as rw on rw.jurisdiction_id = r.jurisdiction_id
    left join heard_words as hw on hw.video_id = r.video_id
),

meeting_words as materialized (
    select b.*, b.safe_words || b.official_extra_words as official_words
    from meeting_words_base as b
),

shown as (
    select
        k.*,
        r.jurisdiction_id, r.state_code, r.state, r.video_url, r.body_heard, r.place_heard,
        (k.speaker_role in ('official', 'staff'))                       as is_official_voice,
        ru.full_name                                                    as roster_name,
        {{ mr_first_last('k.heard_name') }}                             as first_last,
        {{ mr_scrub('k.turn_text') }}                                   as text_scrubbed,
        h.nonofficial_full_alt,
        h.nonofficial_sur_alt
    from kept as k
    join reading as r on r.video_id = k.video_id and r.prompt_version = k.prompt_version
    left join heard as h on h.video_id = k.video_id
    left join roster_unique as ru
        on ru.jurisdiction_id = r.jurisdiction_id
       and ru.last_name = lower(regexp_replace(trim(coalesce(k.heard_name, '')), '^.*\s', ''))
       and k.speaker_role in ('official', 'staff')
       -- when a first name was heard it must agree with the roster's, so a surname alone never gives a full name
       and (
            k.heard_name !~ '^\S+\s+\S+'
            or lower(split_part(ru.full_name, ' ', 1)) = lower(split_part(k.heard_name, ' ', 1))
       )
),

-- materialized (#3229): the turns are fixed here, before the per-meeting word arrays join in. Inlined, the planner
-- hashed every turn together with its meeting's arrays (tens of kB a row), which wrote over 5 GB of temp files at
-- 175k turns and hit temp_file_limit. Materialized, the join below reads each meeting's arrays from its one row.
cut as materialized (
    select
        s.*,
        {{ mr_cut_heard_names('s.text_scrubbed', 's.nonofficial_full_alt', 's.nonofficial_sur_alt') }} as text_cut,
        p.phrase_alt
    from shown as s
    left join {{ ref('int_meeting_reading_turn_phrase') }} as p on p.video_id = s.video_id and p.turn_id = s.turn_id
),

-- the turn's own place, business and project names, set aside whole while the name scan reads the rest (#3357)
hidden as materialized (
    select c.*, {{ mr_hide_phrases('c.text_cut', 'c.phrase_alt') }} as text_hidden
    from cut as c
),

-- materialized: the redaction runs once per turn, not once per use of text_redacted below
redacted as materialized (
    select
        c.*,
        case when nullif(trim(coalesce(c.turn_text, '')), '') is not null then
            {{ mr_turn_text_redact('c.text_hidden', 'c.is_official_voice', 'mw.safe_words', 'mw.official_extra_words',
                                   'mw.safe_names', "c.body_heard || ' ' || c.place_heard", 'mw.official_words') }}
        end as text_scanned
    from hidden as c
    left join meeting_words as mw on mw.video_id = c.video_id
),

-- the phrases put back where they were
restored as materialized (
    select r.*, {{ mr_show_phrases('r.text_scanned', 'r.text_cut', 'r.phrase_alt') }} as text_redacted
    from redacted as r
),

filtered as (
    select r.*, (r.text_redacted is null) as unsafe
    from restored as r
)

select
    f.turn_id::text                                                        as turn_id,
    f.video_id::text                                                       as video_id,
    f.prompt_version::text                                                 as prompt_version,
    f.transcript_id::text                                                  as transcript_id,
    f.turn_no::integer                                                     as turn_no,
    f.start_seconds::integer                                               as start_seconds,
    f.next_start::integer                                                  as end_seconds,
    f.speaker_label::text                                                  as speaker_label,
    f.speaker_meeting_label::text                                          as speaker_meeting_label,
    (case when f.speaker_role in ('official', 'staff', 'public') then f.speaker_role else 'unknown' end)::text
                                                                           as speaker_role,
    coalesce(f.roster_name, f.first_last)::text                            as speaker_display,
    (f.roster_name is not null)::boolean                                   as speaker_roster_confirmed,
    (case when f.unsafe then null else f.text_redacted end)::text          as text,
    (case
        when f.unsafe then 'held_back'
        when f.text_redacted <> f.text_cut then 'redacted'
        when f.is_official_voice then 'official'
        when f.text_cut <> f.text_scrubbed then 'cut'
        else 'kept'
    end)::text                                                             as text_filter,
    f.jurisdiction_id::text                                                as jurisdiction_id,
    f.state_code::text                                                     as state_code,
    f.state::text                                                          as state,
    f.video_url::text                                                      as video_url,
    f.loaded_at::timestamptz                                               as loaded_at
from filtered as f
