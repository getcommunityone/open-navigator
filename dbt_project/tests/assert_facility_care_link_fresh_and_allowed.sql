-- #2897: facility_care_link never serves a link checked more than 180 days before the build, a third-party link whose
-- terms aren't recorded as allowing links, or a page that isn't https://. Returns the rows that break a rule.
select l.facility_care_link_id, l.link_kind, l.publisher, l.checked_on
from {{ ref('facility_care_link') }} as l
left join {{ ref('facility_care_link_seed') }} as s
    on trim(s.facility_name) = l.facility_name
    and trim(s.jurisdiction_id) = l.jurisdiction_id
    and trim(s.link_kind) = l.link_kind
where l.checked_on < current_date - 180
   or (l.publisher = 'third_party' and s.third_party_terms_allow_link is not true)
   or (l.link_kind <> 'phone' and l.url_or_phone not like 'https://%')
