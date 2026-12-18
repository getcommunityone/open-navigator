{#- A district name reduced for matching Open States to Census (#4404): lower case, no leading zeros in numbers,
    without the words 'and', 'district', 'ward', and without anything but letters and digits.
    'Merrimack 08' and 'Merrimack 8' -> 'merrimack8'; 'Norfolk, Worcester and Middlesex' -> 'norfolkworcestermiddlesex'. -#}
{% macro legislative_district_key(expr) -%}
regexp_replace(
    regexp_replace(
        regexp_replace(lower(coalesce({{ expr }}, '')), '\m(and|district|ward)\M', '', 'g'),
        '\m0+(\d)', '\1', 'g'),
    '[^a-z0-9]', '', 'g')
{%- endmacro %}
