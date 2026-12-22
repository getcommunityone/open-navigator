-- #2555: Pennsylvania's county directory linked "Greene County" to sullivancountypa.gov. No county's website candidate
-- may sit on a host that names another county of the same state and not the county itself.
with counties as (
    select
        jurisdiction_id,
        state_code,
        regexp_replace(regexp_replace(lower(name), ' (county|parish|borough)$', ''), '[^a-z0-9]', '', 'g') as name_key
    from {{ ref('int_jurisdictions') }}
    where jurisdiction_type = 'county'
),

candidates as (
    select
        jurisdiction_id,
        state_code,
        url,
        regexp_replace(lower(split_part(split_part(url, '://', 2), '/', 1)), '[^a-z0-9]', '', 'g') as host_key
    from {{ ref('int_state_directory_jurisdiction_url') }}
)

select c.jurisdiction_id, c.url, other.jurisdiction_id as named_jurisdiction_id
from candidates c
join counties own on own.jurisdiction_id = c.jurisdiction_id
join counties other
  on other.state_code = c.state_code
 and other.jurisdiction_id <> c.jurisdiction_id
 and position(other.name_key || 'county' in c.host_key) > 0
where position(own.name_key in c.host_key) = 0
