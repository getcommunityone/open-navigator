{% macro trending_official_state_match(term_expr, n_words_expr, name_allowed_as_expr, state_code_expr) %}
(
    {{ name_allowed_as_expr }} is distinct from 'public_official'
    or exists (
        select 1
        from {{ ref('int_trending_term__official_name') }} as o
        where (
            o.name_key = {{ term_expr }}
            or (
                {{ n_words_expr }} = 3
                and o.name_key in (
                    (string_to_array({{ term_expr }}, ' '))[1] || ' ' || (string_to_array({{ term_expr }}, ' '))[2],
                    (string_to_array({{ term_expr }}, ' '))[2] || ' ' || (string_to_array({{ term_expr }}, ' '))[3]
                )
            )
        )
        and o.state_code = upper(btrim({{ state_code_expr }}))
    )
)
{% endmacro %}
