{{
    config(
        materialized='table',
        on_schema_change='fail',
        tags=['marts', 'place_nickname'],
        contract={'enforced': true}
    )
}}

/*
    place_nickname_mention (#4496): how often a place's own meetings say each of its Wikidata names, so the most used
    one shows first. One row per (jurisdiction_id, nickname). Gold only, not served: place_nickname reads it.

    Wikidata keeps no count of how common a name is, so we count it ourselves:
    - Only places with two or more names; a place with one has nothing to rank.
    - The place's latest 100 transcripts in event_documents, matched on state_code and the place's name (the same
      match the place's meetings lists use; meeting_video_jurisdiction attaches too few: 3 for Los Angeles).
    - mention_count = how many of those transcripts hold the name as a phrase (content_tsv, English stemming,
      hyphens read as spaces: "T-Town" matches "T Town"). A count of transcripts, not of times said.
    Measured 2026-12-17: about 2.5 s a place, most of it reading the transcripts' tsvectors. Not in nightly_safe;
    build it with place_nickname after a Wikidata load.
*/

with candidate as (
    select jurisdiction_id, nickname
    from {{ ref('int_place_nickname__candidate') }}
),

ranked_place as (
    select c.jurisdiction_id, j.state_code, lower(btrim(j.name)) as place_name
    from candidate c
    join {{ ref('jurisdictions') }} j on j.jurisdiction_id = c.jurisdiction_id
    group by c.jurisdiction_id, j.state_code, lower(btrim(j.name))
    having count(*) >= 2
),

transcript as materialized (
    select p.jurisdiction_id, d.content_tsv
    from ranked_place p
    cross join lateral (
        select d.content_tsv
        from {{ ref('event_documents') }} d
        where d.state_code = p.state_code
          and lower(btrim(d.jurisdiction_name)) = p.place_name
        order by d.event_date desc nulls last, d.event_document_id desc
        limit 100
    ) d
),

counted as (
    select
        c.jurisdiction_id,
        c.nickname,
        count(t.jurisdiction_id) as transcripts_read,
        count(*) filter (
            where t.content_tsv @@ phraseto_tsquery('english', regexp_replace(c.nickname, '[-‐–]', ' ', 'g'))
        ) as mention_count
    from candidate c
    join ranked_place p on p.jurisdiction_id = c.jurisdiction_id
    left join transcript t on t.jurisdiction_id = c.jurisdiction_id
    group by c.jurisdiction_id, c.nickname
)

select
    jurisdiction_id::text       as jurisdiction_id,
    nickname::text              as nickname,
    transcripts_read::integer   as transcripts_read,
    mention_count::integer      as mention_count
from counted
