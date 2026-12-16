-- #3452: a GSA .gov row matched on the registrant's mailing city, or on a longer agency
-- name that only starts with the place, must not stay attached. North Little Rock's served
-- site has to be its own government (nlr.ar.gov or northlittlerock.ar.gov), not Lake Village.
-- Delevan's league and Wikipedia rows still name Yorkshire (#3656); this test checks the GSA
-- attachment only for that village.
with bad(jurisdiction_id, domain_name) as (
    select * from (values
        ('north_little_rock_0550450', 'lakevillagear.gov'),
        ('des_moines_1921000', 'ciww.gov'),
        ('traverse_city_2680340', 'elmwoodmi.gov'),
        ('traverse_city_2680340', 'garfieldmi.gov'),
        ('ashland_5503225', 'townofpilsenwi.gov'),
        ('downingtown_4219752', 'eastcalntownship.gov'),
        ('coleman_2617100', 'warrentwpmi.gov'),
        ('delevan_3620115', 'yorkshireny.gov'),
        ('silver_creek_3667411', 'hanoverny.gov')
    ) as v(jurisdiction_id, domain_name)
),

still_attached as (
    select b.jurisdiction_id || ' still has GSA ' || w.domain_name as failure
    from bad as b
    join {{ ref('int_jurisdiction_websites') }} as w
        on w.jurisdiction_id = b.jurisdiction_id
       and lower(w.domain_name) = b.domain_name
       and w.website_source = 'gsa'
),

served_neighbour as (
    select j.jurisdiction_id || ' still served ' || j.website_url as failure
    from {{ ref('jurisdictions') }} as j
    join bad as b
        on b.jurisdiction_id = j.jurisdiction_id
    where j.jurisdiction_id <> 'delevan_3620115'
      and j.website_url is not null
      and lower(j.website_url) like '%' || b.domain_name || '%'
),

north_little_rock as (
    select 'north little rock served ' || coalesce(j.website_url, '(none)') as failure
    from {{ ref('jurisdictions') }} as j
    where j.jurisdiction_id = 'north_little_rock_0550450'
      and coalesce(j.website_url, '') !~* '(^|[^a-z0-9])(www\.)?(nlr\.ar\.gov|northlittlerock\.ar\.gov)([^a-z0-9]|$)'
)

select failure from still_attached
union all
select failure from served_neighbour
union all
select failure from north_little_rock
union all
select 'jefferson county wv served ' || coalesce(j.website_url, '(none)')
from {{ ref('jurisdictions') }} as j
where j.jurisdiction_id = 'jefferson_54037'
  and coalesce(j.website_url, '') !~* '(^|[^a-z0-9])(www\.)?jeffcowv\.gov([^a-z0-9]|$)'
