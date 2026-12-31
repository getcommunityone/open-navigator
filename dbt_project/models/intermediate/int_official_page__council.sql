{{ config(materialized='view') }}

/*
    Council members from government websites (#3052) with the name of the government they serve.

    GRAIN: one row per official_page_id. contact_official and its readers find a place by state and name, not by id, so
    a government that shares its name with another of the same kind in its state (a city and a township, say) is left
    out: its council would show on the other's page too.
*/

with place as (
    select
        jurisdiction_id,
        name,
        state_code,
        state_name,
        website_url,
        case when jurisdiction_type = 'county' then 'county' else 'government' end as office,
        count(*) over (
            partition by
                state_code,
                jurisdiction_type = 'county',
                {{ normalize_jurisdiction_label_for_match('name') }}
        ) as same_name_places
    from {{ ref('jurisdictions') }}
    where is_government
      and jurisdiction_type in ('city', 'town', 'county')
)

select
    c.official_page_id,
    c.jurisdiction_id,
    c.full_name,
    c.title,
    c.body_name,
    c.email,
    p.name                                          as jurisdiction_name,
    p.state_code,
    p.state_name                                    as state,
    p.office,
    p.website_url,
    c.source_url,
    c.fetched_at
from {{ ref('stg_official_page__council') }} as c
join place as p on p.jurisdiction_id = c.jurisdiction_id
where p.same_name_places = 1
