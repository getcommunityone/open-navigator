/*
    gold.meeting_reading_side — a side a speaker took on a sub-question in a meeting, from Pass 2 (#3076, plan #3040
    section 7). Grain: one row per (video_id, proposition_slug, turn_id, speaker_label), taken from the meeting's latest
    passed read (meeting_reading). Every row passed the code checks: the quote is verbatim in that turn and the speaker
    is that turn's speaker (llm.claude.meeting_pass2). side is for, against or asked_question.

    reason_words (pass2-v4, #3581) is the speaker's own words that give the reason for the side, gold only like quote;
    null on older reads or when the speaker gave none. reason_words_served is served only when those words appear inside
    quote_served, so they pass the same name filter as the quote.

    quote is verbatim from the transcript and is NOT in the public view. It stays here in gold only. quote_served is the
    quote the public view serves (#3085), by an ALLOWLIST rule (macros/meeting_reading_name_filter.sql):
      * quote_name_filter 'official': speaker_group official or staff; contact details scrubbed, the meeting's roster and
        heard official names kept (a resident the transcript heard by name is cut to "First L."). Any other capitalised
        word or run that is not provably safe (#3162, a resident's full name the transcript never heard) is 'held_back'.
      * 'kept': a public, resident or unknown speaker's quote in which EVERY capitalised word is provably safe: the word "I",
        a sentence opener before a lower-case word, or a word on the allowlist (the state's government names, US state
        names, the meeting's body words, a short civic list); a run of capitalised words must also be proven a place or
        body. Contact details (email, phone, address) are removed.
      * 'cut': as kept, but a name the transcript heard for a non-official speaker was shortened to "First L." first.
        The cut is optional shortening and never the guard.
      * 'held_back': some capitalised word or run is not provably safe (since #3191 also a name chain such as "Lee,
        Henry", or a text whose casing can't be trusted); quote_served is null (the side is still counted).
    Quotes are held back WHOLE, not redacted like the speaker-turn transcript (decision 2026-12-11, #3191): on the map's
    quote card a "[name]" can change what a short quote says and can't be checked there; another quote takes the card.

    PRIVACY (AGENTS.md): a turn Pass 2 flagged (possible minor or student, a speaker's own illness or personal case) is
    dropped before anything else, and so is a side Pass 2 itself marked `flagged` (its source turn is flagged, or its speaker
    is flagged on any turn). speaker_display is the name shown:
      * an official or staff speaker: the roster's full name, only when the heard surname matches exactly one current
        person_government row of the meeting's own government;
      * anyone else (and an official the roster can't confirm): "First L." when a first and a last name were heard,
        else null. A title and surname ("Mayor Marks") gives null.
    speaker_group is the role Pass 2 gave the speaker: public, official, staff or unknown, except that a speaker who gives
    a home address, with no title and not on the roster, is public (#4085). speaker_gave_address says they gave one in the
    same stretch at the microphone; false means none was caught, not that they live elsewhere. The address itself is never
    kept (int_meeting_turn_gave_address). No trait is inferred.

    speaker_meeting_label (#3396): the meeting-wide label of the side's turn (S1, S2 ...), from the text-cue speaker map
    (names heard and roles, never voice); null without a map or when the side's speaker isn't the turn's. Speaker counts
    downstream use it when present, so one person who spoke in two 30-minute slices counts once.

    PK : meeting_reading_side_id = md5(video_id|proposition_slug|turn_id|speaker_label). When Pass 2 lists two sides for one
         key (two quotes in one long OpenPublica turn, #3418), the first one listed is kept.
    FK : (video_id, prompt_version) -> meeting_reading; topic_id -> civicsearch_topic; jurisdiction_id -> jurisdictions
*/

with latest as (
    select * from {{ ref('stg_meeting_pass2') }} where is_latest_passed
),

flagged as (
    select l.video_id, f.value ->> 'turn_id' as turn_id
    from latest as l
    cross join lateral jsonb_array_elements(l.flags) as f(value)
),

side as (
    select
        l.video_id,
        l.prompt_version,
        l.transcript_id,
        l.loaded_at,
        s.value                          as value,
        s.value ->> 'proposition_slug'   as proposition_slug,
        s.value ->> 'side'               as side,
        s.value ->> 'quote'              as quote,
        -- pass2-v4 (#3581): the speaker's own words that give the reason; checked verbatim in the turn by
        -- llm.claude.meeting_pass2.checked_reason_words, absent on older reads (null)
        nullif(trim(s.value ->> 'reason_words'), '') as reason_words,
        s.value ->> 'turn_id'            as turn_id,
        s.value ->> 'speaker_label'      as speaker_label,
        -- a role Pass 2 returns outside the allowed set (e.g. 'speaker') is unknown, never official (#3391)
        coalesce(
            ga.role,
            case when s.value ->> 'role' in ('public', 'official', 'staff') then s.value ->> 'role' else 'unknown' end
        )                                as role,
        (ga.turn_id is not null)         as gave_address,
        nullif(s.value ->> 't0_sec', '')::integer as t0_sec,
        s.n                              as side_n
    from latest as l
    cross join lateral jsonb_array_elements(l.sides_kept) with ordinality as s(value, n)
    left join {{ ref('int_meeting_turn_gave_address') }} as ga
        on ga.video_id = l.video_id and ga.turn_id = s.value ->> 'turn_id'
       and ga.speaker_label = s.value ->> 'speaker_label'
),

kept as (
    -- #3418: one row per (video, question, turn, speaker). An OpenPublica turn (#3410) can hold two quotes Pass 2 lists
    -- for the same question: the first one listed is kept.
    select distinct on (s.video_id, s.proposition_slug, s.turn_id, s.speaker_label)
           s.video_id, s.prompt_version, s.transcript_id, s.loaded_at, s.proposition_slug, s.side, s.quote,
           s.reason_words, s.turn_id, s.speaker_label, s.role, s.gave_address, s.t0_sec
    from side as s
    where s.side in ('for', 'against', 'asked_question')
      and not (s.value ? 'flagged')
      and not exists (
        select 1 from flagged as f where f.video_id = s.video_id and f.turn_id = s.turn_id
    )
    order by s.video_id, s.proposition_slug, s.turn_id, s.speaker_label, s.side_n
),

roster as (
    select
        p.jurisdiction_id,
        lower(regexp_replace(trim(p.full_name), '^.*\s', '')) as last_name,
        p.full_name,
        p.person_id
    from {{ ref('person_government') }} as p
    where p.is_current and p.full_name is not null and p.jurisdiction_id is not null
),

roster_unique as (
    select jurisdiction_id, last_name, min(full_name) as full_name, min(person_id) as person_id
    from roster
    group by jurisdiction_id, last_name
    having count(*) = 1
),

heard as (
    select * from {{ ref('int_meeting_reading_heard_name') }}
),

-- words an OFFICIAL quote may hold besides the allowlist (#3162): the meeting's own roster names, the names heard on the
-- official and staff turns, and the first name of a resident (the heard-name cut leaves "Jane D."), plus the letters
roster_words as (
    select p.jurisdiction_id, array_agg(distinct w.word) as words
    from {{ ref('person_government') }} as p
    cross join lateral regexp_split_to_table(lower(p.full_name), '[^[:alpha:]''’]+') as w(word)
    where p.is_current and p.full_name is not null and p.jurisdiction_id is not null and w.word <> ''
    group by p.jurisdiction_id
),

heard_words as (
    select t.video_id, array_agg(distinct w.word) as words
    from (
        select video_id, transcript_id from {{ ref('stg_meeting_pass2') }} where is_latest_passed group by video_id, transcript_id
    ) as l
    join {{ ref('stg_meeting_pass2_turn') }} as t on t.video_id = l.video_id and t.transcript_id = l.transcript_id
    cross join lateral regexp_split_to_table(lower(coalesce(t.speaker_name, '')), '[^[:alpha:]''’]+') with ordinality as w(word, n)
    where w.word <> '' and (t.role in ('official', 'staff') or w.n = 1)
    group by t.video_id
),

named as (
    select
        k.*,
        t.start_seconds,
        nullif(trim(t.speaker_name), '')                                      as heard_name,
        -- #3396: the turn's meeting-wide label, only when the side names the same slice speaker as the turn
        case when t.speaker_label = k.speaker_label then t.speaker_meeting_label end as speaker_meeting_label,
        m.jurisdiction_id, m.state_code, m.state, m.video_url, m.body_heard, m.place_heard
    from kept as k
    join {{ ref('meeting_reading') }} as m on m.video_id = k.video_id and m.prompt_version = k.prompt_version
    left join {{ ref('stg_meeting_pass2_turn') }} as t
        on t.video_id = k.video_id and t.transcript_id = k.transcript_id and t.turn_id = k.turn_id
),

shown as (
    select
        n.*,
        r.full_name as roster_name,
        case when n.role = 'official' then r.person_id end as person_id,
        case
            when n.heard_name ~ '^\S+\s+\S+'
             and lower(split_part(n.heard_name, ' ', 1)) not in (
                'mayor', 'councilman', 'councilwoman', 'councilmember', 'council', 'commissioner', 'chair',
                'chairman', 'chairwoman', 'chairperson', 'president', 'vice', 'director', 'dr', 'dr.', 'mr', 'mr.',
                'mrs', 'mrs.', 'ms', 'ms.', 'judge', 'sheriff', 'member', 'alderman', 'alderwoman', 'supervisor',
                'manager', 'attorney', 'clerk', 'chief', 'captain', 'sergeant', 'officer', 'superintendent',
                'representative', 'senator', 'rev', 'rev.', 'pastor', 'reverend'
             )
            then initcap(split_part(n.heard_name, ' ', 1)) || ' '
                 || upper(left(regexp_replace(trim(n.heard_name), '^.*\s', ''), 1)) || '.'
        end as first_last
    from named as n
    left join roster_unique as r
        on r.jurisdiction_id = n.jurisdiction_id
       and r.last_name = lower(regexp_replace(trim(coalesce(n.heard_name, '')), '^.*\s', ''))
       and n.role in ('official', 'staff')
       -- when a first name was heard it must agree with the roster's, so a surname alone never gives a full name
       and (
            n.heard_name !~ '^\S+\s+\S+'
            or lower(split_part(r.full_name, ' ', 1)) = lower(split_part(n.heard_name, ' ', 1))
       )
),

scrubbed as (
    select
        s.*,
        {{ mr_scrub('s.quote') }} as quote_scrubbed
    from shown as s
),

{{ mr_state_allow_ctes() }},

-- materialized (#3675): quote_cut is used several times below; computed once per row, not once per use
cut as materialized (
    select
        s.*,
        {{ mr_cut_heard_names('s.quote_scrubbed', 'h.nonofficial_full_alt', 'h.nonofficial_sur_alt') }} as quote_cut,
        sa.names                                                          as safe_names,
        (
            coalesce(sa.words, array[]::text[])
            || array[{{ mr_civic_words() | map('tojson') | join(',') | replace('"', "'") }}]::text[]
            || regexp_split_to_array(lower(coalesce(s.body_heard, '') || ' ' || coalesce(s.place_heard, '')), '[^[:alpha:]''’]+')
        )                                                                 as safe_words,
        (
            coalesce(rw.words, array[]::text[]) || coalesce(hw.words, array[]::text[])
            || array['a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z']
        )                                                                 as official_extra_words
    from scrubbed as s
    left join heard as h on h.video_id = s.video_id
    left join state_allow as sa on sa.state_code = s.state_code
    left join roster_words as rw on rw.jurisdiction_id = s.jurisdiction_id
    left join heard_words as hw on hw.video_id = s.video_id
),

-- materialized (#3675): unsafe_official and unsafe_resident are each used twice in the final CASEs. Inlined, Postgres ran
-- every name scan twice per row (no common-subexpression elimination); materialized, each runs once.
filtered as materialized (
    select
        c.*,
        (c.role in ('official', 'staff')) as is_official_voice,
        {{ mr_unsafe_capitals('c.quote_cut', 'c.safe_words', 'c.safe_names', "c.body_heard || ' ' || c.place_heard") }} as unsafe_resident,
        {{ mr_unsafe_capitals('c.quote_cut', 'c.safe_words || c.official_extra_words', 'c.safe_names', "c.body_heard || ' ' || c.place_heard", 'c.official_extra_words') }} as unsafe_official
    from cut as c
),

final as (
select
    md5(s.video_id || '|' || s.proposition_slug || '|' || s.turn_id || '|' || s.speaker_label)::text as meeting_reading_side_id,
    s.video_id::text                                                       as video_id,
    s.prompt_version::text                                                 as prompt_version,
    s.proposition_slug::text                                               as proposition_slug,
    t.topic_id::integer                                                    as topic_id,
    s.side::text                                                           as side,
    s.quote::text                                                          as quote,
    (case
        when s.is_official_voice and s.unsafe_official then null
        when s.is_official_voice then s.quote_cut
        when s.unsafe_resident then null
        else s.quote_cut
    end)::text                                                             as quote_served,
    s.reason_words::text                                                   as reason_words,
    (case
        when s.is_official_voice and s.unsafe_official then 'held_back'
        when s.is_official_voice then 'official'
        when s.unsafe_resident then 'held_back'
        when s.quote_cut <> s.quote_scrubbed then 'cut'
        else 'kept'
    end)::text                                                             as quote_name_filter,
    s.turn_id::text                                                        as turn_id,
    coalesce(s.start_seconds, s.t0_sec)::integer                           as start_seconds,
    s.speaker_label::text                                                  as speaker_label,
    s.speaker_meeting_label::text                                          as speaker_meeting_label,
    coalesce(nullif(s.role, ''), 'unknown')::text                          as speaker_group,
    s.gave_address::boolean                                                as speaker_gave_address,
    coalesce(s.roster_name, s.first_last)::text                            as speaker_display,
    (s.roster_name is not null)::boolean                                   as speaker_roster_confirmed,
    s.jurisdiction_id::text                                                as jurisdiction_id,
    s.state_code::text                                                     as state_code,
    s.state::text                                                          as state,
    s.video_url::text                                                      as video_url,
    s.loaded_at::timestamptz                                               as loaded_at,
    s.person_id::text                                                      as person_id
from filtered as s
left join {{ ref('civicsearch_topic') }} as t
    on t.query_id = split_part(s.proposition_slug, '.', 1) and t.source = 'curated'
)

-- reason_words_served (#3581): the reason words are served only when they are found inside the quote the name filter
-- already served, so they pass exactly the same filter and never show a word the served quote does not. Otherwise null
-- (gold keeps reason_words; the side and its quote are unchanged).
select
    f.meeting_reading_side_id, f.video_id, f.prompt_version, f.proposition_slug, f.topic_id, f.side, f.quote,
    f.quote_served, f.reason_words,
    (case
        when f.reason_words is not null and f.quote_served is not null and strpos(f.quote_served, f.reason_words) > 0
        then f.reason_words
    end)::text                                                             as reason_words_served,
    f.quote_name_filter, f.turn_id, f.start_seconds, f.speaker_label, f.speaker_meeting_label, f.speaker_group,
    f.speaker_gave_address,
    f.speaker_display,
    f.speaker_roster_confirmed, f.jurisdiction_id, f.state_code, f.state, f.video_url, f.loaded_at,
    f.person_id
from final as f
