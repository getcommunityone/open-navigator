-- #4605: the platforms list one meeting once. No two rows share the place, the date and the body name (body_name,
-- else the title, keyed by platform_meeting_body_key). Rows with no key are their own meeting. Rows returned = failures.
select
    jurisdiction_id,
    meeting_date,
    {{ platform_meeting_body_key('coalesce(body_name, meeting_title)') }} as body_key,
    count(*) as n
from {{ ref('place_platform_meeting') }}
where nullif({{ platform_meeting_body_key('coalesce(body_name, meeting_title)') }}, '') is not null
group by 1, 2, 3
having count(*) > 1
