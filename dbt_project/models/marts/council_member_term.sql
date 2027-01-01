{{ config(
    materialized='table',
    on_schema_change='fail',
    contract={'enforced': true},
    tags=['marts', 'bodies', 'officials'],
    indexes=[
      {'columns': ['council_member_term_id'], 'unique': True},
      {'columns': ['jurisdiction_id', 'first_seen_on'], 'type': 'btree'}
    ]
) }}

/*
    council_member_term (#6065): from when to when each council, commission or board member was on the government's own
    page. It answers "who sat on this council on the day of this meeting?".

    GRAIN: one row per place x member x unbroken run of reads. Someone who left and came back has two rows.
    PK council_member_term_id = md5(jurisdiction_id | member_key | first_seen_on).

    We know a page only on the days it was read, by us or by archive.org, so each term has an inner and an outer edge:
      first_seen_on, last_seen_on   the member was listed on these days
      possible_from                 the last read before the term, without them: they joined after it (null: no earlier read)
      gone_by                       the first read after the term, without them: they had left by then (null: still listed)
      gone_confirmed_on             the second read after the term, without them: what ends it
    On a day between first_seen_on and last_seen_on the member was serving. Between an inner and an outer edge we can't
    tell, and a label must say nothing. Dates a city states itself (sworn in, died) are in person_government_term.

    One read without a member never ends a term, because a page can fail to load whole. Two in a row do.

    FK: jurisdiction_id -> jurisdictions.
*/

with read_day as (
    select jurisdiction_id, seen_on, row_number() over (partition by jurisdiction_id order by seen_on) as read_no
    from (select distinct jurisdiction_id, seen_on from {{ ref('stg_official_roster__sighting') }}) as d
),

listed as (
    select
        s.*,
        r.read_no,
        r.read_no - lag(r.read_no) over (partition by s.jurisdiction_id, s.member_key order by r.read_no) as reads_since
    from {{ ref('stg_official_roster__sighting') }} as s
    join read_day as r on r.jurisdiction_id = s.jurisdiction_id and r.seen_on = s.seen_on
),

run as (
    select
        *,
        count(*) filter (where reads_since > 2) over (
            partition by jurisdiction_id, member_key order by read_no
        ) as run_no
    from listed
),

term as (
    select
        jurisdiction_id,
        member_key,
        (array_agg(full_name order by read_no desc))[1] as member_name,
        (array_agg(title order by read_no desc))[1] as title,
        (array_agg(source_url order by read_no desc))[1] as source_url,
        min(seen_on) as first_seen_on,
        max(seen_on) as last_seen_on,
        min(read_no) as first_no,
        max(read_no) as last_no,
        count(*) as times_seen
    from run
    group by jurisdiction_id, member_key, run_no
),

newest as (
    select jurisdiction_id, max(read_no) as read_no from read_day group by jurisdiction_id
)

select
    md5(t.jurisdiction_id || '|' || t.member_key || '|' || t.first_seen_on)::text as council_member_term_id,
    t.jurisdiction_id::text                                        as jurisdiction_id,
    j.state_code::text                                             as state_code,
    j.state_name::text                                             as state,
    t.member_name::text                                            as member_name,
    t.title::text                                                  as title,
    t.first_seen_on::date                                          as first_seen_on,
    t.last_seen_on::date                                           as last_seen_on,
    b.seen_on::date                                                as possible_from,
    a.seen_on::date                                                as gone_by,
    c.seen_on::date                                                as gone_confirmed_on,
    t.times_seen::integer                                          as times_seen,
    (n.read_no - t.last_no < 2)::boolean                           as is_current,
    t.source_url::text                                             as source_url
from term as t
join newest as n on n.jurisdiction_id = t.jurisdiction_id
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = t.jurisdiction_id
left join read_day as b on b.jurisdiction_id = t.jurisdiction_id and b.read_no = t.first_no - 1
left join read_day as a on a.jurisdiction_id = t.jurisdiction_id and a.read_no = t.last_no + 1 and n.read_no - t.last_no >= 2
left join read_day as c on c.jurisdiction_id = t.jurisdiction_id and c.read_no = t.last_no + 2
