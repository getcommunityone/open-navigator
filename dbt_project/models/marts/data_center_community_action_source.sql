{{ config(materialized='table', tags=['marts', 'data_centers', 'serving']) }}

/*
    The URLs cited for each community action on data centers (#2136). Grain: one row per (action, URL).
    is_government marks .gov / .us / .mil hosts and state legislature sites; the rest are news, advocacy or
    company pages. A URL is a citation as given, not a fetched or verified fact. Same citation and licence as
    data_center_community_action (datacentertracker.org, CC BY 4.0).
*/

select
    s.action_source_key::text   as action_source_key,
    s.action_key::text          as action_key,
    s.url::text                 as url,
    s.domain::text              as domain,
    s.is_government::boolean    as is_government,
    s.source_dataset::text      as source_dataset,
    s.citation_url::text        as citation_url,
    s.license::text             as license
from {{ ref('data_center_community_action_source_seed') }} as s
inner join {{ ref('data_center_community_action') }} as a on a.action_key = s.action_key
