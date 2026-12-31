{% macro is_mayor_title(column) -%}
{#- True for the mayor's own seat, not the vice mayor's, a deputy's or the mayor pro tem's (#5906). -#}
({{ column }} ~* '\ymayor\y' and {{ column }} !~* '(vice|deputy|assistant|former|interim|acting)[ -]+mayor|mayor[ ,-]+pro\y|council|clerk|chief|staff|office|court|assistant|aide|secretary')
{%- endmacro %}
