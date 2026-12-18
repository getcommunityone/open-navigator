{#-
    Place of worship flag (#4319): true when a word rule from seed `place_of_worship_rule` matches the name after every
    `exclude` rule that applies (no state_code, or the row's state) is cut out of it. Null otherwise, never false: a
    name that says nothing tells us nothing. It doesn't say which faith, and it describes a place, never a person.
-#}
{% macro place_of_worship_flag(input_relation, id_col='resource_id', name_col='name', state_col='state_code') %}
    select
        c.{{ id_col }},
        case when c.cleaned_name ~* w.pat then true end as is_place_of_worship
    from (
        select
            i.{{ id_col }},
            regexp_replace(coalesce(i.{{ name_col }}, ''), coalesce(ex.pat, '$^'), ' ', 'gi') as cleaned_name
        from {{ input_relation }} as i
        left join lateral (
            select string_agg('(' || r.pattern || ')', '|' order by r.rule_id) as pat
            from {{ ref('place_of_worship_rule') }} as r
            where r.kind = 'exclude' and (r.state_code is null or r.state_code = i.{{ state_col }})
        ) as ex on true
    ) as c
    cross join (
        select string_agg('(' || r.pattern || ')', '|' order by r.rule_id) as pat
        from {{ ref('place_of_worship_rule') }} as r
        where r.kind = 'word'
    ) as w
{% endmacro %}
