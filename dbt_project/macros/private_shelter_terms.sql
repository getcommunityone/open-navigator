{% macro private_shelter_terms() -%}
    {#- The words that mark a shelter that keeps its location private (#2285, #5848), for a `~*` test in single quotes. -#}
    \m(domestic (violence|abuse)|intimate partner violence|partner abuse|family violence|battered (women|woman|spouse|spouses|person|persons)|sexual assault|rape crisis|safe ?houses?|dv shelters?|abuse shelters?|violence (crisis|prevention|intervention|shelters?|centers?|centres?|services)|women[''’]?s (crisis|safe))\M
{%- endmacro %}
