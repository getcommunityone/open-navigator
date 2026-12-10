-- #3006: a place's public comments are its five groups added up; the unplaced row has no county; a summary bullet is
-- never a public comment; and the places together hold every public comment unit once.
select 'groups do not add up' as problem, state_code, place_key
from {{ ref('data_center_place_reading') }}
where public_comments <> comments_for + comments_against + comments_question + comments_neutral + comments_unclear
union all
select 'unplaced row has a county', state_code, place_key
from {{ ref('data_center_place_reading') }}
where place_key = 'unplaced' and (county_geoid is not null or jurisdiction_id is not null)
union all
select 'placed row has no county', state_code, place_key
from {{ ref('data_center_place_reading') }}
where place_key <> 'unplaced' and county_geoid is null
union all
select 'summary bullet counted as a public comment', state_code, reading_unit_id
from {{ ref('data_center_unit_reading') }}
where unit_kind = 'summary_bullet' and counts_as = 'public_comment'
union all
select 'window counted as more than presence', state_code, reading_unit_id
from {{ ref('data_center_unit_reading') }}
where unit_kind = 'window' and (counts_as not in ('passage', 'not_established') or side is not null or asks_question or role <> 'unknown')
union all
select 'public without evidence', state_code, reading_unit_id
from {{ ref('data_center_unit_reading') }}
where role = 'public' and public_evidence = 'none'
union all
select 'places and units disagree', t.state_code, 'total'
from (
    select p.state_code, sum(p.public_comments) as in_places,
           (select count(*) from {{ ref('data_center_unit_reading') }} as u
            where u.state_code = p.state_code and u.counts_as = 'public_comment') as in_units
    from {{ ref('data_center_place_reading') }} as p
    group by p.state_code
) as t
where t.in_places <> t.in_units
