-- #4022: every crash we draw sits in, or within about 30 km of, the state that reported it (bridges and shorelines fall
-- just outside the polygons). Returns the crashes that don't.
select f.fatal_crash_id, f.state_code, f.latitude, f.longitude
from {{ ref('fatal_crash') }} as f
inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'state' and upper(b.state_code) = f.state_code
where not ST_DWithin(b.geom, ST_SetSRID(ST_MakePoint(f.longitude, f.latitude), 4326), 0.3)
