{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key=['video_id', 'topic_id'],
        on_schema_change='fail',
        indexes=[
            {'columns': ['video_id', 'topic_id'], 'unique': True},
            {'columns': ['n_mentions']}
        ],
        pre_hook=["set local statement_timeout = '1h'", "set local jit = off", "set local work_mem = '128MB'"],
        tags=['intermediate', 'topic', 'transcript', 'clips', 'incremental']
    )
}}
{%- set max_videos = var('topic_minute_max_videos', 3000) | int -%}
{%- set since = var('topic_minute_since', '2025-01-01') -%}

/*
    The minute of a recording in which a topic is said most (#5698, #5702), for the topic clips of Reels.

    GRAIN: one row per (video_id, topic_id) for every timed curated topic link of a YouTube or Open Publica recording
    (openpublica:<meeting_id>, with a direct http(s) video_url and no YouTube copy) since topic_minute_since
    (topic_transcript_link), and of a meeting portal's recording whose video is a file (<platform>:<meeting_uid>, CivicClerk
    today, #5988). PK: (video_id, topic_id).

    WHY NOT THE FIRST MENTION: topic_transcript_link.start_seconds is where a topic is first said, and that is usually the
    agenda being read out. Two blind judges found 59 of 120 clips that started there to be about their topic.

    HOW: the captions are joined into one text, so a phrase cut in two by a caption still counts. For Open Publica rows
    where event_documents.segments is null, timed segments come from stg_openpublica__transcript. Every place one of the
    topic's phrases is said is found in one pass (whole words, plural allowed, the longest phrase first), and placed on the caption it
    starts in. Each mention opens a 55-second window; the window with the most mentions wins, then the one with the most
    different phrases, then the earliest. The clip starts 4 seconds before its first mention and lasts 60 seconds, or
    stops at the last caption.

    n_mentions is the count in that window; 0 means the link matched word stems our whole-word rule does not. Such a row stays, so
    the recording isn't read again. minute_text is what is said in the clip. It is there for the safety rules of int_reel_topic_clip
    and is never served.

    INCREMENTAL: a run reads the newest recordings that have a link with no row here, or a row made from another
    transcript or phrase list (event_document_id and its length, phrase_key), at most topic_minute_max_videos of them (Postgres's 5 GB
    temp_file_limit). Repeat the run until it adds no rows. A link that leaves keeps its row here; int_reel_topic_clip joins to the
    live links, so it is never served.
*/

with phrase as (
    select
        t.topic_id,
        '\m(?:' || string_agg(k.rx, '|' order by length(k.rx) desc, k.rx) || ')(?:s|es)?\M' as rx
    from {{ ref('civicsearch_topic') }} as t
    cross join lateral (
        select distinct regexp_replace(
            regexp_replace(btrim(kw.elem), '([.^$*+?()\[\]{}|\\])', '\\\1', 'g'), '\s+', '\\s+', 'g'
        ) as rx
        from jsonb_array_elements_text(t.keyword_stats) as kw(elem)
        where btrim(kw.elem) <> ''
    ) as k
    where t.source = 'curated'
    group by t.topic_id
),

-- a city's own meeting portal that gives the video as a file (#5988). Its own step: the portals list 500,000 meetings, and
-- joining them all to every link by a made-up id is slow
portal as materialized (
    select pm.platform || ':' || pm.meeting_uid as video_id
    from {{ ref('stg_bronze_platform_meeting') }} as pm
    where {{ is_direct_video_file('pm.video_url') }}
),

link as (
    select l.video_id, l.topic_id, l.event_date, p.rx, md5(p.rx) as phrase_key
    from {{ ref('topic_transcript_link') }} as l
    inner join phrase as p on p.topic_id = l.topic_id
    left join {{ ref('meeting_openpublica') }} as mo
        on l.video_id like 'openpublica:%'
       and mo.meeting_id = split_part(l.video_id, ':', 2)
    left join portal as pm on pm.video_id = l.video_id
    where l.start_seconds is not null
      and l.event_date >= '{{ since }}'::date
      and l.topic_id not in ({{ reel_held_topic_ids() }})
      and (
          -- YouTube recording
          l.video_id ~ '^[A-Za-z0-9_-]{11}$'
          -- Open Publica MP4 with a direct http(s) file and no YouTube copy (#5702)
          or (
              l.video_id like 'openpublica:%'
              and nullif(btrim(mo.video_url), '') ~* '^https?://'
              and nullif(btrim(mo.video_url), '') ~* '\.(mp4|m4v|webm|mov)(\?|$)'
              and not coalesce(mo.in_our_archive, false)
              and not exists (
                  select 1 from {{ ref('meeting_source_map') }} as sm
                  where sm.source_id = l.video_id
                    and sm.meeting_key <> sm.source_id
                    and sm.meeting_key ~ '^[A-Za-z0-9_-]{11}$'
              )
              and not exists (
                  select 1 from {{ ref('openpublica_youtube_mirror') }} as ym
                  inner join {{ ref('topic_transcript_link') }} as yt
                      on yt.video_id = ym.video_id and yt.start_seconds is not null
                  where ym.meeting_id = split_part(l.video_id, ':', 2)
              )
          )
          -- a portal's video file with no YouTube copy (#5988)
          or (
              pm.video_id is not null
              and not exists (
                  select 1 from {{ ref('meeting_source_map') }} as sm
                  where sm.source_id = l.video_id
                    and sm.meeting_key <> sm.source_id
                    and sm.meeting_key ~ '^[A-Za-z0-9_-]{11}$'
              )
          )
      )
),

-- the transcript the link was made from: the longest of the recording
document as (
    select distinct on (d.video_id) d.video_id, d.event_document_id, d.content_length
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript'
      and d.content_tsv is not null
      and d.video_id in (select video_id from link)
    order by d.video_id, d.content_length desc nulls last
),

pending as (
    select l.*, d.event_document_id, d.content_length
    from link as l
    inner join document as d on d.video_id = l.video_id
    {% if is_incremental() %}
    where not exists (
        select 1 from {{ this }} as x
        where x.video_id = l.video_id and x.topic_id = l.topic_id
          and x.event_document_id = d.event_document_id and x.phrase_key = l.phrase_key
          -- the id is made from the video, so captions fetched again keep it: their length tells them apart
          and x.transcript_length is not distinct from d.content_length
          -- opt-in backfill of minute_text for existing 2-3 mention rows (#5743)
          and (not {{ var('backfill_screen_minute_text', false) }} or x.n_mentions < {{ reel_topic_screen_min_mentions() }} or x.minute_text is not null)
    )
    {% endif %}
),

chosen as (
    select video_id, event_document_id
    from pending
    group by video_id, event_document_id
    order by max(event_date) desc, video_id
    limit {{ max_videos }}
),

cue as materialized (
    select
        c.video_id,
        e.n,
        (e.value ->> 'start')::numeric                                    as at,
        regexp_replace(coalesce(e.value ->> 'text', ''), '\s+', ' ', 'g')  as words
    from chosen as c
    inner join {{ ref('event_documents') }} as d on d.event_document_id = c.event_document_id
    left join lateral (
        select ot.segments
        from {{ ref('stg_openpublica__transcript') }} as ot
        where d.segments is null
          and c.video_id like 'openpublica:%'
          and ot.meeting_id = split_part(c.video_id, ':', 2)
        limit 1
    ) as ot on true
    cross join lateral jsonb_array_elements(
        case
            when jsonb_typeof(coalesce(d.segments, ot.segments)) = 'array' then coalesce(d.segments, ot.segments)
            else '[]'::jsonb
        end
    ) with ordinality as e(value, n)
    where e.value ->> 'start' is not null
),

-- where each caption starts in the joined text, and when it is said
cue_place as (
    select
        video_id, at, words,
        row_number() over w                                                  as k,
        (sum(length(words) + 1) over w - length(words) - 1)::integer          as from_char
    from cue
    window w as (partition by video_id order by at, n)
),

recording as materialized (
    select
        video_id,
        string_agg(words, ' ' order by k)   as full_text,
        array_agg(from_char order by k)     as from_chars,
        array_agg(at order by k)            as ats,
        max(at)                             as last_caption_seconds
    from cue_place
    group by video_id
),

-- one pass over the text: chr(1) goes before every mention and chr(2) after it
piece as (
    select
        l.video_id, l.topic_id, s.n, s.part,
        length(s.part) - (s.n > 1)::integer as len
    from pending as l
    inner join recording as r on r.video_id = l.video_id
    cross join lateral string_to_table(
        regexp_replace(r.full_text, l.rx, chr(1) || '\&' || chr(2), 'gi'), chr(1)
    ) with ordinality as s(part, n)
),

mention as materialized (
    select
        p.video_id, p.topic_id,
        r.ats[width_bucket(p.start_char, r.from_chars)]  as at,
        p.phrase
    from (
        select
            video_id, topic_id, n,
            (sum(len) over (partition by video_id, topic_id order by n) - len)::integer  as start_char,
            regexp_replace(lower(split_part(part, chr(2), 1)), '\s+', ' ', 'g')           as phrase
        from piece
    ) as p
    inner join recording as r on r.video_id = p.video_id
    where p.n > 1
),

windowed as (
    select
        video_id, topic_id, at,
        count(*) over minute        as n_mentions,
        array_agg(phrase) over minute as phrases
    from mention
    window minute as (
        partition by video_id, topic_id order by at range between current row and 55 following
    )
),

best as (
    select distinct on (w.video_id, w.topic_id)
        w.video_id, w.topic_id, w.at, w.n_mentions, u.matched_phrases, cardinality(u.matched_phrases) as n_phrases
    from windowed as w
    cross join lateral (select array_agg(distinct x order by x) as matched_phrases from unnest(w.phrases) as x) as u
    order by w.video_id, w.topic_id, w.n_mentions desc, cardinality(u.matched_phrases) desc, w.at
),

clip as (
    select
        l.video_id, l.topic_id, l.event_document_id, l.phrase_key, l.content_length,
        b.n_mentions, b.n_phrases, b.matched_phrases,
        -- no mention, no times (greatest and least skip a null, so say so)
        case when b.at is not null then greatest(b.at - 4, 0) end          as start_seconds,
        case when b.at is not null then least(greatest(b.at - 4, 0) + 60, r.last_caption_seconds) end as end_seconds
    from pending as l
    inner join chosen as c on c.video_id = l.video_id
    left join best as b on b.video_id = l.video_id and b.topic_id = l.topic_id
    left join recording as r on r.video_id = l.video_id
),

spoken as (
    select c.video_id, c.topic_id, string_agg(q.words, ' ' order by q.k) as minute_text
    from clip as c
    inner join cue_place as q
        on q.video_id = c.video_id and q.at between c.start_seconds - 6 and c.end_seconds
    where c.n_mentions >= {{ reel_topic_screen_min_mentions() }}
    group by c.video_id, c.topic_id
)

select
    c.video_id::text                           as video_id,
    c.topic_id::integer                        as topic_id,
    c.event_document_id::bigint                as event_document_id,
    c.phrase_key::text                         as phrase_key,
    coalesce(c.n_mentions, 0)::integer         as n_mentions,
    coalesce(c.n_phrases, 0)::integer          as n_phrases,
    c.matched_phrases::text[]                  as matched_phrases,
    c.start_seconds::numeric(12, 3)            as start_seconds,
    c.end_seconds::numeric(12, 3)              as end_seconds,
    s.minute_text::text                        as minute_text,
    c.content_length::integer                  as transcript_length
from clip as c
left join spoken as s on s.video_id = c.video_id and s.topic_id = c.topic_id
