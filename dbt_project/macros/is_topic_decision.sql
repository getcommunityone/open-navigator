{# A decision on any curated topic but data centers, which keep is_data_center_decision (#945). The caller matches the
   topic's keywords to the headline; this leaves out what isn't a decision (#6040): an item that was only noted, discussed,
   heard or announced, a public comment heading, and a change to the order of the agenda. An outcome that also names an
   action ("Discussed and approved", "Presented for first reading") is a decision. A missing outcome is kept, as it is for
   data centers: the record doesn't say. #}
{% macro is_topic_decision(headline, outcome) -%}
(
    not (
        coalesce({{ outcome }}, '') ~* '^\s*(extensive |further |general |brief )?(noted|discuss|debated|deliberat|public (comment|testimony|input)|comment|candidate|statement|inform|update|present|report|announce|explain|heard|hearing (held|closed|opened)|public hearing (held|closed|opened|conducted)|received|reviewed|under review|considered|acknowledged|recogni[sz]ed|proclaimed|opened|closed|held\s*[.]?\s*$|made\s*[.]?\s*$|called\s*[.]?\s*$|read( into (the )?record)?\s*[.]?\s*$|advoca|citizen|resident|concern|inquir|clarif|submitted|entered into|skipped|no action|completed)'
        and coalesce({{ outcome }}, '') !~* '(approv|adopt|pass|\mden(y|ied)\M|tabled|reject|fail|continued|postpon|defer|authori[sz]|accept|award|withdr|grant|referr|amended|confirm|ratif|enact|repeal|first reading|second reading|received and filed|direct(ed|ion)|voted)'
    )
    and {{ headline }} !~* '^\s*public comments?\s*[:–—-]'
    and {{ headline }} !~* '^\s*((change|reorder|rearrange|amend|swap) (the )?agenda\M|agenda (order|items?) (changed|reordered|swapped|rearranged)\M)'
)
{%- endmacro %}
