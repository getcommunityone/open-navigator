{{
    config(
        materialized='table',
        on_schema_change='fail',
        indexes=[
            {'columns': ['video_id', 'topic_id'], 'unique': True},
            {'columns': ['reel_id']}
        ],
        tags=['intermediate', 'topic', 'transcript', 'clips', 'privacy']
    )
}}

/*
    Which topic minutes become clips of Reels, and which clip each topic goes on (#5698, #5702).

    GRAIN: one row per (video_id, topic_id) that passed every rule below. PK: (video_id, topic_id).
    reel_id is the clip the topic belongs to. A row whose is_clip is true makes that clip. The others only add their topic
    to it, because their minute shares at least half of it: a better topic minute of the same recording, or a decision clip.

    SOURCES: YouTube recordings (player = 'youtube', media_url = null; government from meeting_video_jurisdiction) and
    Open Publica recordings with a direct http(s) video_url (player = 'file', media_url = meeting_openpublica.video_url;
    government from meeting_openpublica.jurisdiction_id), and recordings on a city's own meeting portal whose video is a file
    (<platform>:<meeting_uid>, CivicClerk today; player = 'file'; government, body, date and file from
    stg_bronze_platform_meeting, #5988). When both sources hold the same meeting, YouTube wins
    (meeting_source_map, openpublica_youtube_mirror, meeting_openpublica.video_id, and the near-duplicate tie-breaker). The city's
    own portal wins over Open Publica's copy.

    RULES (AGENTS.md, "Minors and students", "Privacy and data ethics" and "Content safety"). A minute is left out when:
      - the topic isn't said often enough in it (reel_topic_said_enough), or is a held-back topic (macros/reel_topic_rules.sql);
      - it lasts under 15 seconds;
      - the recording is a school board's (int_school_board_recording, body type school_board), shows a student event
        (student_event_video), or isn't a public body's meeting (int_not_a_meeting_recording, or recap/event title rules);
      - we can't tell: the recording has no meeting_body_type row, or no government;
      - the government is a school district, or a school word is in the government's, body's or recording's name;
      - the recording's title, or anything said in the clip, has a youth word (decision_clip_youth_pattern) or an age
        under 18 (reel_young_age_pattern), a speaker's own
        status or a relative's (first_person_status_regex, reel_own_story_pattern), a home address being given
        (reel_home_words_pattern, reel_name_and_address_pattern, reel_spoken_address_pattern),
        or strong or explicit language (reel_unsafe_speech_pattern);
      - it is a second upload of a meeting we have (int_meeting_copy__youtube), an Open Publica copy of a YouTube recording,
        or the same place said the same phrases of the topic as often within three days, in another recording: the same minute
        twice. YouTube beats file, then the first video id stays.
*/

with jev_screen as (
    select distinct on (video_id, topic_id, start_seconds)
        video_id, topic_id, start_seconds, about_topic_p
    from {{ ref('stg_jev__reel_minute') }}
    order by video_id, topic_id, start_seconds, screened_at desc, question_version desc
),

-- recordings on a city's own meeting portal whose video is a file, and that have a topic minute (#5988). Its own step: the
-- portals list 500,000 meetings, and looking through them once per minute takes hours
portal as materialized (
    select
        pm.platform || ':' || pm.meeting_uid as video_id,
        pm.video_url, pm.jurisdiction_id, pm.body_name
    from {{ ref('stg_bronze_platform_meeting') }} as pm
    where {{ is_direct_video_file('pm.video_url') }}
      and pm.platform || ':' || pm.meeting_uid in (select t.video_id from {{ ref('int_topic_busiest_minute') }} as t)
),

-- Open Publica's copies of them, by topic
portal_copy as materialized (
    select distinct sm.source_id as video_id, om.topic_id
    from portal as p
    inner join {{ ref('meeting_source_map') }} as sm on sm.meeting_key = p.video_id and sm.source_id like 'openpublica:%'
    inner join {{ ref('int_topic_busiest_minute') }} as om on om.video_id = p.video_id
),

allowed as (
    select
        m.video_id, m.topic_id, m.n_mentions, m.matched_phrases, m.start_seconds, m.end_seconds,
        case when m.video_id like '%:%' then 'file'::text else 'youtube'::text end as player,
        case when m.video_id like 'openpublica:%' then nullif(btrim(mo.video_url), '') else pm.video_url end as media_url,
        j.jurisdiction_id,
        -- a portal names the body itself; meeting_body_type has only its title to go by
        coalesce(pm.body_name, nullif(btrim(b.body_name), ''), nullif(btrim(mo.body_name), '')) as body_name,
        case
            when m.video_id like 'openpublica:%'
                then coalesce(mo.meeting_date, l.event_date)
            when pm.video_id is not null
                then l.event_date
            when {{ date_in_title('l.event_title') }} between l.event_date - 60 and l.event_date + 7
                then {{ date_in_title('l.event_title') }}
            else l.event_date
        end::date as meeting_date
    from {{ ref('int_topic_busiest_minute') }} as m
    -- live links only: a link that left the topic is not served
    inner join {{ ref('topic_transcript_link') }} as l on l.video_id = m.video_id and l.topic_id = m.topic_id
    left join {{ ref('meeting_video_jurisdiction') }} as g on g.video_id = m.video_id
    left join {{ ref('meeting_openpublica') }} as mo
        on m.video_id like 'openpublica:%'
       and mo.meeting_id = split_part(m.video_id, ':', 2)
    left join portal as pm on pm.video_id = m.video_id
    inner join {{ ref('jurisdictions') }} as j
        on j.jurisdiction_id = case
            when m.video_id like 'openpublica:%' then mo.jurisdiction_id
            when pm.video_id is not null then pm.jurisdiction_id
            else g.jurisdiction_id
        end
    inner join {{ ref('meeting_body_type') }} as b on b.video_id = m.video_id
    left join jev_screen as jv
        on jv.video_id = m.video_id
       and jv.topic_id = m.topic_id
       and jv.start_seconds = m.start_seconds
    -- captions can hold two spaces in a row, and the word rules look for one: "i  live at" has to match too (#5952)
    cross join lateral (select regexp_replace(m.minute_text, '\s+', ' ', 'g') as minute_text offset 0) as said
    where (
          m.video_id ~ '^[A-Za-z0-9_-]{11}$'
          or (
              m.video_id like 'openpublica:%'
              and nullif(btrim(mo.video_url), '') ~* '^https?://'
              and nullif(btrim(mo.video_url), '') ~* '\.(mp4|m4v|webm|mov)(\?|$)'
              and not coalesce(mo.in_our_archive, false)
          )
          or pm.video_id is not null
      )
      -- Accept by word count (reel_topic_said_enough) OR Jev blind-checked probability (#5743).
      -- Every safety rule below still applies equally; Jev never overrides one, and minute_text must be present.
      and (
          {{ reel_topic_said_enough('m.n_mentions', 'm.matched_phrases') }}
          or (
              m.n_mentions >= {{ reel_topic_screen_min_mentions() }}
              and coalesce(jv.about_topic_p, -1) >= {{ reel_minute_jev_cutoff() }}
          )
      )
      and said.minute_text is not null
      and m.topic_id not in ({{ reel_held_topic_ids() }})
      and m.end_seconds - m.start_seconds >= 15
      and b.body_type is distinct from 'school_board'
      and coalesce(j.jurisdiction_type, '') !~* 'school'
      and concat_ws(' ', j.name, b.jurisdiction_name, b.body_name, mo.body_name, pm.body_name, l.event_title, mo.title) !~* {{ decision_clip_school_name_pattern() }}
      and concat_ws(' ', l.event_title, mo.title, said.minute_text) !~* {{ decision_clip_youth_pattern() }}
      and said.minute_text !~* {{ reel_young_age_pattern() }}
      and said.minute_text !~* {{ first_person_status_regex() }}
      and said.minute_text !~* {{ reel_home_words_pattern() }}
      and said.minute_text !~ {{ reel_name_and_address_pattern() }}
      and said.minute_text !~* {{ reel_spoken_address_pattern() }}
      and said.minute_text !~* {{ reel_own_story_pattern() }}
      and concat_ws(' ', l.event_title, mo.title, said.minute_text) !~* {{ reel_unsafe_speech_pattern() }}
      and (
          m.video_id not like 'openpublica:%'
          or (
              coalesce(l.event_title, mo.title, '') !~* '(\mrecap\M|\mhighlights?\M.*\medition|mayor''?s minutes|mayor''?s take)'
              and not (
                  coalesce(l.event_title, mo.title, '') ~* '{{ event_title_regex() }}'
                  and coalesce(l.event_title, mo.title, '') !~* '{{ event_title_meeting_word_regex() }}'
              )
          )
      )
      and not exists (select 1 from {{ ref('int_school_board_recording') }} as v where v.video_id = m.video_id)
      and not exists (select 1 from {{ ref('student_event_video') }} as v where v.video_id = m.video_id)
      and not exists (select 1 from {{ ref('int_not_a_meeting_recording') }} as v where v.video_id = m.video_id)
      and not exists (select 1 from {{ ref('int_meeting_copy__youtube') }} as v where v.video_id = m.video_id)
      -- YouTube wins when both sources hold the same meeting (#5702)
      and not exists (
          select 1 from {{ ref('meeting_source_map') }} as sm
          where sm.source_id = m.video_id
            and sm.meeting_key <> sm.source_id
            and sm.meeting_key ~ '^[A-Za-z0-9_-]{11}$'
      )
      -- and the city's own portal wins over Open Publica's copy, when the portal's recording has the topic too (#5988)
      and not exists (select 1 from portal_copy as pc where pc.video_id = m.video_id and pc.topic_id = m.topic_id)
      and not exists (
          select 1 from {{ ref('openpublica_youtube_mirror') }} as ym
          inner join {{ ref('topic_transcript_link') }} as yt
              on yt.video_id = ym.video_id and yt.start_seconds is not null
          where m.video_id like 'openpublica:%'
            and ym.meeting_id = split_part(m.video_id, ':', 2)
      )
      and not (
          m.video_id like 'openpublica:%'
          and nullif(btrim(mo.video_id), '') is not null
          and exists (
              select 1 from {{ ref('topic_transcript_link') }} as yt
              where yt.video_id = mo.video_id and yt.start_seconds is not null
          )
      )
),

candidate as (
    select a.*
    from allowed as a
    where not exists (
        select 1
        from allowed as o
        where o.jurisdiction_id = a.jurisdiction_id
          and o.topic_id = a.topic_id
          and o.n_mentions = a.n_mentions
          and o.matched_phrases = a.matched_phrases
          and abs(o.meeting_date - a.meeting_date) <= 3
          -- 'openpublica:' sorts before 'p'..'z', so always prefer youtube over file before comparing video_id
          and (
              (o.player = 'youtube' and a.player <> 'youtube')
              or (o.player = a.player and o.video_id < a.video_id)
          )
    )
),

-- a decision clip that shares at least half of the shorter of the two already plays this moment
with_decision as (
    select c.*, d.event_decision_id
    from candidate as c
    left join lateral (
        select k.event_decision_id
        from {{ ref('decision_clip') }} as k
        where k.video_id = c.video_id
          and 2 * (least(k.clip_end_seconds, c.end_seconds) - greatest(k.clip_start_seconds, c.start_seconds))
              >= least(k.clip_end_seconds - k.clip_start_seconds, c.end_seconds - c.start_seconds)
        order by abs(k.clip_start_seconds - c.start_seconds), k.event_decision_id
        limit 1
    ) as d on true
),

-- a topic minute makes a clip unless a better one of the same recording starts within 30 seconds of it
judged as (
    select
        w.*,
        w.event_decision_id is null and not exists (
            select 1
            from with_decision as o
            where o.video_id = w.video_id
              and o.event_decision_id is null
              and abs(o.start_seconds - w.start_seconds) < 30
              and (o.n_mentions, -o.topic_id) > (w.n_mentions, -w.topic_id)
        ) as is_clip
    from with_decision as w
),

placed as (
    select
        j.*,
        case
            when j.event_decision_id is not null then j.event_decision_id
            when j.is_clip then 'topic-' || md5(j.video_id || '|' || j.topic_id)
            else (
                select 'topic-' || md5(o.video_id || '|' || o.topic_id)
                from judged as o
                where o.video_id = j.video_id and o.is_clip and abs(o.start_seconds - j.start_seconds) < 30
                order by o.n_mentions desc, o.topic_id
                limit 1
            )
        end as reel_id
    from judged as j
)

select
    video_id::text               as video_id,
    topic_id::integer            as topic_id,
    reel_id::text                as reel_id,
    is_clip::boolean             as is_clip,
    player::text                 as player,
    media_url::text              as media_url,
    n_mentions::integer          as n_mentions,
    matched_phrases::text[]      as matched_phrases,
    start_seconds::numeric(12, 3) as start_seconds,
    end_seconds::numeric(12, 3)  as end_seconds,
    jurisdiction_id::text        as jurisdiction_id,
    nullif(btrim(body_name), '')::text as body_name,
    meeting_date::date           as meeting_date
from placed
where reel_id is not null
