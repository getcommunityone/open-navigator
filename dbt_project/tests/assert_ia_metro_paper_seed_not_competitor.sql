-- #4965 / #4962: the metro-paper seed must not place a proprietary competitor.
select m.site_key
from {{ ref('ia_local_news_metro_paper_place') }} as m
where split_part(m.site_key, '/', 1) in (
    'patch.com', 'americansentiment.com', 'prophecygov.com', 'groundvue.org',
    'uslege.ai', 'myhamlet.com', 'govwell.com', 'citizenportal.ai',
    'mytownview.com', 'aware-lens.com', 'fiscalnote.com', 'civictally.com'
)
