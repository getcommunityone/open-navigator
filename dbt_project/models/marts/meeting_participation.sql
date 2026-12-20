/*
    Official public-meeting participation instructions for a city, town or county (#4934).
    Grain: one row per jurisdiction_id.
    Source: meeting_participation_curated seed, read from each government's own official meetings page.
    Joined to jurisdictions so only canonical jurisdiction_ids are served.
*/

select
    btrim(c.jurisdiction_id)::text                      as jurisdiction_id,
    btrim(c.state_code)::text                           as state_code,
    nullif(btrim(c.meetings_page_url), '')::text        as meetings_page_url,
    nullif(btrim(c.meeting_notice_url), '')::text       as meeting_notice_url,
    nullif(btrim(c.in_person_instructions), '')::text   as in_person_instructions,
    nullif(btrim(c.venue_address), '')::text            as venue_address,
    nullif(btrim(c.parking_instructions), '')::text     as parking_instructions,
    c.written_comment_accepted::boolean                 as written_comment_accepted,
    nullif(btrim(c.written_comment_email), '')::text    as written_comment_email,
    nullif(btrim(c.written_comment_url), '')::text      as written_comment_url,
    nullif(btrim(c.written_comment_instructions), '')::text as written_comment_instructions,
    nullif(btrim(c.supplemental_info_instructions), '')::text as supplemental_info_instructions,
    nullif(btrim(c.public_comment_rules), '')::text     as public_comment_rules,
    nullif(btrim(c.broadcast_info), '')::text           as broadcast_info,
    nullif(btrim(c.facebook_url), '')::text             as facebook_url,
    nullif(btrim(c.youtube_url), '')::text              as youtube_url,
    btrim(c.source_url)::text                           as source_url,
    c.checked_date::date                                as checked_date
from {{ ref('meeting_participation_curated') }} as c
inner join {{ ref('jurisdictions') }} as j
    on j.jurisdiction_id = btrim(c.jurisdiction_id)
