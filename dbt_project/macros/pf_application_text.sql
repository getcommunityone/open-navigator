{#- #5230: a Form 990-PF application text we can show, else null. Null when it says nothing (N/A, "see statement 18") or
    holds contact details (an email, a phone number, a titled or "contact" name): a private person is never shown. -#}
{% macro pf_application_text(col) -%}
case
    when {{ col }} is null then null
    when {{ col }} ~* '^\W*(n\W*/?\W*a|none|no|not applicable|same|various|see (the )?(attach|statement|stmt|above|below|part|note|supplement|schedule|footnote|line|additional)\w*.*)\W*$' then null
    when {{ col }} ~* '^\W*(\w{1,3}|none noted|none specific|varies|details available (up)?on request|see (application|misc|exhibit|in \w+|\W).*)\W*$'
        or {{ col }} ~* '^\W*see\M.{0,30}\mabove\W*$' then null
    when {{ col }} ~* '\m(see|refer to|per) (the )?(attached|attachment|statement|stmt|footnote|federal footnote)' then null
    when {{ col }} ~* '\mfootnotes?\M' then null
    when {{ col }} ~ '@' then null
    when {{ col }} ~ '\(?\d{3}\)?[ .-]*\d{3}[ .-]\d{4}' then null
    when {{ col }} ~* '\m(mr|mrs|ms|miss|dr|attn|attention|c/o)\M[.:]?\s+\w' then null
    when {{ col }} ~* '\m(contact|call|write to|addressed to|directed to|sent to|send to|mail to|submitted to|telephone|phone)\M' then null
    else {{ col }}
end
{%- endmacro %}
