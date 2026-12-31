{{ config(materialized='table', tags=['marts', 'open_data']) }}

/* Decisions on license plate readers and other public cameras (#5964). Grain: one row per decision.
   "flock" alone is not a term: it is also a surname and a word about birds. */
{{ topic_decision('alpr_decision_id',
   '\\y(license plate (reader|camera|recognition)s?|plate readers?|alprs?|flock (safety|cameras?|group)|surveillance (cameras?|technolog(y|ies))|video surveillance)\\y') }}
