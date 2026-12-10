{% macro charity_core(name_column) %}
    {#- #1074: the "core" of a charity name, to spot a transfer from a charity to itself (a trust paying its own
        foundation). Uppercase, punctuation to space, drop the legal-form and filler words, squeeze spaces. -#}
    nullif(btrim(regexp_replace(regexp_replace(
        regexp_replace(upper(coalesce({{ name_column }}, '')), '[^A-Z0-9]+', ' ', 'g'),
        '\m(THE|TRUST|FOUNDATION|FUND|INC|INCORPORATED|CORP|CORPORATION|CO|LLC|OF|AND)\M', ' ', 'g'
    ), '\s+', ' ', 'g')), '')
{% endmacro %}

{% macro is_same_charity(grantor_name_column, grantee_name_column) %}
    {#- True when grantor and grantee have the same core name (at least 4 characters). -#}
    coalesce(length({{ charity_core(grantor_name_column) }}) >= 4
             and {{ charity_core(grantor_name_column) }} = {{ charity_core(grantee_name_column) }}, false)
{% endmacro %}
