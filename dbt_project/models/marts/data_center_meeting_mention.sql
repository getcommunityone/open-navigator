/*
    Data centers discussed in meeting transcripts (#445, sibling of data_center_agenda_item).
    Grain: one row per (transcript, passage), from two sources (#2904): YouTube recordings (source 'youtube') and
    Open Publica meetings (source 'openpublica', transcripts in bronze_openpublica_transcript, place, date and title
    from meeting_openpublica). An Open Publica meeting that is also a YouTube recording we read counts once, as the
    YouTube row (int_data_center_openpublica__passage). video_id is the meeting key every reader joins on: the YouTube
    id, or 'openpublica:' || meeting_id for Open Publica rows (meeting_id holds the bare id). A passage is a ~3-minute window of timed
    caption cues, or a 2,500-character window of the transcript text when it has no timing
    (int_data_center_transcript__passage).

    A row exists only when the passage's own words say "data center" / "data centre" /
    "datacenter" / "hyperscale(r)" and ts_headline produces a <mark>ed excerpt from them:
    no metadata-only matches. Place, date and title come from event_youtube_with_jurisdiction,
    so junk/non-government channels are already gated out. A LocalView recording that isn't in that view takes them
    from int_recorded_meeting__placed, with the same gate (#2931).

    A meeting recorded twice (two YouTube channels, or a clip of one item) has the passages of one recording (#3010).

    Site link (data_center_site_id, site_match_basis), best first:
      named_in_passage  the passage names a tracked site (site name or project, 6+ characters)
                        in the video's state;
      nearby_site       the video's jurisdiction is one of the governments around a site
                        (int_data_center_site__jurisdiction); when several, the one whose owner
                        is named in the passage, then by site name;
      null              a data center was discussed where no Epoch site is known.
    match_strength is site_specific when the passage names the linked site, its project or
    (for a nearby site) its owner; otherwise data_center.
    No LLM: plain Postgres text matching, rebuilt on every dbt run.
*/

{%- set dc_regex = data_center_regex() %}

with passages as (
    select 'youtube'::text as source, null::text as meeting_id, video_id, passage_index, start_seconds, passage_text
    from {{ ref('int_data_center_transcript__passage') }}
    union all
    -- #2904: Open Publica meetings not already read as a YouTube recording. video_id is the meeting key every
    -- reader joins on (distinct meetings, lean, comments); for these rows it is 'openpublica:' || meeting_id.
    select 'openpublica'::text, meeting_id, 'openpublica:' || meeting_id, passage_index, start_seconds, passage_text
    from {{ ref('int_data_center_openpublica__passage') }}
),

videos as (
    select
        video_id,
        nullif(trim(video_url), '')          as video_url,
        nullif(trim(title), '')              as meeting_title,
        -- A video dated in the future has a wrong source date (#472, e.g. 2029-10-12): unknown is better than wrong.
        case when event_date::date > current_date then null else event_date::date end as meeting_date,
        nullif(trim(jurisdiction_id), '')    as jurisdiction_id,
        nullif(trim(jurisdiction_name), '')  as jurisdiction_name,
        nullif(trim(state_code), '')         as state_code
    from {{ ref('event_youtube_with_jurisdiction') }}
    where video_id in (select video_id from passages where source = 'youtube')

    union all

    select
        'openpublica:' || m.meeting_id,
        coalesce(nullif(trim(m.video_url), ''), nullif(trim(m.openpublica_url), '')),
        nullif(trim(m.title), ''),
        case when m.meeting_date > current_date then null else m.meeting_date end,
        nullif(trim(m.jurisdiction_id), ''),
        nullif(trim(m.jurisdiction_name), ''),
        nullif(trim(m.state_code), '')
    from {{ ref('meeting_openpublica') }} as m
    where m.meeting_id in (select meeting_id from passages where source = 'openpublica')

    union all

    -- #2931: LocalView recordings aren't in bronze_event_youtube, so the YouTube view has no place for them. They take
    -- the place, date and title the recorded-meeting catalog gives them, unless their channel is gated as junk. School boards and
    -- videos that aren't meetings leave in `base`, whose lists read these recordings too (int_uncatalogued_recording).
    select
        r.video_id,
        null::text,
        nullif(trim(r.title), ''),
        r.meeting_date,
        r.jurisdiction_id,
        nullif(trim(r.jurisdiction_name), ''),
        nullif(trim(r.state_code), '')
    from {{ ref('int_recorded_meeting__placed') }} as r
    where r.video_id in (select video_id from passages where source = 'youtube')
      and not exists (select 1 from {{ source('bronze', 'bronze_event_youtube') }} as b where b.video_id = r.video_id)
      and not exists (
          select 1
          from intermediate.int_localview_youtube_video_channels as lv
          inner join {{ ref('int_youtube_gated_channel') }} as g on g.channel_id = lv.channel_id
          where lv.video_id = r.video_id
      )
),

sites as (
    select
        data_center_site_id,
        site_name,
        state_code,
        nullif(btrim(regexp_replace(owner, '\s*\((speculative|likely)\)\s*$', '', 'i')), '') as owner_term
    from (select * from {{ ref('data_center_site') }} where source = 'epoch')
),

-- Site and project names a passage can name; short names are skipped so a common word can't link.
site_terms as (
    select data_center_site_id, state_code, site_name as term
    from (select * from {{ ref('data_center_site') }} where source = 'epoch')
    where state_code is not null and length(site_name) >= 6
    union
    select data_center_site_id, state_code,
           btrim(regexp_replace(project, '\s*\((speculative|likely)\)\s*$', '', 'i'))
    from (select * from {{ ref('data_center_site') }} where source = 'epoch')
    where state_code is not null
      and length(btrim(regexp_replace(project, '\s*\((speculative|likely)\)\s*$', '', 'i'))) >= 6
),

base as (
    select
        p.source,
        p.meeting_id,
        p.video_id,
        p.passage_index,
        p.start_seconds,
        p.passage_text,
        v.video_url,
        v.meeting_title,
        v.meeting_date,
        v.jurisdiction_id,
        v.jurisdiction_name,
        v.state_code
    from passages as p
    inner join videos as v on v.video_id = p.video_id
    -- #3011: a school board recording is never counted (AGENTS.md, minors and students), whatever it is filed under.
    where p.video_id not in (select video_id from {{ ref('int_school_board_recording') }})
      -- #3009: a recap, highlight reel, news conference, ceremony or news programme is not a meeting of a public body.
      and p.video_id not in (select video_id from {{ ref('int_not_a_meeting_recording') }})
),

named as (
    select b.video_id, b.passage_index, t.data_center_site_id, t.term
    from base as b
    inner join site_terms as t
        on t.state_code = b.state_code
       and b.passage_text ~* ('\y' || regexp_replace(t.term, '([.^$*+?()\[\]{}|\\-])', '\\\1', 'g') || '\y')
),

nearby as (
    select
        b.video_id,
        b.passage_index,
        l.data_center_site_id,
        s.site_name,
        case
            when s.owner_term is not null and length(s.owner_term) >= 4
             and b.passage_text ~* ('\y' || regexp_replace(s.owner_term, '([.^$*+?()\[\]{}|\\-])', '\\\1', 'g') || '\y')
                then s.owner_term
        end as owner_named
    from base as b
    inner join {{ ref('int_data_center_site__jurisdiction') }} as l on l.jurisdiction_id = b.jurisdiction_id
    inner join sites as s on s.data_center_site_id = l.data_center_site_id
),

site_pick as (
    select distinct on (video_id, passage_index)
        video_id, passage_index, data_center_site_id, site_term, site_match_basis, is_site_specific
    from (
        select video_id, passage_index, data_center_site_id, term as site_term,
               'named_in_passage' as site_match_basis, true as is_site_specific,
               1 as pick_rank, length(term) as term_len, term as tiebreak
        from named
        union all
        select video_id, passage_index, data_center_site_id, owner_named,
               'nearby_site', owner_named is not null,
               case when owner_named is not null then 2 else 3 end, 0, site_name
        from nearby
    ) as candidates
    order by video_id, passage_index, pick_rank, term_len desc, tiebreak, data_center_site_id
),

with_evidence as (
    select
        b.*,
        sp.data_center_site_id,
        sp.site_match_basis,
        coalesce(sp.is_site_specific, false) as is_site_specific,
        sp.site_term,
        ts_headline(
            'english',
            b.passage_text,
            case
                when sp.site_term is not null
                    then {{ data_center_headline_tsquery() }} || phraseto_tsquery('english', sp.site_term)
                else {{ data_center_headline_tsquery() }}
            end,
            'StartSel=<mark>, StopSel=</mark>, MaxFragments=2, MaxWords=35, MinWords=12, FragmentDelimiter=" … "'
        ) as evidence,
        array_remove(array[
            case when b.passage_text ~* '\ydata[ -]?centers?\y' then 'data center' end,
            case when b.passage_text ~* '\ydata[ -]?centres?\y' then 'data centre' end,
            case when b.passage_text ~* '\ydatacent(er|re)s?\y' then 'datacenter' end,
            case when b.passage_text ~* '\yhyperscal(e|er|ers)?\y' then 'hyperscale' end,
            sp.site_term
        ], null) as match_terms
    from base as b
    left join site_pick as sp
        on sp.video_id = b.video_id and sp.passage_index = b.passage_index
),

known_jurisdictions as (
    select jurisdiction_id, name as jurisdiction_name from {{ ref('jurisdictions') }}
),

-- #3010: one recording of a meeting posted twice (two channels, or a clip). The one Jev has read is kept, else the longer,
-- so a paid reading is never lost with the copy.
kept as (
    select
        e.video_id,
        exists (
            select 1 from {{ ref('stg_jev__transcript_screen') }} as j
            where j.video_id = e.video_id and j.is_current_question_version
        ) as is_read
    from (select distinct video_id from with_evidence where evidence like '%<mark>%') as e
),

copy as (
    select distinct d.video_id
    from {{ ref('int_meeting_copy__youtube_direct') }} as d
    join kept as a on a.video_id = d.video_id
    join kept as b on b.video_id = d.other_id
    where (b.is_read and not a.is_read) or (b.is_read = a.is_read and d.is_shorter)
)

select
    -- YouTube ids keep their original hash (other marts join on it); Open Publica's carries its source.
    (case when e.source = 'youtube' then md5(e.video_id || '|' || e.passage_index::text)
          else md5('openpublica|' || e.meeting_id || '|' || e.passage_index::text) end)::text as data_center_meeting_mention_id,
    e.source::text                                                  as source,
    e.meeting_id::text                                              as meeting_id,
    e.video_id::text                                                as video_id,
    coalesce(e.video_url, case when e.source = 'youtube' then 'https://www.youtube.com/watch?v=' || e.video_id end)::text as video_url,
    e.meeting_title::text                                           as meeting_title,
    e.meeting_date::date                                            as meeting_date,
    j.jurisdiction_id::text                                         as jurisdiction_id,
    coalesce(e.jurisdiction_name, j.jurisdiction_name)::text        as jurisdiction_name,
    e.state_code::text                                              as state_code,
    (case when e.state_code is not null then {{ state_code_to_name('e.state_code') }} end)::text as state,
    e.passage_index::int                                            as passage_index,
    e.start_seconds::numeric(12, 3)                                 as start_seconds,
    e.evidence::text                                                as evidence,
    e.match_terms::text[]                                           as match_terms,
    (case when e.is_site_specific then 'site_specific' else 'data_center' end)::text as match_strength,
    e.data_center_site_id::text                                     as data_center_site_id,
    e.site_match_basis::text                                        as site_match_basis
from with_evidence as e
left join known_jurisdictions as j on j.jurisdiction_id = e.jurisdiction_id
where e.evidence like '%<mark>%'
  and not exists (select 1 from copy as c where c.video_id = e.video_id)
