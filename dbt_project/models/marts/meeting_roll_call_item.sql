/*
public.meeting_roll_call_item (#5632): each vote we hold with its members' names, or with only its result where the
record gives no names. Two sources, both the government's own: Legistar's published votes, and a clerk's meeting record.

GRAIN: one row per vote. PK roll_call_item_id. FK jurisdiction_id -> jurisdictions.

  * result: passed or failed, as recorded; null when the record doesn't say. action: the recorded action, which says what
    a Yes meant when it wasn't to approve ("Tabled").
  * yes_count and no_count count the names in meeting_roll_call; null when the record names no one. Nothing is filled in
    from a count, and no name from a "unanimous" that the record doesn't list as present.
  * item_title carries no house number (strip_street_address), is cut at a word near 400 characters, and goes through the
    API's privacy step as well.
  * An item with explicit or violent words, or about a child or student, is left out (not_for_a_general_audience_regex).
  * video_id: our recording of that meeting, only when exactly one fits: same place, same day (the day in the recording's
    title where it has one), titled with the body's name or else the same kind of body. A briefing or work session is never taken for the meeting itself.

SOURCE: stg_platform_meeting__vote, stg_bronze_platform_meeting, stg_meeting_roll_call__item, jurisdictions,
        place_transcribed_meeting, meeting_body_type, meeting_body_type_pattern.
*/

{%- set not_the_meeting = '\\m(pre-?council|briefing|work\\s?session|workshop|study session|budget hearings?|retreat|training)\\M' %}

with

platform_item as (
    select
        platform_meeting_id,
        event_item_id,
        min(item_title)                                     as item_title,
        min(action)                                         as action,
        min(passed_flag)                                    as passed_flag
    from {{ ref('stg_platform_meeting__vote') }}
    group by 1, 2
    -- One name alone is a mover or a clerk's test, not a body's vote.
    having count(distinct official_name) filter (where vote in ('yes', 'no')) > 1
),

platform_count as (
    select
        platform_meeting_id,
        event_item_id,
        count(*) filter (where vote = 'yes')::integer       as yes_count,
        count(*) filter (where vote = 'no')::integer        as no_count
    from {{ ref('int_platform_meeting__roll_call') }}
    group by 1, 2
),

both_sources as (
    select
        md5('legistar|' || i.platform_meeting_id || '|' || i.event_item_id) as roll_call_item_id,
        m.jurisdiction_id,
        m.body_name,
        m.meeting_date,
        i.item_title,
        case i.passed_flag when 'pass' then 'passed' when 'fail' then 'failed' end as result,
        i.action,
        c.yes_count,
        c.no_count,
        true                                                as names_known,
        'legistar'                                          as source,
        coalesce(m.minutes_url, m.detail_url)               as source_url
    from platform_item as i
    inner join platform_count as c
        using (platform_meeting_id, event_item_id)
    inner join {{ ref('stg_bronze_platform_meeting') }} as m
        using (platform_meeting_id)
    where i.item_title is not null

    union all

    select
        roll_call_item_id,
        jurisdiction_id,
        body_name,
        meeting_date,
        item_title,
        case when recorded_result = 'failed' then 'failed' else 'passed' end,
        case recorded_result when 'tabled' then 'Tabled' when 'introduced' then 'Introduced' end,
        yes_count,
        no_count,
        names_known,
        'clerk_record',
        source_url
    from {{ ref('stg_meeting_roll_call__item') }}
),

titled as materialized (
    select
        roll_call_item_id,
        {{ strip_street_address("case when length(item_title) > 400 then regexp_replace(left(item_title, 400), '\s+\S*$', '') || '…' else item_title end") }} as title
    from both_sources
),

-- What kind of body voted, by the same names every meeting list uses.
body as (
    select
        n.jurisdiction_id,
        n.body_name,
        case
            when p.body_type <> 'governing_board' then p.body_type
            when j.jurisdiction_type ilike '%county%' then 'county_commission'
            when j.jurisdiction_type ilike '%school%' then 'school_board'
            when p.body_type is not null then 'council'
        end                                                 as body_type
    from (select distinct jurisdiction_id, body_name from both_sources) as n
    inner join {{ ref('jurisdictions') }} as j
        on j.jurisdiction_id = n.jurisdiction_id
    left join lateral (
        select pt.body_type
        from {{ ref('meeting_body_type_pattern') }} as pt
        where n.body_name ~* pt.pattern
          and pt.body_type <> 'none'
        order by pt.priority::int
        limit 1
    ) as p on true
),

recording as (
    select
        t.video_id,
        t.jurisdiction_id,
        t.meeting_title,
        coalesce({{ date_in_title('t.meeting_title') }}, t.meeting_date) as meeting_date,
        b.body_type
    from {{ ref('place_transcribed_meeting') }} as t
    left join {{ ref('meeting_body_type') }} as b
        on b.video_id = t.video_id
    where t.meeting_title !~* '{{ not_the_meeting }}'
),

-- The recordings that could be this meeting: titled with the body's own name (1), or the same kind of body (2). A
-- committee's recording is never taken for the full body's.
candidate as (
    select
        s.jurisdiction_id,
        s.body_name,
        s.meeting_date,
        r.video_id,
        case when position(lower(s.body_name) in lower(r.meeting_title)) > 0 then 1 else 2 end as fit
    from (select distinct jurisdiction_id, body_name, meeting_date from both_sources) as s
    inner join body as b
        using (jurisdiction_id, body_name)
    inner join recording as r
        on r.jurisdiction_id = s.jurisdiction_id
       and r.meeting_date = s.meeting_date
       and (position(lower(s.body_name) in lower(r.meeting_title)) > 0 or r.body_type = b.body_type)
       and (s.body_name ~* 'committee' or r.meeting_title !~* 'committee')
    where s.body_name !~* '{{ not_the_meeting }}'
),

best_fit as (
    select *, min(fit) over (partition by jurisdiction_id, body_name, meeting_date) as best
    from candidate
),

one_recording as (
    select jurisdiction_id, body_name, meeting_date, min(video_id) as video_id
    from best_fit
    where fit = best
    group by 1, 2, 3
    having count(distinct video_id) = 1
)

select
    s.roll_call_item_id::text                               as roll_call_item_id,
    s.jurisdiction_id::text                                 as jurisdiction_id,
    j.name::text                                            as jurisdiction_name,
    j.state_code::text                                      as state_code,
    j.state_name::text                                      as state,
    s.body_name::text                                       as body_name,
    s.meeting_date::date                                    as meeting_date,
    t.title::text                                           as item_title,
    s.result::text                                          as result,
    s.action::text                                          as action,
    s.yes_count::integer                                    as yes_count,
    s.no_count::integer                                     as no_count,
    (coalesce(s.yes_count, 0) > 0 and coalesce(s.no_count, 0) > 0)::boolean as is_split,
    s.names_known::boolean                                  as names_known,
    s.source::text                                          as source,
    s.source_url::text                                      as source_url,
    r.video_id::text                                        as video_id
from both_sources as s
inner join titled as t
    on t.roll_call_item_id = s.roll_call_item_id
inner join {{ ref('jurisdictions') }} as j
    on j.jurisdiction_id = s.jurisdiction_id
left join one_recording as r
    on r.jurisdiction_id = s.jurisdiction_id
   and r.body_name = s.body_name
   and r.meeting_date = s.meeting_date
where s.meeting_date <= current_date
  and t.title is not null
  and s.item_title !~* '{{ not_for_a_general_audience_regex() }}'
