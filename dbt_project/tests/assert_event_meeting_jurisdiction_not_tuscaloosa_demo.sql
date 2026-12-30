/*
#593 — AI meeting.jurisdiction must not keep the Tuscaloosa demo label when the
warehouse place for that meeting is somewhere else (and bare id/slug forms are
never a display jurisdiction).
#5549 — nor may body_name name Tuscaloosa for a meeting of another place.
*/
select
    em.event_meeting_id,
    em.video_id,
    em.jurisdiction,
    em.body_name,
    em.jurisdiction_name,
    em.city
from {{ ref('event_meeting') }} em
where (
        concat_ws(' ', em.jurisdiction, em.body_name) ~* 'tuscaloosa'
        and coalesce(em.jurisdiction_name, '') !~* 'tuscaloosa'
        and coalesce(em.city, '') !~* 'tuscaloosa'
      )
   or em.jurisdiction ~* '^[[:space:]]*tuscaloosa(_|[[:space:]])?0*[0-9]+[[:space:]]*$'
   or em.jurisdiction ~* '^[[:space:]]*city_of_tuscaloosa'
