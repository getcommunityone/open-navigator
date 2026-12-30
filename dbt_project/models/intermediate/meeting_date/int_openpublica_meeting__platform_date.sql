{{ config(materialized='table') }}

/*
    The day before, from the government's own meeting listing, for an Open Publica meeting dated one day late (#5707).

    GRAIN: one row per Open Publica meeting_id whose date only Open Publica gives, and whose government lists that body's
    meeting the day before and none on the day itself.
    PK : meeting_id.

    Open Publica's date is often the day the recording was posted, the day after the meeting. The listing (Legistar,
    CivicClerk, Granicus...) is the government's own calendar, so its day wins when all of these hold:
      * the same government and the same kind of body (meeting_body_type_pattern). A listing names the body, else the title
        does. Open Publica's title does, up to its first dash or colon, because its body is often a whole channel ("Board
        of Aldermen & Boards") and the rest of the title is the business ("City Council Meeting - Rezoning, Budget").
        "Committee" and "other board" name too many bodies to prove anything, so they are left out;
      * the two names agree on council, commission, committee and board, and one doesn't say planning where the other says
        zoning (a planning commission, a city council and a zoning board can share one kind);
      * the listing has a meeting of that body the day before, and nothing on the day itself that could be it: no meeting
        of that kind, and none whose body it doesn't name;
      * no other Open Publica meeting of that government on either day could be the one listed.
    One day only. On 30 December 2026 the pairs one day apart, 235 of them, were read by hand and all name the same meeting.
    Most of the pairs 2 to 5 days apart don't (another board's meeting, or a different one of the same council).

    Self-contained on purpose: it reads names, not meeting_body_type, so the Open Publica nightly can build it.
*/

{%- set catch_all = "('none', 'committee', 'other_board')" -%}
{%- set title_head = "btrim(regexp_replace(title, '(:|\s[-–—]\s).*$', ''))" -%}

with late_candidate as (
    select meeting_id, jurisdiction_id, meeting_date
    from {{ ref('meeting_openpublica') }}
    where jurisdiction_id is not null
      and meeting_date_source = 'openpublica'
      and meeting_date_confidence = 'low'
),

listed as (
    select distinct p.jurisdiction_id, p.meeting_date, p.body_name, p.title
    from {{ ref('platform_meeting') }} as p
    join late_candidate as c
        on c.jurisdiction_id = p.jurisdiction_id and p.meeting_date between c.meeting_date - 1 and c.meeting_date
    left join {{ ref('stg_bronze_platform_meeting') }} as s on s.platform_meeting_id = p.platform_meeting_id
    where not coalesce(s.is_canceled, false)
      and coalesce(p.title, '') !~* '{{ canceled_meeting_title_regex() }}'
),

name_kind as (
    select n.name,
           (select pt.body_type from {{ ref('meeting_body_type_pattern') }} as pt
            where n.name ~* pt.pattern order by pt.priority::int limit 1) as kind
    from (
        select body_name as name from listed
        union select title from listed
        union select body_name from {{ ref('meeting_openpublica') }} where jurisdiction_id is not null
        union select {{ title_head }} from {{ ref('meeting_openpublica') }} where jurisdiction_id is not null
    ) as n
    where n.name is not null
),

listing as (
    select l.jurisdiction_id, l.meeting_date,
           lower(case when b.kind <> 'none' then l.body_name else l.title end) as name,
           coalesce(nullif(b.kind, 'none'), t.kind, 'none') as kind
    from listed as l
    left join name_kind as b on b.name = l.body_name
    left join name_kind as t on t.name = l.title
),

-- Every Open Publica meeting of a government we know, by its best date: another one on either day makes a match a guess.
openpublica as (
    select o.meeting_id, o.jurisdiction_id, o.meeting_date,
           lower(case when t.kind <> 'none' then o.title_head else o.body_name end) as name,
           coalesce(nullif(t.kind, 'none'), b.kind, 'none') as kind
    from (
        select meeting_id, jurisdiction_id, meeting_date, body_name, {{ title_head }} as title_head
        from {{ ref('meeting_openpublica') }}
        where jurisdiction_id is not null and meeting_date is not null
    ) as o
    left join name_kind as b on b.name = o.body_name
    left join name_kind as t on t.name = o.title_head
),

listed_the_day_before as (
    select distinct o.meeting_id, l.meeting_date
    from late_candidate as c
    join openpublica as o on o.meeting_id = c.meeting_id
    join listing as l
        on l.jurisdiction_id = o.jurisdiction_id and l.meeting_date = o.meeting_date - 1 and l.kind = o.kind
    where o.kind not in {{ catch_all }}
      and l.name ~ 'council|commission|committee|board|trustees|aldermen'  -- a meeting, not a ribbon cutting in a park
      {%- for word in ['council', 'commission', 'committee', 'board'] %}
      and (l.name ~ '{{ word }}') = (o.name ~ '{{ word }}')
      {%- endfor %}
      and not (l.name ~ 'planning' and l.name !~ 'zoning' and o.name ~ 'zoning' and o.name !~ 'planning')
      and not (o.name ~ 'planning' and o.name !~ 'zoning' and l.name ~ 'zoning' and l.name !~ 'planning')
      {%- for kind in ['o.kind', "'none'"] %}
      and not exists (
          select 1 from listing as t
          where t.jurisdiction_id = o.jurisdiction_id and t.meeting_date = o.meeting_date and t.kind = {{ kind }}
      )
      and not exists (
          select 1 from openpublica as z
          where z.jurisdiction_id = o.jurisdiction_id and z.meeting_id <> o.meeting_id
            and z.meeting_date between o.meeting_date - 1 and o.meeting_date and z.kind = {{ kind }}
      )
      {%- endfor %}
)

select meeting_id::text as meeting_id, meeting_date::date as listed_date
from listed_the_day_before
