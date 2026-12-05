-- #1846: no served headline text carries a house-number street address.
select video_id, 'title' as field, title as text from {{ ref('meeting_headline') }}
where title ~* '{{ street_address_pattern() | replace("'", "''") }}'
union all
select video_id, 'summary', summary from {{ ref('meeting_headline') }}
where summary ~* '{{ street_address_pattern() | replace("'", "''") }}'
union all
select h.video_id, 'decision', d.elem ->> 'headline'
from {{ ref('meeting_headline') }} h, jsonb_array_elements(h.decisions) as d(elem)
where d.elem ->> 'headline' ~* '{{ street_address_pattern() | replace("'", "''") }}'
