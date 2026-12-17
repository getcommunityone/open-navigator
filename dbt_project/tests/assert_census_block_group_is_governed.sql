-- #4216: nearly every block group in a state we cover has a government. Fails a state where more than 2% have none.
-- Territories other than Puerto Rico aren't in jurisdictions.
select b.state_code, count(*) as areas, count(*) filter (where b.jurisdiction_id is null) as ungoverned
from {{ ref('census_block_group') }} b
where b.state_code in (select state_code from {{ ref('jurisdictions') }} where jurisdiction_type = 'county')
group by b.state_code
having count(*) filter (where b.jurisdiction_id is null) > 0.02 * count(*)
