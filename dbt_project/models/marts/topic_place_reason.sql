/*
    public.topic_place_reason — why residents were for or against a topic question, per place (#3566), for the topic map's
    "Why people were against / for" block. Grain: one row per (proposition_slug, place_level, place_key, side, voice,
    reason_key).

      * place_level: national (place_key 'US'), state (place_key = state_code) or county (place_key = the county's 5-digit
        geoid: a county government by its own geoid, a city or town by jurisdiction_county_crosswalk, as the
        question-readings API places them; a government with no county has no county row).
      * voice: resident (speaker_check resident or unclear) or applicant (applicant_or_agent: the applicant, the developer or
        someone speaking for them, shown on their own line, owner 2026-12-14). A public side the classifier says is an
        official or staff member is left out.
      * reason_key: the reason_id, or 'other' (a reason not on the list), or 'no_reason_given' (the speaker took the side
        in that meeting and none of their tagged sides on the question gave a reason). Off-topic tags are left out.

    Counts are plain sizes for one load, never a trend (CLAUDE.md, "Trends Are Shares"): speakers = distinct (meeting,
    speaker label), so a regular commenter counts once per meeting; meetings = distinct meetings. A speaker can give two
    reasons, so reason counts can add up to more than the speakers.

    The example quote is one served evidence quote for the reason (a "First L." name where one was heard): the one with a
    name first, then by meeting and second. Only public speakers' for and against sides on topic_question questions.

    PK : topic_place_reason_id = md5(proposition_slug|place_level|place_key|side|voice|reason_key)
    FK : reason_id -> topic_question_reason (null for other and no_reason_given); example_side_id -> meeting_reading_side
*/

with places as (
    select distinct p.jurisdiction_id, p.jurisdiction_type, p.geoid, p.state_code
    from {{ ref('topic_place_reading') }} as p
),

side as (
    select
        s.meeting_reading_side_id, s.video_id, s.speaker_label, s.speaker_display, s.video_url, s.proposition_slug,
        s.side, s.state_code,
        case
            when pl.jurisdiction_type = 'county' then pl.geoid
            when pl.jurisdiction_type in ('city', 'town', 'municipality') then x.county_fips
        end as county_key
    from {{ ref('meeting_reading_side') }} as s
    join {{ ref('topic_question') }} as q on q.proposition_slug = s.proposition_slug
    left join places as pl on pl.jurisdiction_id = s.jurisdiction_id
    left join {{ ref('jurisdiction_county_crosswalk') }} as x on x.geoid = pl.geoid and x.state_code = pl.state_code
    where s.speaker_group = 'public' and s.side in ('for', 'against')
),

tagged as (
    select
        s.*,
        r.reason_rank, r.reason_kind, r.reason_id, r.evidence_quote_served, r.evidence_start_seconds, r.list_version,
        case when r.speaker_check = 'applicant_or_agent' then 'applicant' else 'resident' end as voice
    from side as s
    join {{ ref('meeting_reading_side_reason') }} as r on r.meeting_reading_side_id = s.meeting_reading_side_id
    where r.speaker_check <> 'official_or_staff' and r.reason_kind <> 'off_topic'
),

-- a speaker in a meeting is "no reason given" on a question and side only when none of their tagged sides gave one
speaker_gave as (
    select video_id, speaker_label, proposition_slug, side, voice,
           bool_or(reason_kind in ('reason', 'other')) as gave
    from tagged
    group by 1, 2, 3, 4, 5
),

keyed as (
    select
        t.*,
        case when t.reason_kind = 'reason' then t.reason_id else t.reason_kind end as reason_key
    from tagged as t
    join speaker_gave as g
        on g.video_id = t.video_id and g.speaker_label = t.speaker_label and g.proposition_slug = t.proposition_slug
       and g.side = t.side and g.voice = t.voice
    where t.reason_kind in ('reason', 'other') or not g.gave
),

leveled as (
    select k.*, 'national'::text as place_level, 'US'::text as place_key, null::text as place_state from keyed as k
    union all
    select k.*, 'state', k.state_code, k.state_code from keyed as k where k.state_code is not null
    union all
    select k.*, 'county', k.county_key, k.state_code from keyed as k where k.county_key is not null
),

counted as (
    select
        proposition_slug, place_level, place_key, place_state, side, voice, reason_key,
        max(case when reason_kind = 'reason' then reason_id end) as reason_id,
        min(reason_kind) as reason_kind,
        count(distinct video_id || '|' || speaker_label) as speakers,
        count(distinct video_id) as meetings,
        max(list_version) as list_version
    from leveled
    group by 1, 2, 3, 4, 5, 6, 7
),

example as (
    select * from (
        select
            l.proposition_slug, l.place_level, l.place_key, l.side, l.voice, l.reason_key,
            l.meeting_reading_side_id, l.evidence_quote_served, l.speaker_display, l.video_id, l.video_url,
            l.evidence_start_seconds,
            row_number() over (
                partition by l.proposition_slug, l.place_level, l.place_key, l.side, l.voice, l.reason_key
                order by (l.speaker_display is null), l.video_id, l.evidence_start_seconds nulls last, l.meeting_reading_side_id
            ) as n
        from leveled as l
        where l.evidence_quote_served is not null and l.reason_kind = 'reason'
    ) as e
    where e.n = 1
)

select
    md5(c.proposition_slug || '|' || c.place_level || '|' || c.place_key || '|' || c.side || '|' || c.voice || '|'
        || c.reason_key)::text                                  as topic_place_reason_id,
    c.proposition_slug::text                                    as proposition_slug,
    c.place_level::text                                         as place_level,
    c.place_key::text                                           as place_key,
    c.place_state::text                                         as state_code,
    c.side::text                                                as side,
    c.voice::text                                               as voice,
    c.reason_key::text                                          as reason_key,
    c.reason_kind::text                                         as reason_kind,
    c.reason_id::text                                           as reason_id,
    c.speakers::integer                                         as speakers,
    c.meetings::integer                                         as meetings,
    e.meeting_reading_side_id::text                             as example_side_id,
    e.evidence_quote_served::text                               as example_quote,
    e.speaker_display::text                                     as example_speaker_display,
    e.video_id::text                                            as example_video_id,
    e.video_url::text                                           as example_video_url,
    e.evidence_start_seconds::integer                           as example_start_seconds,
    c.list_version::integer                                     as list_version
from counted as c
left join example as e
    on e.proposition_slug = c.proposition_slug and e.place_level = c.place_level and e.place_key = c.place_key
   and e.side = c.side and e.voice = c.voice and e.reason_key = c.reason_key
