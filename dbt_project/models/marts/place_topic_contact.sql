{{ config(materialized='table') }}

/*
    public.place_topic_contact: the office a government names for a topic (#4059), read by GET /api/city-questions
    before the general city hall contact (jurisdiction_contact).
    Grain: one row per place and topic.

    PK : place_topic_contact_id = '<jurisdiction_id>:<topic_slug>'
    FK : jurisdiction_id -> jurisdictions
*/

select
    (c.jurisdiction_id || ':' || c.topic_slug)::text    as place_topic_contact_id,
    c.jurisdiction_id::text                             as jurisdiction_id,
    j.state_code::text                                  as state_code,
    j.state_name::text                                  as state,
    c.topic_slug::text                                  as topic_slug,
    nullif(btrim(c.email), '')::text                    as email,
    nullif(btrim(c.phone), '')::text                    as phone,
    c.source_url::text                                  as source_url,
    c.verified_on::date                                 as verified_on
from {{ ref('topic_office_contact') }} as c
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = c.jurisdiction_id
