/*
    Resident "How Do I" actions, directions and electronic submissions across jurisdictions
    and governing bodies (#4989).
    Grain: one row per (jurisdiction_id, body_key, action_key).
    Source: how_to_action_curated seed, read from official government sites.
    An empty body_key marks a jurisdiction-wide action (scope = 'jurisdiction',
    normalized to '__jurisdiction__' in the PK). A non-empty body_key matches
    governing_body.body_key (scope = 'body') and links to governing_body_id when present.
*/

with curated as (
    select
        btrim(jurisdiction_id)                                              as jurisdiction_id,
        coalesce(nullif(btrim(body_key), ''), '__jurisdiction__')           as body_key,
        btrim(action_key)                                                   as action_key,
        btrim(label)                                                        as label,
        btrim(channel)                                                      as channel,
        nullif(btrim(url), '')                                              as url,
        nullif(btrim(email), '')                                            as email,
        nullif(btrim(phone), '')                                            as phone,
        nullif(btrim(address), '')                                          as address,
        case
            when nullif(btrim(steps), '') is not null
            then string_to_array(btrim(steps), ' | ')
        end                                                                 as steps,
        btrim(source_url)                                                   as source_url,
        checked_date::date                                                  as checked_date,
        nullif(btrim(notes), '')                                            as notes
    from {{ ref('how_to_action_curated') }}
)

select
    md5(c.jurisdiction_id || '|' || c.body_key || '|' || c.action_key)::text as how_to_action_id,
    c.jurisdiction_id::text                                                   as jurisdiction_id,
    gb.governing_body_id::text                                                as governing_body_id,
    c.body_key::text                                                          as body_key,
    case
        when c.body_key = '__jurisdiction__' then 'jurisdiction'
        else 'body'
    end::text                                                                 as scope,
    c.action_key::text                                                        as action_key,
    c.label::text                                                             as label,
    c.channel::text                                                           as channel,
    c.url::text                                                               as url,
    c.email::text                                                             as email,
    c.phone::text                                                             as phone,
    c.address::text                                                           as address,
    c.steps::text[]                                                           as steps,
    c.source_url::text                                                        as source_url,
    c.checked_date::date                                                      as checked_date,
    c.notes::text                                                             as notes,
    j.state_code::text                                                        as state_code,
    j.state_name::text                                                        as state
from curated as c
inner join {{ ref('jurisdictions') }} as j
    on j.jurisdiction_id = c.jurisdiction_id
left join {{ ref('governing_body') }} as gb
    on gb.jurisdiction_id = c.jurisdiction_id
    and gb.body_key = c.body_key
