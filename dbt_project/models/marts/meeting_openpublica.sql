/*
    public.meeting_openpublica — Open Publica's meetings, attached to our jurisdictions (#2190, story #2186).

    GRAIN: one row per Open Publica meeting_id.

    summary is Open Publica's AI-written markdown: the site labels it as theirs, links openpublica_url (their
    citation rule: title, date and link), and the API runs it through serve-time name redaction (#1468) before
    showing it. Transcripts are not stored; the API fetches transcript_url on first view.

    in_our_archive is true when the same YouTube recording is also one of our analysed meetings
    (event_meeting.video_id); our_event_meeting_id is that meeting, so each page links to the other. Open Publica's
    transcript and summary are shown for those meetings too (owner, 2026-12-06): they add to our own analysis.

    meeting_date is Open Publica's date corrected on evidence (#2271). Their date is often the day the video was
    posted, a day or so after the meeting. Where their recording is a YouTube video with one clear date in its title, that
    date wins, however far off theirs is (#5709, int_openpublica_meeting__title_date), unless the date said at call to
    order is Open Publica's: then two sources agree against the title. Otherwise no source wins by default. Each date
    carries meeting_date_confidence:
      high   the recording's own title gives it, or two sources agree on the day (the date said at call to order, our archive, Open Publica), or the date
             said at call to order is confirmed by the weekday said with it ("Monday, November 2nd");
      medium the said date falls on that body's usual meeting weekday, or our archive's date stands alone;
      low    one source only, or a disagreement nothing settles.
    The date moves off Open Publica's only at high or medium and, without a title, only 1-3 days earlier (a recording is
    posted after the meeting, never before). openpublica_meeting_date keeps theirs; meeting_date_source says which date won.

    PK : meeting_id
    FK : jurisdiction_id -> jurisdictions (null when the government has no match)
*/

with

m as (
    select * from {{ ref('stg_openpublica__meetings') }}
),

xw as (
    select * from {{ ref('openpublica_jurisdiction_crosswalk') }}
),

ours as (
    select distinct on (video_id)
        video_id,
        event_meeting_id,
        case when meeting_date ~ '^\d{4}-\d{2}-\d{2}' then left(meeting_date, 10)::date end as our_meeting_date
    from {{ ref('event_meeting') }}
    where video_id is not null
    order by video_id, event_meeting_id
),

spoken as (
    select
        meeting_id,
        spoken_meeting_date,
        (spoken_weekday is not null
            and spoken_weekday = lower(trim(to_char(spoken_meeting_date, 'FMDay'))))  as weekday_confirms
    from {{ ref('int_openpublica_meeting__spoken_date') }}
    where spoken_meeting_date is not null
),

-- Each body's usual meeting weekday, from its meetings whose date two sources agree on (at least 3).
usual_day as (
    select m.government_id, m.body_name, mode() within group (order by extract(isodow from m.meeting_date)) as isodow
    from m
    join spoken s on s.meeting_id = m.meeting_id and s.spoken_meeting_date = m.meeting_date
    group by m.government_id, m.body_name
    having count(*) >= 3
),

dated as (
    select
        m.meeting_id,
        m.meeting_date as op_date,
        s.spoken_meeting_date as spoken_date,
        w.title_date,
        coalesce(s.weekday_confirms, false) as weekday_confirms,
        (u.isodow = extract(isodow from s.spoken_meeting_date)) as spoken_on_usual_day,
        o.our_meeting_date as our_date,
        m.meeting_date - s.spoken_meeting_date as spoken_lag,
        m.meeting_date - o.our_meeting_date as our_lag
    from m
    left join spoken s on s.meeting_id = m.meeting_id
    left join {{ ref('int_openpublica_meeting__title_date') }} w on w.meeting_id = m.meeting_id
    left join ours o on o.video_id = m.video_id
    left join usual_day u on u.government_id = m.government_id and u.body_name is not distinct from m.body_name
),

decided as (
    select
        meeting_id,
        op_date,
        spoken_date,
        case
            when title_date is not null and title_date <> op_date and spoken_date is distinct from op_date
                then array[title_date::text, 'recording_title', 'high']
            when title_date = op_date or spoken_date = op_date or our_date = op_date
                then array[op_date::text, 'openpublica', 'high']
            when spoken_lag between 1 and 3 and (weekday_confirms or spoken_date = our_date)
                then array[spoken_date::text, 'spoken', 'high']
            when spoken_lag between 1 and 3 and spoken_on_usual_day
                then array[spoken_date::text, 'spoken', 'medium']
            when our_lag between 1 and 3 and spoken_date is null
                then array[our_date::text, 'our_archive', 'medium']
            else array[op_date::text, 'openpublica', 'low']
        end as pick
    from dated
)

select
    m.meeting_id::text                          as meeting_id,
    m.government_id::text                       as government_id,
    xw.jurisdiction_id::text                    as jurisdiction_id,
    coalesce(j.name, regexp_replace(xw.government_name, ',[^,]*$', ''))::text as jurisdiction_name,
    j.jurisdiction_type::text                   as jurisdiction_type,
    xw.state_code::text                         as state_code,
    xw.state_name::text                         as state_name,
    m.title::text                               as title,
    d.pick[1]::date                             as meeting_date,
    d.pick[3]::text                             as meeting_date_confidence,
    d.pick[2]::text                             as meeting_date_source,
    m.meeting_date::date                        as openpublica_meeting_date,
    d.spoken_date::date                         as spoken_meeting_date,
    m.duration_seconds::double precision        as duration_seconds,
    m.body_name::text                           as body_name,
    m.summary::text                             as summary,
    m.topics                                    as topics,
    m.video_id::text                            as video_id,
    m.source_url::text                          as source_url,
    m.video_url::text                           as video_url,
    m.thumbnail_url::text                       as thumbnail_url,
    m.transcript_url::text                      as transcript_url,
    m.openpublica_url::text                     as openpublica_url,
    (ours.video_id is not null)::boolean        as in_our_archive,
    ours.event_meeting_id::bigint               as our_event_meeting_id,
    m.ingested_at::timestamptz                  as ingested_at
from m
left join xw on xw.government_id = m.government_id
left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = xw.jurisdiction_id
left join ours on ours.video_id = m.video_id
left join decided d on d.meeting_id = m.meeting_id
