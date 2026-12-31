{#- One key for an area at a level (#5841): a short, even index value, not a secret. Codes can be hashed and matched, so what
    protects a home is which rows reel_area has. api/routes/reels.py makes the same key; a test checks they agree. #}
{% macro reel_area_key(level, code) -%}
md5('{{ level }}:' || {{ code }})
{%- endmacro %}
