{#-
    Faith-based provider flag (#2319), driven by the faith_based_org_rule seed.

    Returns a SELECT over `input_relation` (a CTE or relation with an id, a name and a 2-letter state code) giving,
    per row: the id, is_faith_based (true or null, never false: a name that matches nothing is unknown, not secular),
    faith_affiliation (a named network's affiliation, else null) and faith_basis ('name_match' when a rule matched).

    How it matches, case-insensitively:
      1. Every `exclude` rule that applies (no state_code, or the row's state) is cut out of the name first, so
         "Church St" or "Falls Church" can't count while "St. Mark's Church on Church St" still does.
      2. The first `network` rule that matches the rest wins (it names the affiliation); else the first `word` rule
         (church, parish, ministries, synagogue, mosque ...), with no affiliation.
    Ambiguous words ("mission", "temple", "faith", "grace") are not rules: they would need review, so they stay null.
    This flags organizations only. It never infers anyone's religion.
-#}
{% macro faith_based_flag(input_relation, id_col='resource_id', name_col='name', state_col='state_code') %}
    select
        c.{{ id_col }},
        case when m.rule_id is not null then true end        as is_faith_based,
        m.affiliation                                       as faith_affiliation,
        case when m.rule_id is not null then 'name_match' end as faith_basis
    from (
        select
            i.{{ id_col }},
            regexp_replace(coalesce(i.{{ name_col }}, ''), coalesce(ex.pat, '$^'), ' ', 'gi') as cleaned_name
        from {{ input_relation }} as i
        left join lateral (
            select string_agg('(' || r.pattern || ')', '|' order by r.rule_id) as pat
            from {{ ref('faith_based_org_rule') }} as r
            where r.kind = 'exclude' and (r.state_code is null or r.state_code = i.{{ state_col }})
        ) as ex on true
    ) as c
    left join lateral (
        select r.rule_id, r.affiliation
        from {{ ref('faith_based_org_rule') }} as r
        where r.kind in ('network', 'word') and c.cleaned_name ~* r.pattern
        order by case r.kind when 'network' then 0 else 1 end, r.rule_id
        limit 1
    ) as m on true
{% endmacro %}
