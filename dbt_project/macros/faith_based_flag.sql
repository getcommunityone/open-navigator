{#-
    Faith-based provider flag (#2319, #3712), combining three bases in precedence order:
      1. `source_category`: the source directory's own category or taxonomy marks the listing faith-based
         (when `source_category_col` is passed).
      2. `irs_church_or_religious`: the organization matched an IRS Exempt Organizations record with
         foundation code 10 (church) or NTEE major group X (religion-related) (when `irs_religious_col`
         is passed and true).
      3. `name_match`: a `network` or `word` rule from seed `faith_based_org_rule` matches the cleaned name.

    Returns a SELECT over `input_relation` (a CTE or relation with an id, a name and a 2-letter state code) giving,
    per row:
      - `{{ id_col }}`
      - `is_faith_based` (true or null, never false: an unmatched row is unknown, not secular)
      - `faith_affiliation` (a named network's affiliation when a `network` rule matches the cleaned name, else null;
        preserved even when a stronger basis sets `faith_basis`)
      - `faith_basis` ('source_category', 'irs_church_or_religious', 'name_match', or null)

    How name matching works, case-insensitively:
      1. Every `exclude` rule that applies (no state_code, or the row's state) is cut out of the name first, so
         "Church St" or "Falls Church" can't count while "St. Mark's Church on Church St" still does.
      2. The first `network` rule that matches the rest wins (it names the affiliation); else the first `word` rule
         (church, parish, ministries, synagogue, mosque ...), with no affiliation.
    Ambiguous words ("mission", "temple", "faith", "grace") are not name rules: they stay null unless backed by a
    source category or an IRS church/religious record.
    This flags organizations only. It never infers anyone's religion.
-#}
{% macro faith_based_flag(
    input_relation,
    id_col='resource_id',
    name_col='name',
    state_col='state_code',
    source_category_col=none,
    irs_religious_col=none
) %}
    select
        c.{{ id_col }},
        case
            when c.is_source_cat or c.is_irs_rel or m.rule_id is not null then true
        end                                                  as is_faith_based,
        m.affiliation                                        as faith_affiliation,
        case
            when c.is_source_cat then 'source_category'
            when c.is_irs_rel then 'irs_church_or_religious'
            when m.rule_id is not null then 'name_match'
        end                                                  as faith_basis
    from (
        select
            i.{{ id_col }},
            regexp_replace(coalesce(i.{{ name_col }}, ''), coalesce(ex.pat, '$^'), ' ', 'gi') as cleaned_name,
            {% if source_category_col is not none %}
            (replace(coalesce(i.{{ source_category_col }}, ''), '_', ' ') ~* '\m(faith[- ]based|church(es)?|religious|ministr(y|ies)|synagogue|mosque|masjid)\M')
            {% else %}
            false
            {% endif %}                                      as is_source_cat,
            {% if irs_religious_col is not none %}
            coalesce(i.{{ irs_religious_col }}, false)
            {% else %}
            false
            {% endif %}                                      as is_irs_rel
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
