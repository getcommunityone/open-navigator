{{ config(materialized='table', tags=['intermediate', 'cause', 'keyword-fts']) }}

/*
int_cause_phrase (#3648): the keywords int_transcript_keyword_cause matches against transcripts.

One row per (cause_id, keyword), with the keyword as a sanitized tsquery (`q`): phraseto_tsquery for a keyword of two or
more words (an ordered phrase match), plainto_tsquery for one word. A keyword that sanitizes to an empty query (a
stop-word) is dropped. This is the cause_query logic int_transcript_keyword_cause had inline, unchanged. It is a table,
not a CTE, so the transcript match can read it from parallel workers and the tsqueries are built once, not once per
(transcript, keyword) pair. About 119 rows, rebuilt every run.

KEYWORD VOCABULARY: the curated EveryOrg cause vocabulary (editorial civic terms, NOT fabricated counts). KEEP IN SYNC
with int_meeting_cause and int_decision_cause: if you edit one, edit all three.

INJECTION SAFETY: each keyword goes through plainto_tsquery / phraseto_tsquery ('english', <kw>); no raw keyword text
becomes a tsquery operator.
*/

-- Curated EveryOrg cause keyword vocabulary — KEEP IN SYNC with int_meeting_cause and int_decision_cause.
with cause_keyword(cause_id, keyword) as (
    select * from (values
        ('animals', 'animal'), ('animals', 'animals'), ('animals', 'pet'),
        ('animals', 'pets'), ('animals', 'animal shelter'), ('animals', 'wildlife'),
        ('animals', 'veterinary'), ('animals', 'leash'),

        ('arts', 'arts'), ('arts', 'culture'), ('arts', 'cultural'),
        ('arts', 'museum'), ('arts', 'theater'), ('arts', 'theatre'),
        ('arts', 'mural'), ('arts', 'gallery'), ('arts', 'public art'),

        ('climate', 'climate'), ('climate', 'emissions'), ('climate', 'greenhouse gas'),
        ('climate', 'carbon'), ('climate', 'sustainability'), ('climate', 'resilience'),
        ('climate', 'renewable energy'), ('climate', 'solar'),

        ('disasters', 'disaster'), ('disasters', 'emergency'), ('disasters', 'hurricane'),
        ('disasters', 'tornado'), ('disasters', 'flood'), ('disasters', 'fema'),
        ('disasters', 'evacuation'), ('disasters', 'disaster relief'),

        ('education', 'education'), ('education', 'school'), ('education', 'schools'),
        ('education', 'student'), ('education', 'students'), ('education', 'teacher'),
        ('education', 'classroom'), ('education', 'curriculum'), ('education', 'literacy'),

        ('environment', 'environment'), ('environment', 'environmental'),
        ('environment', 'pollution'), ('environment', 'conservation'),
        ('environment', 'recycling'), ('environment', 'wetland'),
        ('environment', 'watershed'), ('environment', 'habitat'),

        ('foodbanks', 'food bank'), ('foodbanks', 'hunger'),
        ('foodbanks', 'food insecurity'), ('foodbanks', 'food pantry'),
        ('foodbanks', 'nutrition'), ('foodbanks', 'meals'),

        ('health', 'health'), ('health', 'healthcare'), ('health', 'hospital'),
        ('health', 'clinic'), ('health', 'medical'), ('health', 'public health'),
        ('health', 'vaccine'),

        -- "oral health" is a synonym for "dental health"; both map to dental-health.
        ('dental-health', 'dental health'), ('dental-health', 'oral health'),
        ('dental-health', 'dental'), ('dental-health', 'dentist'),
        ('dental-health', 'dental care'), ('dental-health', 'dental clinic'),
        ('dental-health', 'tooth decay'), ('dental-health', 'oral hygiene'),

        ('humanitarian', 'humanitarian'), ('humanitarian', 'refugee'),
        ('humanitarian', 'humanitarian aid'), ('humanitarian', 'displaced'),

        ('justice', 'justice'), ('justice', 'civil rights'), ('justice', 'equity'),
        ('justice', 'discrimination'), ('justice', 'police reform'),
        ('justice', 'reentry'),

        ('lgbt', 'lgbtq'), ('lgbt', 'lgbt'), ('lgbt', 'transgender'),
        ('lgbt', 'pride'),

        ('mental-health', 'mental health'), ('mental-health', 'suicide'),
        ('mental-health', 'counseling'), ('mental-health', 'behavioral health'),
        ('mental-health', 'addiction'), ('mental-health', 'substance abuse'),

        ('religion', 'church'), ('religion', 'faith'), ('religion', 'religious'),
        ('religion', 'congregation'), ('religion', 'ministry'), ('religion', 'worship'),

        ('seniors', 'senior'), ('seniors', 'seniors'), ('seniors', 'elderly'),
        ('seniors', 'aging'), ('seniors', 'retirement'), ('seniors', 'medicare'),

        ('water', 'drinking water'), ('water', 'wastewater'), ('water', 'sewer'),
        ('water', 'watershed'), ('water', 'stormwater'), ('water', 'clean water'),

        ('women', 'women'), ('women', 'gender'), ('women', 'maternal'),
        ('women', 'domestic violence'),

        ('youth', 'youth'), ('youth', 'children'), ('youth', 'juvenile'),
        ('youth', 'after-school'), ('youth', 'childcare'), ('youth', 'recreation')
    ) as v(cause_id, keyword)
),

-- Sanitize each keyword to a tsquery (phraseto for multi-word ordered match,
-- plainto for single words). Drop keywords that sanitize to empty (stop-words).
cause_query as (
    select
        ck.cause_id,
        ck.keyword,
        nullif(
            case
                when array_length(regexp_split_to_array(trim(ck.keyword), '\s+'), 1) >= 2
                    then phraseto_tsquery('english', ck.keyword)::text
                else plainto_tsquery('english', ck.keyword)::text
            end,
            ''
        ) as pq
    from cause_keyword ck
)

select
    cause_id::text      as cause_id,
    keyword::text       as keyword,
    pq::tsquery         as q
from cause_query
where pq is not null
