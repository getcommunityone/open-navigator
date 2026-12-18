-- #4605: the platforms list one meeting once. No two rows share the place, the date and the body name (body_name,
-- else the title, letters and digits only). Rows with neither are their own meeting. Rows returned = failures.
select
    jurisdiction_id,
    meeting_date,
    lower(regexp_replace(coalesce(body_name, meeting_title), '[^a-zA-Z0-9]+', '', 'g')) as body_key,
    count(*) as n
from {{ ref('place_platform_meeting') }}
where nullif(lower(regexp_replace(coalesce(body_name, meeting_title), '[^a-zA-Z0-9]+', '', 'g')), '') is not null
group by 1, 2, 3
having count(*) > 1
