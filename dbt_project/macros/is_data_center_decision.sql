{# The item itself must name the subject. A statement or public comment can
   mention a data center in passing without putting one to a vote (#945). #}
{% macro is_data_center_decision(headline, outcome) -%}
(
    coalesce({{ headline }}, '') ~* '{{ data_center_regex() }}'
    and coalesce({{ outcome }}, '') !~* '^\s*(noted|discussion( only)?|discussed|public comments?|no action( taken)?)\s*[.]?\s*$'
    and {{ headline }} !~* '^\s*public comments?\s*[:–—-]'
    and {{ headline }} !~* '^\s*((change|reorder|rearrange|amend|swap) (the )?agenda\M|agenda (order|items?) (changed|reordered|swapped|rearranged)\M)'
    -- Purchasing a service from a named provider is different from approving its facility.
    and not (
        {{ headline }} ~* '\m(procure|purchase|buy|renew|subscription|contract)\M'
        and {{ headline }} ~* '\m(from|with)\s+[^,;:]+\s+data[ -]?cent(er|re)\s*[.]?\s*$'
        and {{ headline }} ~* '\m(backup|storage|hosting|software|subscription|colocation)\M'
    )
)
{%- endmacro %}
