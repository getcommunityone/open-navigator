{% macro data_center_side_on_centers(stance_bucket, headline, quote) %}
{#-
    The side on data centers, not the side on the agenda item (#3748).

    public_comment.stance_bucket is the side the extraction gave the agenda item. On an item
    that restricts data centers (a moratorium, a conditional use permit, a regulation, a
    restriction or a setback), speaking for that item is not speaking for data centers.
    for or against is kept only when the speaker's own quote says that side about a data
    center. A quote that says both, or neither, is null, and the card shows no side.
    On any other item the extraction's stance is kept. Question and neutral pass through.
-#}
(
    case
        when coalesce({{ headline }}, '') ~* '\y(moratorium|conditional\s+use|regulat\w*|restrict\w*|setbacks?)\y'
         and ({{ stance_bucket }}) in ('for', 'against')
        then case
            when coalesce({{ quote }}, '') ~* '{{ data_center_regex() }}'
             and (
                    coalesce({{ quote }}, '') ~* '\y(moratorium|setbacks?|do not want|opposed|oppose|object|out of town)\y'
                 or coalesce({{ quote }}, '') ~* 'don''t want'
                 or coalesce({{ quote }}, '') ~* 'mad about'
                 or coalesce({{ quote }}, '') ~* 'move my business'
                 or coalesce({{ quote }}, '') ~* '\ynot here\y'
             )
             and not (
                    coalesce({{ quote }}, '') ~* '\y(we need|welcome)\y'
                 or coalesce({{ quote }}, '') ~* '\yneed (this|these|the|a|more)\y'
                 or coalesce({{ quote }}, '') ~* '\yin favor of\y'
             )
            then 'against'
            when coalesce({{ quote }}, '') ~* '{{ data_center_regex() }}'
             and (
                    coalesce({{ quote }}, '') ~* '\y(we need|welcome)\y'
                 or coalesce({{ quote }}, '') ~* '\yneed (this|these|the|a|more)\y'
                 or coalesce({{ quote }}, '') ~* '\yin favor of\y'
             )
            then 'for'
            else null
        end
        else {{ stance_bucket }}
    end
)
{% endmacro %}
