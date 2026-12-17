{#- True when an organization's own name says it hands out food (#4281): "Trinity Food Pantry", "Loaves & Fishes",
    "Food Distribution Center". A grocery store ("FOOD 4 LESS #359"), a restaurant or a clinic that only has "food", "kitchen"
    or "manna" in its name doesn't. Case-insensitive, whole words. Null names give null. -#}
{% macro name_says_food(column) -%}
({{ column }} ~* '\m(pantry|pantries|soup ?kitchens?|community kitchen|kitchen of hope|food ?(banks?|shelf|shelves|closet|cupboard|locker|share|foodshare|rescue|bus|box|bags?|hubs?|depot|farmacy|pharmacy|ministry|ministries|programs?|distribution|assist|assistance|relief|aid|center|outreach|project|network|giveaway|runners)|food (and|&) (shelter|clothing)|foodshare|grocery giveaway|(free|emergency) (food|fridge|meals?|grocery|groceries|market)|(community|mobile) (fridge|meals?)|mobile (food|harvest|market|pantry)|food not|food for|second harvest|bread ?basket|loaves (and|&|n) fish(es)?|meals on wheels|meal (service|program|site)|feeding|feed (the|my)|hunger|bread of life|daily bread|breaking bread|manna)\M'
 and not ({{ column }} ~* '\m(hospice|dialysis|home health|palliative|nursing (home|center))\M' and not {{ column }} ~* '\m(pantry|pantries|food)\M'))
{%- endmacro %}
