-- #4605: the platforms list one meeting once. No two rows share the place, the date and the body name (body_name,
-- else the title, keyed by platform_meeting_body_key). Rows with no key are their own meeting. CivicPlus rows are files,
-- so no two share a file id (platform_meeting_file_key, #5716). Rows returned = failures.
with keyed as (
    select
        jurisdiction_id,
        meeting_date,
        case
            when platform = 'civicplus_agenda_center'
                then {{ platform_meeting_file_key('agenda_url', 'minutes_url', 'platform_meeting_id') }}
            else nullif({{ platform_meeting_body_key('coalesce(body_name, meeting_title)') }}, '')
        end as same_key
    from {{ ref('place_platform_meeting') }}
)

select jurisdiction_id, meeting_date, same_key, count(*) as n
from keyed
where same_key is not null
group by 1, 2, 3
having count(*) > 1
