-- depends_on: {{ ref('stg_bronze_meeting_speaker_intro') }}
-- depends_on: {{ ref('int_transcript_keyword_topic') }}
{{ config(
    materialized='incremental',
    unique_key='meeting_passage_speaker_id',
    incremental_strategy='merge',
    on_schema_change='fail',
    tags=['marts', 'transcripts', 'speakers', 'serving'],
    contract={'enforced': true},
    pre_hook=["set local statement_timeout = '2h'"],
    post_hook=[
        "{% if is_incremental() %}delete from {{ this }} t where t.video_id in (select video_id from {{ ref('int_school_board_recording') }}) or not exists (select 1 from {{ ref('meeting_speaker_intro') }} i where i.meeting_speaker_intro_id = t.meeting_speaker_intro_id) or (t.topic_transcript_link_id is not null and not exists (select 1 from {{ ref('topic_transcript_link') }} l where l.topic_transcript_link_id = t.topic_transcript_link_id and l.evidence_passage is not null)) or (t.data_center_meeting_mention_id is not null and not exists (select 1 from {{ ref('data_center_meeting_mention') }} m where m.data_center_meeting_mention_id = t.data_center_meeting_mention_id and m.evidence is not null)){% endif %}"
    ]
) }}

/*
    meeting_passage_speaker (#1231): who said a quoted story-map passage, where the recording says so.
    Grain: one row per quoted passage (a topic_transcript_link evidence passage, or a data_center_meeting_mention
    excerpt) that falls inside a speaker's introduction window. PK meeting_passage_speaker_id.

    Rule (no model, nothing guessed):
      * The passage's place in the transcript is the character offset of its quoted words in event_documents.content
        (= bronze raw_text, the text the extractor scanned): the first 80 characters of each ts_headline fragment,
        <mark> tags removed. A fragment that can't be found, or whose words occur more than once, gets no speaker.
      * Each fragment takes the NEAREST PRECEDING introduction in the same recording, within 2,500 characters
        (about three minutes of speech, a usual public-comment limit, and the same window
        int_data_center_transcript__passage uses for untimed text). A nearer introduction always wins, so a later
        speaker ends the earlier one's window.
      * A two-fragment excerpt is attributed only when both fragments take the same introduction.
      * The introduction's display form is served as is: a suppressed introduction (student, minor, school board
        resident) yields a row with a null name, never an older speaker's name.
    Design: web_docs/docs/development/speaker-names-from-self-introductions.md
*/

{%- set window_chars = 2500 %}
{%- set full_scan = (not is_incremental()) or var('full_run', false) %}

with
{% if not full_scan %}
watermark as (
    -- 1-hour lookback buffer absorbs session-TZ / DST shifts and mid-run ingestion skew (#3469).
    select coalesce(max(attributed_at), '1970-01-01'::timestamp) - interval '1 hour' as wm
    from {{ this }}
),

changed_videos as (
    -- #3469: on incremental runs, recompute only recordings whose introductions,
    -- keyword-topic links, or transcripts changed since the last build.
    select distinct s.video_id
    from {{ ref('stg_bronze_meeting_speaker_intro') }} as s, watermark as w
    where s.extracted_at > w.wm::timestamptz
    union
    select distinct k.video_id
    from {{ ref('int_transcript_keyword_topic') }} as k, watermark as w
    where k._scanned_at > w.wm::timestamptz
    union
    select distinct d.video_id
    from {{ ref('event_documents') }} as d, watermark as w
    where d.document_type = 'transcript'
      and d.video_id is not null
      and d.created_at > w.wm
),
{% endif %}

intro as (
    select meeting_speaker_intro_id, video_id, char_offset, confidence, speaker_kind, speaker_display_name,
           speaker_role
    from {{ ref('meeting_speaker_intro') }}
    -- #3322: no speaker is attributed in a school board recording (the #3011 shared rule).
    where video_id not in (select video_id from {{ ref('int_school_board_recording') }})
    {% if not full_scan %}
      and video_id in (select video_id from changed_videos)
    {% endif %}
),

passage as (
    select
        'topic'::text                 as passage_source,
        l.topic_transcript_link_id    as passage_id,
        l.topic_transcript_link_id,
        null::text                    as data_center_meeting_mention_id,
        l.video_id,
        l.evidence_passage            as excerpt
    from {{ ref('topic_transcript_link') }} as l
    where l.evidence_passage is not null
      and l.video_id in (select video_id from intro)
    union all
    select
        'data_center'::text,
        m.data_center_meeting_mention_id,
        null::text,
        m.data_center_meeting_mention_id,
        m.video_id,
        m.evidence
    from {{ ref('data_center_meeting_mention') }} as m
    where m.evidence is not null
      and m.video_id in (select video_id from intro)
),

doc as (
    select distinct on (d.video_id) d.video_id, d.content
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript'
      and d.content is not null
      and d.video_id in (select video_id from passage)
    order by d.video_id, d.content_length desc nulls last
),

fragment as (
    select
        p.*,
        f.ord as fragment_no,
        left(btrim(regexp_replace(f.frag, '</?mark>', '', 'g')), 80) as needle,
        -- #3665: how many fragments the passage has (the rows unnest makes), carried on each fragment so the final
        -- filter needs no second aggregate to join back. cardinality(), not a window count: no sort of every fragment.
        cardinality(string_to_array(p.excerpt, ' … ')) as n_fragments
    from passage as p
    cross join lateral unnest(string_to_array(p.excerpt, ' … ')) with ordinality as f(frag, ord)
),

-- #3665: find all fragments of a recording against ONE in-memory copy of its transcript. A bare d.content is a TOAST
-- pointer, and every strpos/substr on it pulled the whole transcript out of TOAST again, once per fragment (about
-- 1.06M fragments). The OFFSET 0 subquery copies each transcript once (as text for character offsets, as bytes for
-- the uniqueness test), and the fragments are unnested beside that copy.
needles_by_video as (
    select
        video_id,
        array_agg(passage_source)                  as passage_sources,
        array_agg(passage_id)                      as passage_ids,
        array_agg(topic_transcript_link_id)        as topic_transcript_link_ids,
        array_agg(data_center_meeting_mention_id)  as data_center_meeting_mention_ids,
        array_agg(fragment_no)                     as fragment_nos,
        array_agg(n_fragments)                     as n_fragments,
        array_agg(needle)                          as needles
    from fragment
    where length(needle) >= 20
    group by video_id
),

recording as (
    select n.*, d.content || '' as content_text, convert_to(d.content, 'UTF8') as content_bytes
    from needles_by_video as n
    join doc as d on d.video_id = n.video_id
    offset 0
),

located as (
    select
        u.passage_source, u.passage_id, u.topic_transcript_link_id, u.data_center_meeting_mention_id, r.video_id,
        u.fragment_no, u.n_fragments,
        strpos(r.content_text, u.needle) - 1 as fragment_offset
    from recording as r
    cross join lateral unnest(
        r.passage_sources, r.passage_ids, r.topic_transcript_link_ids, r.data_center_meeting_mention_ids,
        r.fragment_nos, r.n_fragments, r.needles
    ) as u(passage_source, passage_id, topic_transcript_link_id, data_center_meeting_mention_id, fragment_no,
           n_fragments, needle)
    -- Words said more than once (a motion read twice) can't place the passage: no speaker rather than a guess.
    -- Compared as UTF-8 bytes: a match can only start on a character's first byte, so "no second match after the
    -- first one's first byte" is the same test as on characters, without counting characters again.
    -- `<= 0` means `= 0` (position is never negative). The planner guesses 0.5% of rows pass `= 0` on an expression
    -- and 33% pass `<= 0`; nearly all fragments pass, and the 0.5% guess planned nested loops further down.
    where position(convert_to(u.needle, 'UTF8')
                   in substr(r.content_bytes, position(convert_to(u.needle, 'UTF8') in r.content_bytes) + 1)) <= 0
),

-- Nearest preceding introduction without a per-fragment scan: put introductions and fragments of each recording in
-- one ordered stream (an introduction before a fragment at the same offset; at one offset the most confident
-- introduction last), keep a running count of introductions, and give each fragment the introduction that count
-- points at.
stream as (
    select video_id, char_offset as pos, 0 as is_fragment, confidence, meeting_speaker_intro_id,
           null::text as passage_source, null::text as passage_id, null::bigint as fragment_no
    from intro
    union all
    select video_id, fragment_offset, 1, null::numeric, null::text, passage_source, passage_id, fragment_no
    from located
    where fragment_offset >= 0
),

counted as (
    select s.*,
           count(s.meeting_speaker_intro_id) over (
               partition by s.video_id
               order by s.pos, s.is_fragment, s.confidence nulls last, s.meeting_speaker_intro_id
               rows between unbounded preceding and current row
           ) as intro_seq
    from stream as s
),

intro_by_seq as (
    select video_id, intro_seq, meeting_speaker_intro_id, pos as intro_pos
    from counted
    where is_fragment = 0
),

assigned as (
    select
        l.passage_source, l.passage_id, l.topic_transcript_link_id, l.data_center_meeting_mention_id, l.video_id,
        l.fragment_no, l.fragment_offset, l.n_fragments,
        case when l.fragment_offset - i.intro_pos <= {{ window_chars }} then i.meeting_speaker_intro_id end
            as meeting_speaker_intro_id,
        case when l.fragment_offset - i.intro_pos <= {{ window_chars }} then i.intro_pos end as intro_char_offset
    from located as l
    join counted as c
        on c.is_fragment = 1 and c.passage_source = l.passage_source and c.passage_id = l.passage_id
       and c.fragment_no = l.fragment_no
    left join intro_by_seq as i
        on i.video_id = c.video_id and i.intro_seq = c.intro_seq and c.intro_seq > 0
    where l.fragment_offset >= 0
),

per_passage as (
    select
        passage_source, passage_id,
        min(topic_transcript_link_id)          as topic_transcript_link_id,
        min(data_center_meeting_mention_id)    as data_center_meeting_mention_id,
        min(video_id)                          as video_id,
        min(fragment_offset)                   as passage_char_offset,
        min(meeting_speaker_intro_id)          as meeting_speaker_intro_id,
        min(intro_char_offset)                 as intro_char_offset,
        max(n_fragments)                       as n_fragments,
        count(*)                               as n_located,
        count(distinct meeting_speaker_intro_id) as n_intros,
        count(*) filter (where meeting_speaker_intro_id is null) as n_unassigned
    from assigned
    group by passage_source, passage_id
)

-- Provenance (#1386): how near the introduction is and whether a ">>" turn marker sits between it and the passage.
, scored as (
    select
        p.*,
        i.pattern_id,
        -- #3665: read from this PK join, not a second join to `intro` at the end. Per-passage intro ids come only
        -- from `intro` (school board recordings already removed), so that join filtered nothing.
        i.speaker_kind,
        i.speaker_display_name,
        i.speaker_role,
        d.content is not null
          and strpos(substr(d.content, p.intro_char_offset + 1, greatest(p.passage_char_offset - p.intro_char_offset, 0)), '>>') > 0
            as turn_marker_between,
        p.passage_char_offset - p.intro_char_offset as gap_chars
    from per_passage as p
    join {{ ref('meeting_speaker_intro') }} as i on i.meeting_speaker_intro_id = p.meeting_speaker_intro_id
    left join doc as d on d.video_id = p.video_id
    -- #3469: filter before substr(d.content, ...) so rejected passages never read TOAST content.
    where p.n_intros = 1
      and p.n_unassigned = 0
      and p.n_located = p.n_fragments
),

ruled as (
    select
        sc.*,
        case
            when sc.turn_marker_between                                  then 'passage_after_turn_marker'
            when sc.pattern_id = 'next_speaker'                          then 'passage_chair_call_window'
            when sc.gap_chars <= 600                                     then 'passage_intro_near'
            else 'passage_intro_window'
        end as rule_key
    from scored as sc
)

select
    md5(p.passage_source || '|' || p.passage_id)::text as meeting_passage_speaker_id,
    p.passage_source::text                  as passage_source,
    p.topic_transcript_link_id::text        as topic_transcript_link_id,
    p.data_center_meeting_mention_id::text  as data_center_meeting_mention_id,
    p.video_id::text                        as video_id,
    p.passage_char_offset::integer          as passage_char_offset,
    p.meeting_speaker_intro_id::text        as meeting_speaker_intro_id,
    p.intro_char_offset::integer            as intro_char_offset,
    p.speaker_kind::text                    as speaker_kind,
    p.speaker_display_name::text            as speaker_display_name,
    p.speaker_role::text                    as speaker_role,
    (case when p.speaker_kind = 'official' and p.rule_key in ('passage_intro_near', 'passage_intro_window')
          then 'official_roster_match' else r.attribution_method end)::text as attribution_method,
    (case when p.speaker_kind = 'official' and p.rule_key = 'passage_intro_near' then 0.90
          when p.speaker_kind = 'official' and p.rule_key = 'passage_intro_window' then 0.60
          else r.attribution_confidence end)::numeric(3, 2) as attribution_confidence,
    {{ attribution_tier("(case when p.speaker_kind = 'official' and p.rule_key = 'passage_intro_near' then 0.90 when p.speaker_kind = 'official' and p.rule_key = 'passage_intro_window' then 0.60 else r.attribution_confidence end)") }}::text as attribution_tier,
    ('"' || case p.pattern_id
        when 'my_name_is' then 'my name is' when 'i_am_live' then 'I''m ... I live' when 'i_am_name' then 'hi, I''m ...'
        when 'this_is_from' then 'this is ... from' when 'greeting_name' then 'good evening ... here'
        else 'next speaker is' end || ' ..." at character ' || p.intro_char_offset::text
        || ', ' || p.gap_chars::text || ' characters before the passage'
        || case when p.turn_marker_between then ', with a ">>" turn marker between' else '' end)::text as attribution_evidence,
    '{{ var("speaker_attribution_version") }}'::text as attribution_version,
    now()::timestamp                        as attributed_at
from ruled as p
join {{ ref('speaker_attribution_rules') }} as r on r.rule_key = p.rule_key
