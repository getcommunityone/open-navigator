/*
    intermediate.int_jurisdiction_website_check_latest (#2537): where each jurisdiction's website stands, from the
    check history. GRAIN: one row per jurisdiction_id that has at least one real check (robots / host_blocked rows
    don't count). PK jurisdiction_id.

      website_checked_at   when its URLs were last checked
      website_status       the HTTP status of that latest check (null when it got no response, e.g. a timeout)
      latest_working_url   the final URL (after redirects) of its most recent working check, or null when none worked
      latest_working_at    when that working check ran
      checked_url          the URL the latest check asked for

    Feeds the next slice: jurisdictions.website_checked_at / website_status and serving the latest working URL.
*/

with checked as (
    select * from {{ ref('stg_jurisdiction_url_check') }}
    where is_checked
),

latest as (
    select distinct on (jurisdiction_id)
        jurisdiction_id, checked_at, status_code, url
    from checked
    order by jurisdiction_id, checked_at desc, url
),

latest_working as (
    select distinct on (jurisdiction_id)
        jurisdiction_id, coalesce(final_url, url) as working_url, checked_at
    from checked
    where is_working
    order by jurisdiction_id, checked_at desc, url
)

select
    l.jurisdiction_id::text          as jurisdiction_id,
    l.checked_at::timestamptz        as website_checked_at,
    l.status_code::integer           as website_status,
    l.url::text                      as checked_url,
    w.working_url::text              as latest_working_url,
    w.checked_at::timestamptz        as latest_working_at
from latest as l
left join latest_working as w on w.jurisdiction_id = l.jurisdiction_id
