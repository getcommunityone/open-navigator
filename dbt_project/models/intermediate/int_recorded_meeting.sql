{{
    config(
        materialized='table',
        tags=['intermediate', 'transcripts', 'meeting_body'],
        indexes=[
            {'columns': ['video_id'], 'unique': True},
            {'columns': ['jurisdiction_id'], 'type': 'btree'}
        ]
    )
}}

/*
    Recorded meetings (#2821): one row per distinct meeting with a usable transcript, the same catalog
    recorded_meeting_year counts (#1140, #2596), with its title and the government's type.

    GRAIN: one row per video_id.
      - every dated transcript in event_documents with a search vector (localview, openpublica, YouTube captions, ...),
        placed by event_documents; and
      - every meeting video in event_youtube_with_jurisdiction (junk channels gated out) with a transcript in
        stg_bronze_event_youtube_transcript, placed by that catalog.
    A meeting in both is one row, placed by event_documents. Student-event videos and meetings with no date, or a date
    in the future, are left out, as in recorded_meeting_year. jurisdiction_id is kept only when jurisdictions knows it.

    recorded_meeting_year aggregates this model (#2848), so the share denominator and this meeting list are one catalog.
*/

with transcripts as (
    select distinct video_id
    from {{ ref('stg_bronze_event_youtube_transcript') }}
),

youtube as (
    select distinct on (e.video_id)
        e.video_id,
        case when e.event_date > current_date then null else e.event_date end as meeting_date,
        nullif(trim(e.state_code), '')                                        as state_code,
        nullif(trim(e.state), '')                                             as state,
        nullif(trim(e.jurisdiction_id), '')                                   as jurisdiction_id,
        nullif(trim(e.jurisdiction_name), '')                                 as jurisdiction_name,
        nullif(trim(e.jurisdiction_type), '')                                 as jurisdiction_type,
        nullif(trim(e.title), '')                                             as title
    from {{ ref('event_youtube_with_jurisdiction') }} as e
    inner join transcripts as t on t.video_id = e.video_id
    where nullif(trim(e.video_id), '') is not null
    order by e.video_id, e.event_date desc nulls last
),

documents as (
    select distinct on (d.video_id)
        d.video_id,
        d.event_date                          as meeting_date,
        nullif(trim(d.document_source), '')   as document_source,
        nullif(trim(d.state_code), '')        as state_code,
        nullif(trim(d.state), '')             as state,
        nullif(trim(d.jurisdiction_name), '') as jurisdiction_name,
        nullif(trim(d.jurisdiction_type), '') as jurisdiction_type,
        nullif(trim(d.event_title), '')       as title
    from {{ ref('event_documents') }} as d
    where d.document_type = 'transcript'
      and nullif(trim(d.video_id), '') is not null
      and d.content_tsv is not null
      and d.event_date is not null
      and d.event_date <= current_date
      and nullif(trim(d.state_code), '') is not null
    order by d.video_id, d.content_length desc nulls last
),

-- #2918: a transcript not in the YouTube catalog still gets its place: Open Publica's own match, then the jurisdiction
-- with the same state, name and type, then the only jurisdiction with that state and name. In 41,766 Open Publica
-- meetings where the crosswalk and the unique-name match both resolve, they agree in all of them.
-- #4660: a city that shares its name with a town never matched. Transcripts also say municipality, which
-- jurisdictions stores as city or town. After the unique matches, a city or town meeting takes the one
-- government of that name; when the city and the town are both governments, it takes the city. Consolidated
-- city-counties use the hand-checked seed. A school district or county name is left to the typed match.
openpublica_place as (
    select 'openpublica:' || o.meeting_id::text as video_id, max(o.jurisdiction_id::text) as jurisdiction_id
    from {{ ref('meeting_openpublica') }} as o
    where o.jurisdiction_id is not null
    group by 1
),

-- A YouTube catalog id counts only when jurisdictions knows it (old ids such as municipality_0177256 fall through).
known_place as (
    select jurisdiction_id::text as jurisdiction_id from {{ ref('jurisdictions') }}
),

named_typed_place as (
    select state_code::text as state_code, name::text as name, jurisdiction_type::text as jurisdiction_type,
           min(jurisdiction_id::text) as jurisdiction_id
    from {{ ref('jurisdictions') }}
    group by 1, 2, 3
    having count(*) = 1
),

named_place as (
    select state_code::text as state_code, name::text as name, min(jurisdiction_id::text) as jurisdiction_id
    from {{ ref('jurisdictions') }}
    group by 1, 2
    having count(*) = 1
),

-- One government city or town of that name. In Massachusetts the town is often the government and the
-- Census city is not, so this follows is_government rather than always taking the city.
municipal_government as (
    select state_code::text as state_code, name::text as name, min(jurisdiction_id::text) as jurisdiction_id
    from {{ ref('jurisdictions') }}
    where jurisdiction_type in ('city', 'town')
      and is_government
    group by 1, 2
    having count(*) = 1
),

-- Norwalk, CT: the city and the town are both governments. The city is the one that holds the meetings.
city_when_town_also_government as (
    select state_code::text as state_code, name::text as name,
           min(jurisdiction_id::text) filter (where jurisdiction_type = 'city') as jurisdiction_id
    from {{ ref('jurisdictions') }}
    where jurisdiction_type in ('city', 'town')
    group by 1, 2
    having count(*) filter (where jurisdiction_type = 'city' and is_government) = 1
       and count(*) filter (where jurisdiction_type = 'city') = 1
       and count(*) filter (where jurisdiction_type = 'town' and is_government) >= 1
),

-- #4678: reviewed YouTube channel/video overrides (including NULL = unattributed citizen media) apply to the
-- documents leg too, so a LocalView/transcript copy of a reviewed video never keeps its wrong source place.
youtube_override as (
    select
        video_id::text        as video_id,
        jurisdiction_id::text as jurisdiction_id,
        state_code::text      as state_code,
        state::text           as state
    from {{ ref('int_youtube__attribution_override') }}
),

-- #4810: LocalView videos absent from bronze_event_youtube still need reviewed channel/video overrides
-- (e.g. Ypsilanti Township UCu73ZXEpzlx-clzs0Cg-6UQ, tagged under jurisdiction_name='Ypsilanti' with st_fips=2689160,
-- while City of Ypsilanti st_fips=2689140 shares the same name). Per-video rows win over channel-wide rows.
override_seed as (
    select
        nullif(trim(channel_id), '')        as channel_id,
        nullif(trim(video_id), '')          as video_id,
        nullif(trim(jurisdiction_id), '')   as jurisdiction_id,
        upper(nullif(trim(state_code), '')) as state_code
    from {{ ref('youtube_channel_attribution_override') }}
),

state_names as (
    select distinct on (state_code)
        state_code::text as state_code,
        state_name::text as state
    from {{ ref('jurisdictions') }}
    where state_code is not null and state_name is not null
    order by state_code, state_name
),

localview_override as (
    select distinct on (lv.video_id)
        lv.video_id::text                                      as video_id,
        case when vo.video_id is not null then vo.jurisdiction_id
             else cd.jurisdiction_id end                       as jurisdiction_id,
        coalesce(
            j.state_code,
            case when vo.video_id is not null then vo.state_code else cd.state_code end
        )                                                      as state_code,
        coalesce(j.state_name, sn.state)                       as state
    from intermediate.int_localview_youtube_video_channels as lv
    left join override_seed as vo on vo.video_id = lv.video_id
    left join override_seed as cd on cd.channel_id = lv.channel_id and cd.video_id is null
    left join {{ ref('jurisdictions') }} as j
        on j.jurisdiction_id::text = case when vo.video_id is not null then vo.jurisdiction_id
                                          else cd.jurisdiction_id end
    left join state_names as sn
        on sn.state_code = case when vo.video_id is not null then vo.state_code else cd.state_code end
    where vo.video_id is not null or cd.channel_id is not null
    order by lv.video_id, (vo.video_id is not null) desc
),

-- #4669: hand-checked corrections when a transcript source files a place under the wrong state
-- (e.g. LocalView and YouTube captions file Hammond, IN under Hammond, IL). Wins ahead of catalog and name matches.
source_correction as (
    select
        document_source::text   as document_source,
        state_code::text        as state_code,
        jurisdiction_name::text as jurisdiction_name,
        jurisdiction_id::text   as jurisdiction_id
    from {{ ref('source_place_correction') }}
),

alias_place as (
    select state_code::text as state_code, name::text as name, jurisdiction_id::text as jurisdiction_id
    from {{ ref('consolidated_government_alias') }}
),

meetings as (
    select
        d.video_id,
        d.meeting_date,
        case when yo.video_id is not null then yo.state_code
             when lvo.video_id is not null then lvo.state_code
             else d.state_code end                                              as state_code,
        case when yo.video_id is not null then yo.state
             when lvo.video_id is not null then lvo.state
             else coalesce(d.state, case when y.state_code = d.state_code then y.state end) end as state,
        case when yo.video_id is not null then yo.jurisdiction_id
             when lvo.video_id is not null then lvo.jurisdiction_id
             else coalesce(
                 sc.jurisdiction_id,
                 case when y.state_code = d.state_code and y.jurisdiction_name = d.jurisdiction_name
                      then yk.jurisdiction_id end,
                 op.jurisdiction_id, nt.jurisdiction_id, np.jurisdiction_id,
                 case when coalesce(d.jurisdiction_type, y.jurisdiction_type, '') in ('', 'municipality', 'city', 'town')
                      then mg.jurisdiction_id end,
                 case when coalesce(d.jurisdiction_type, y.jurisdiction_type, '') in ('', 'municipality', 'city', 'town')
                      then cg.jurisdiction_id end,
                 case when coalesce(d.jurisdiction_type, y.jurisdiction_type, '') in ('', 'municipality', 'city', 'town')
                      then al.jurisdiction_id end
             ) end                                                              as jurisdiction_id,
        d.jurisdiction_name,
        coalesce(d.jurisdiction_type, y.jurisdiction_type)                      as jurisdiction_type,
        coalesce(d.title, y.title)                                              as title
    from documents as d
    left join youtube_override as yo on yo.video_id = d.video_id
    left join localview_override as lvo on lvo.video_id = d.video_id
    left join source_correction as sc
        on sc.document_source = d.document_source
       and sc.state_code = d.state_code
       and sc.jurisdiction_name = d.jurisdiction_name
    left join youtube as y on y.video_id = d.video_id
    left join known_place as yk on yk.jurisdiction_id = y.jurisdiction_id
    left join openpublica_place as op on op.video_id = d.video_id
    left join named_typed_place as nt
        on nt.state_code = d.state_code and nt.name = d.jurisdiction_name and nt.jurisdiction_type = d.jurisdiction_type
    left join named_place as np on np.state_code = d.state_code and np.name = d.jurisdiction_name
    left join municipal_government as mg on mg.state_code = d.state_code and mg.name = d.jurisdiction_name
    left join city_when_town_also_government as cg on cg.state_code = d.state_code and cg.name = d.jurisdiction_name
    left join alias_place as al on al.state_code = d.state_code and al.name = d.jurisdiction_name


    union all

    select y.video_id, y.meeting_date, y.state_code, y.state,
           coalesce(
               yk2.jurisdiction_id,
               ynp.jurisdiction_id,
               case when coalesce(y.jurisdiction_type, '') in ('', 'municipality', 'city', 'town')
                    then ymg.jurisdiction_id end,
               case when coalesce(y.jurisdiction_type, '') in ('', 'municipality', 'city', 'town')
                    then ycg.jurisdiction_id end,
               case when coalesce(y.jurisdiction_type, '') in ('', 'municipality', 'city', 'town')
                    then yal.jurisdiction_id end
           ),
           y.jurisdiction_name, y.jurisdiction_type, y.title
    from youtube as y
    left join known_place as yk2 on yk2.jurisdiction_id = y.jurisdiction_id
    left join named_place as ynp on ynp.state_code = y.state_code and ynp.name = y.jurisdiction_name
    left join municipal_government as ymg on ymg.state_code = y.state_code and ymg.name = y.jurisdiction_name
    left join city_when_town_also_government as ycg on ycg.state_code = y.state_code and ycg.name = y.jurisdiction_name
    left join alias_place as yal on yal.state_code = y.state_code and yal.name = y.jurisdiction_name
    where not exists (select 1 from documents as d where d.video_id = y.video_id)
)

select
    m.video_id::text                                            as video_id,
    m.meeting_date::date                                        as meeting_date,
    coalesce(j.state_code, m.state_code)::text                  as state_code,
    coalesce(j.state_name, m.state)::text                       as state,
    j.jurisdiction_id::text                                     as jurisdiction_id,
    m.jurisdiction_name::text                                   as jurisdiction_name,
    coalesce(j.jurisdiction_type, m.jurisdiction_type)::text    as jurisdiction_type,
    m.title::text                                               as title
from meetings as m
left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id::text = m.jurisdiction_id
where m.meeting_date is not null
  and not exists (
      select 1 from {{ ref('student_event_video') }} as sv where sv.video_id = m.video_id
  )
