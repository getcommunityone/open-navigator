/*
public.place_platform_meeting — meetings read from meeting platforms (gold.platform_meeting: CivicPlus Agenda Center,
CivicClerk, Granicus, Legistar, Swagit, Vimeo, IQM2...) dated 2025-01-01 or later, for a place's own meeting list
(#4605). GET /api/meetings?jurisdiction_id=…&sort=recent reads it as its own leg, labelled by the records it links to
(Agenda / Minutes / Video), never as a transcribed or analyzed meeting.

WHY: these meetings showed only on the meeting-documents page, so a place whose meetings we read from its platform but
never transcribed had an empty list.

INCLUSION:
  * the government resolves in jurisdictions (platform_meeting keeps a null FK otherwise);
  * dated 2025-01-01 or later and not later than today at build time (the API re-checks today at request time);
  * it links at least one record: an agenda, minutes or a video. A listing with none (a calendar entry, a cancelled or
    future meeting) is left out: there is nothing to show for it;
  * a video-only row's title must name a public meeting (meeting_title_regex), because a government's video channel
    (Vimeo) also posts festivals and sports. Rows with an agenda or minutes are meetings by their nature.

DEDUPLICATION (precision first: a distinct meeting is never dropped for a guess):
  1. Within the platforms: rows for the same place, date and body name (body_name, else title, keyed by
     platform_meeting_body_key: letters and digits only, case folded, without dates, times or a Granicus field prefix)
     are one meeting, for example a Granicus event and its clip, or a Granicus and a Legistar listing. The row with the most records wins
     (video, then minutes, then agenda), then the lowest platform_meeting_id. A row with neither a body name nor a
     title is its own meeting. CivicPlus Agenda Center lists files, so its key is the file's own id, never the board's
     name (platform_meeting_file_key, #5716): only the copies of one file on a site's two addresses merge.
  2. Against the meetings the list already holds for the place (transcribed: place_transcribed_meeting; analyzed:
     event_meeting by its meeting_body_type place): a platform meeting is the same meeting when it has the same place
     and date and either (a) both body types are known and equal, or (b) a body type is unknown and the place has
     exactly one listed meeting and exactly one platform meeting that day, or (c) its agenda or minutes are already
     attached to a listed recording as that meeting's own (meeting_official_document, #5760). Those rows are dropped here.
  3. Against Open Publica (meeting_openpublica, shown by the API only with include_openpublica): the same rule, but
     the row is kept and openpublica_meeting_id names the Open Publica meeting; the API drops it when that leg is on.
     Open Publica's date is often a day late, so its day here is meeting_source_map's, the one the list shows (#5707).
  A CivicPlus row matches in 2 only by (b) or (c), and in 3 only by (b): its body type is served and filtered on, never matched (#5716).

body_type is classified from body_name, else title, with the meeting_body_type_pattern seed, exactly as
meeting_body_type does ('governing_board' resolved by the government's type). Null when no pattern names a body.

agenda_items: up to three items of the agenda, in its own words (bronze_meeting_agenda_item, #5814), so a card says what
the meeting was about. Null when the agenda has not been read, or nothing in it passed the rules.

This model feeds no trend and no denominator: recorded_meeting_year and every share stay on transcribed meetings.

GRAIN: one row per platform meeting kept for a place list.
PK   : platform_meeting_id.
FK   : platform_meeting_id -> platform_meeting; jurisdiction_id -> jurisdictions (not null).

SOURCE : platform_meeting, jurisdictions, place_transcribed_meeting, meeting_official_document, event_meeting, meeting_body_type,
         bronze.bronze_meeting_agenda_item, meeting_openpublica, meeting_source_map, meeting_body_type_pattern, meeting_body_type_label.
TARGET : public.place_platform_meeting (served via publish_public_serving).
*/

with

platform as (
    select
        p.platform_meeting_id,
        p.platform,
        p.jurisdiction_id,
        j.name                                  as jurisdiction_name,
        j.jurisdiction_type,
        coalesce(nullif(trim(p.state_code), ''), j.state_code)  as state_code,
        coalesce(nullif(trim(p.state), ''), j.state_name)       as state,
        p.meeting_date,
        nullif(trim(p.title), '')               as title,
        nullif(trim(p.body_name), '')           as body_name,
        nullif(trim(p.agenda_url), '')          as agenda_url,
        nullif(trim(p.minutes_url), '')         as minutes_url,
        nullif(trim(p.video_url), '')           as video_url,
        nullif(trim(p.detail_url), '')          as detail_url
    from {{ ref('platform_meeting') }} as p
    inner join {{ ref('jurisdictions') }} as j
        on j.jurisdiction_id = p.jurisdiction_id
    left join {{ ref('stg_bronze_platform_meeting') }} as s
        on s.platform_meeting_id = p.platform_meeting_id
    where p.meeting_date >= date '2025-01-01'
      and p.meeting_date <= current_date
      and not coalesce(s.is_canceled, false)
      and coalesce(p.title, '') !~* '{{ canceled_meeting_title_regex() }}'
),

with_records as (
    select *
    from platform
    where (agenda_url is not null or minutes_url is not null or video_url is not null)
      and (
          agenda_url is not null
          or minutes_url is not null
          or coalesce(title, body_name) ~* '{{ meeting_title_regex() }}'
      )
),

patterns as (
    select priority::int as priority, pattern, body_type
    from {{ ref('meeting_body_type_pattern') }}
),

names as (
    select platform_meeting_id, 1 as source_rank, body_name as name from with_records where body_name is not null
    union all
    select platform_meeting_id, 2, title from with_records where title is not null
),

classified as (
    select
        n.platform_meeting_id,
        n.source_rank,
        (
            select pt.body_type
            from patterns as pt
            where n.name ~* pt.pattern
            order by pt.priority
            limit 1
        ) as raw_type
    from names as n
),

best_type as (
    select distinct on (platform_meeting_id) platform_meeting_id, raw_type
    from classified
    where raw_type is not null
      and raw_type <> 'none'
    order by platform_meeting_id, source_rank
),

typed as (
    select
        w.*,
        case
            when b.raw_type is null then null
            when b.raw_type <> 'governing_board' then b.raw_type
            when w.jurisdiction_type ilike '%county%' then 'county_commission'
            when w.jurisdiction_type ilike '%school%' then 'school_board'
            else 'council'
        end as body_type,
        -- Same place, date and body name = one meeting (step 1); a row with no name is its own key. A CivicPlus row is
        -- one file, so its key is the file's id (#5716).
        case
            when w.platform = 'civicplus_agenda_center'
                then {{ platform_meeting_file_key('w.agenda_url', 'w.minutes_url', 'w.platform_meeting_id') }}
            else coalesce(
                nullif({{ platform_meeting_body_key('coalesce(w.body_name, w.title)') }}, ''),
                'id:' || w.platform_meeting_id
            )
        end as body_key
    from with_records as w
    left join best_type as b
        on b.platform_meeting_id = w.platform_meeting_id
),

one_per_meeting as (
    select distinct on (jurisdiction_id, meeting_date, body_key)
        *,
        -- The body type steps 2 and 3 may match on. A CivicPlus board's type is shared by its other files that day, and
        -- by other boards' files, so it matches none of them: only the one-to-one day rule does (#5716).
        case when platform <> 'civicplus_agenda_center' then body_type end as match_type
    from typed
    order by
        jurisdiction_id, meeting_date, body_key,
        (video_url is not null) desc,
        (minutes_url is not null) desc,
        (agenda_url is not null) desc,
        platform_meeting_id
),

platform_day as (
    select jurisdiction_id, meeting_date, count(*) as n
    from one_per_meeting
    group by 1, 2
),

-- Meetings a place's list already holds from 2025 on (step 2): transcribed and analyzed, with their body type.
listed as (
    select t.jurisdiction_id, t.meeting_date, bt.body_type
    from {{ ref('place_transcribed_meeting') }} as t
    left join {{ ref('meeting_body_type') }} as bt
        on bt.video_id = t.video_id

    union all

    select bt.jurisdiction_id, bt.meeting_date, bt.body_type
    from {{ ref('event_meeting') }} as em
    inner join {{ ref('meeting_body_type') }} as bt
        on bt.video_id = em.video_id
    where bt.jurisdiction_id is not null
      and bt.meeting_date >= date '2025-01-01'
),

listed_day as (
    select jurisdiction_id, meeting_date, count(*) as n
    from listed
    group by 1, 2
),

same_as_listed as (
    select distinct p.platform_meeting_id
    from one_per_meeting as p
    inner join listed as l
        on l.jurisdiction_id = p.jurisdiction_id
       and l.meeting_date = p.meeting_date
    inner join listed_day as ld
        on ld.jurisdiction_id = p.jurisdiction_id
       and ld.meeting_date = p.meeting_date
    inner join platform_day as pd
        on pd.jurisdiction_id = p.jurisdiction_id
       and pd.meeting_date = p.meeting_date
    where l.body_type = p.match_type
       or ((l.body_type is null or p.match_type is null) and ld.n = 1 and pd.n = 1)
),

-- The recording's own page already has this agenda or these minutes (#5760).
held_by_a_listed_recording as (
    select distinct p.platform_meeting_id
    from one_per_meeting as p
    inner join {{ ref('meeting_official_document') }} as d
        on d.jurisdiction_id = p.jurisdiction_id
       and d.document_url in (p.agenda_url, p.minutes_url)
       and d.is_this_meeting
    inner join {{ ref('place_transcribed_meeting') }} as t
        on t.jurisdiction_id = d.jurisdiction_id
       and t.video_id = d.video_id
),

-- Open Publica meetings the API lists with include_openpublica (step 3), with their body type and their day: the one
-- meeting_source_map gives every copy of the meeting, else Open Publica's corrected date.
openpublica as (
    select
        o.meeting_id,
        o.jurisdiction_id,
        coalesce(k.meeting_date, o.meeting_date)  as meeting_date,
        bt.body_type
    from {{ ref('meeting_openpublica') }} as o
    left join {{ ref('meeting_source_map') }} as k
        on k.source_id = 'openpublica:' || o.meeting_id
    left join lateral (
        select b.body_type
        from {{ ref('meeting_body_type') }} as b
        where b.video_id = 'openpublica:' || o.meeting_id
           or b.video_id = o.video_id
        order by (b.video_id = o.video_id)
        limit 1
    ) as bt on true
    where o.jurisdiction_id is not null
      and not o.in_our_archive
      and coalesce(k.meeting_date, o.meeting_date) >= date '2025-01-01'
),

openpublica_day as (
    select jurisdiction_id, meeting_date, count(*) as n
    from openpublica
    group by 1, 2
),

same_as_openpublica as (
    select distinct on (p.platform_meeting_id)
        p.platform_meeting_id,
        o.meeting_id as openpublica_meeting_id
    from one_per_meeting as p
    inner join openpublica as o
        on o.jurisdiction_id = p.jurisdiction_id
       and o.meeting_date = p.meeting_date
    inner join openpublica_day as od
        on od.jurisdiction_id = p.jurisdiction_id
       and od.meeting_date = p.meeting_date
    inner join platform_day as pd
        on pd.jurisdiction_id = p.jurisdiction_id
       and pd.meeting_date = p.meeting_date
    where o.body_type = p.match_type
       or ((o.body_type is null or p.match_type is null) and od.n = 1 and pd.n = 1)
    order by p.platform_meeting_id, (o.body_type = p.match_type) desc nulls last, o.meeting_id
)

select
    p.platform_meeting_id::text                                             as platform_meeting_id,
    p.jurisdiction_id::text                                                 as jurisdiction_id,
    p.jurisdiction_name::text                                               as jurisdiction_name,
    p.state_code::text                                                      as state_code,
    p.state::text                                                           as state,
    p.meeting_date::date                                                    as meeting_date,
    coalesce(p.title, p.body_name)::text                                    as meeting_title,
    p.body_name::text                                                       as body_name,
    p.body_type::text                                                       as body_type,
    l.body_type_label::text                                                 as body_type_label,
    p.platform::text                                                        as platform,
    (case p.platform
        when 'civicplus_agenda_center' then 'CivicPlus Agenda Center'
        when 'civicclerk' then 'CivicClerk'
        when 'granicus' then 'Granicus'
        when 'legistar' then 'Legistar'
        when 'swagit' then 'Swagit'
        when 'primegov' then 'PrimeGov'
        when 'vimeo' then 'Vimeo'
        when 'iqm2' then 'IQM2'
        when 'municode_meetings' then 'Municode Meetings'
        when 'civicweb' then 'CivicWeb'
        when 'escribe' then 'eScribe'
        when 'powerdms' then 'PowerDMS'
        when 'boardbook' then 'BoardBook'
        when 'eboard' then 'eBoard'
        when 'parentsquare' then 'ParentSquare'
        when 'own_website' then 'own website'
        else initcap(replace(p.platform, '_', ' '))
    end)::text                                                              as platform_label,
    coalesce(p.detail_url, p.agenda_url, p.minutes_url, p.video_url)::text as source_url,
    p.agenda_url::text                                                      as agenda_url,
    p.minutes_url::text                                                     as minutes_url,
    p.video_url::text                                                       as video_url,
    (case
        when p.agenda_url is not null and p.minutes_url is not null and p.video_url is not null
            then 'Agenda, minutes and video'
        when p.agenda_url is not null and p.minutes_url is not null then 'Agenda and minutes'
        when p.agenda_url is not null and p.video_url is not null then 'Agenda and video'
        when p.minutes_url is not null and p.video_url is not null then 'Minutes and video'
        when p.agenda_url is not null then 'Agenda'
        when p.minutes_url is not null then 'Minutes'
        else 'Video'
    end)::text                                                              as record_label,
    so.openpublica_meeting_id::text                                         as openpublica_meeting_id,
    nullif(ai.items, '{}'::text[])::text[]                                  as agenda_items
from one_per_meeting as p
left join {{ ref('meeting_body_type_label') }} as l
    on l.body_type = p.body_type
left join same_as_openpublica as so
    on so.platform_meeting_id = p.platform_meeting_id
left join {{ source('bronze', 'bronze_meeting_agenda_item') }} as ai
    on ai.jurisdiction_id = p.jurisdiction_id
   and ai.url_sha256 = encode(sha256(convert_to(p.agenda_url, 'UTF8')), 'hex')
where p.platform_meeting_id not in (select platform_meeting_id from same_as_listed)
  and p.platform_meeting_id not in (select platform_meeting_id from held_by_a_listed_recording)
