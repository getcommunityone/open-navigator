-- #4479: a linked official's government is in the same state and of the right kind, and is a real government; the
-- match method says "linked" exactly when there is a link; and every local official has a method.
select p.person_id, p.office, p.jurisdiction, p.state_code, p.jurisdiction_id, p.jurisdiction_match_method
from {{ ref('person_government') }} as p
left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = p.jurisdiction_id
where (p.office in ('government', 'county', 'school_board')) <> (p.jurisdiction_match_method is not null)
   or (p.jurisdiction_id is not null) <> (coalesce(p.jurisdiction_match_method, 'unmatched') not like 'unmatched%')
   or (p.jurisdiction_id is not null) <> (p.jurisdiction_match_confidence is not null)
   or (p.jurisdiction_id is not null and (
        j.state_code is distinct from p.state_code
        or not coalesce(j.is_government, false)
        or case p.office when 'county' then j.jurisdiction_type <> 'county'
                         when 'school_board' then j.jurisdiction_type <> 'school_district'
                         else j.jurisdiction_type <> (case when p.jurisdiction ~* '\scounty(\s+government)?$' then 'county'
                                                              when j.jurisdiction_type = 'town' then 'town' else 'city' end) end))
