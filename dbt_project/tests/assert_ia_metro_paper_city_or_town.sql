-- #4965: a metro-paper seed row must point at one city or town, never a county or a guessed region.
select m.site_key, m.jurisdiction_id, j.jurisdiction_type
from {{ ref('ia_local_news_metro_paper_place') }} as m
left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = m.jurisdiction_id
where j.jurisdiction_id is null
   or j.jurisdiction_type not in ('city', 'town')
