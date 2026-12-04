{#-
    Timed caption cues from a transcript relation (#445, #1676), shared by
    int_data_center_transcript__passage and int_data_center__public_comment_moment so a cue
    is read the same way wherever a second is served.

    Input: a relation or CTE name with video_id, segments (JSON array of cues with
    start/text, or null) and caption_text_timed ("{HH:MM:SS} words ..." markers, or null).
    Output rows: video_id, timing_source, start_s, cue_text, ord. Cues come from segments;
    when a transcript has no segments, from caption_text_timed if it has at least 20 markers
    (else it is untimed and gives no cues). The caption tool's "[N SECOND PAUSE]" /
    "<N MINUTE PASSED>" notes are removed from caption_text_timed cue text.
-#}
{% macro timed_transcript_cues(candidates) -%}
select
    c.video_id,
    'segments'::text                    as timing_source,
    (s.cue ->> 'start')::numeric        as start_s,
    s.cue ->> 'text'                    as cue_text,
    s.ord
from {{ candidates }} as c
cross join lateral jsonb_array_elements(c.segments) with ordinality as s(cue, ord)
where c.segments is not null
  and (s.cue ->> 'start') ~ '^[0-9]+(\.[0-9]+)?$'

union all

select
    c.video_id,
    'caption_text_timed'::text          as timing_source,
    (m.parts[1]::int * 3600 + m.parts[2]::int * 60 + m.parts[3]::int)::numeric as start_s,
    regexp_replace(m.parts[4], '\[\d+ SECONDS? PAUSE\]|<\d+ MINUTES? PASSED>', ' ', 'g') as cue_text,
    m.ord
from {{ candidates }} as c
cross join lateral regexp_matches(
    c.caption_text_timed, '\{(\d+):(\d\d):(\d\d)\}([^{]*)', 'g'
) with ordinality as m(parts, ord)
where c.segments is null
  and c.caption_text_timed is not null
  and (select count(*) from regexp_matches(c.caption_text_timed, '\{\d+:\d\d:\d\d\}', 'g')) >= 20
{%- endmacro %}
