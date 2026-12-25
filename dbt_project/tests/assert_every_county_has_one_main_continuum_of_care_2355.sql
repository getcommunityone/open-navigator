-- Every county in the 50 states and DC has one main Continuum of Care, except the five HUD's map leaves out (#2355, checked
-- against HUD's own server on 2026-12-24). A row here is another county with none, or one with two: HUD's areas changed, or
-- the overlap dropped it.
select j.jurisdiction_id, j.name, j.state_code, count(c.coc_code) as main_cocs
from {{ ref('jurisdictions') }} as j
left join {{ ref('continuum_of_care_jurisdiction') }} as c on c.jurisdiction_id = j.jurisdiction_id and c.is_main
where j.jurisdiction_category = 'county'
  and j.state_code <> 'PR'
  -- Baker, Dixie and Union counties, Florida; Logan and Pottawatomie counties, Oklahoma
  and j.geoid not in ('12003', '12029', '12125', '40083', '40125')
group by j.jurisdiction_id, j.name, j.state_code
having count(c.coc_code) <> 1
