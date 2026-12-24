{#-
  Sensitive-topic evidence screen (#1135; AGENTS.md "Privacy and data ethics").

  On these curated topics a verbatim evidence passage can quote a resident talking about their OWN status: housing,
  immigration, health or addiction, or being a victim. Such a passage is not served; topic_transcript_link sets
  evidence_passage to NULL and the tile shows no quote, as it already does when there is no highlight.

  sensitive_topic_ids: Drugs and overdoses (100009), Domestic violence (100013), Homelessness and shelters (100018),
  Immigration and sanctuary (100019), Homeless encampments (100109).

  first_person_status_regex: first person ("I", "we", "my") next to a status phrase. A deliberately simple,
  conservative rule: it catches "I am homeless", "I'm undocumented", "I'm in recovery", "my husband beat me", and
  leaves policy talk ("fund forty more beds at the homeless shelter") alone. It misses status said without the first
  person ("as a homeless man, ..."), so it narrows the risk, it does not remove it. It reads the passage and up to
  400 characters either side of the first mention, because ts_headline can cut the first words of a sentence. Limits are documented in
  web_docs/docs/development/privacy-and-data-ethics.md.
-#}

{% macro sensitive_topic_ids() -%}
100009, 100013, 100018, 100019, 100109
{%- endmacro %}

{% macro first_person_status_regex() -%}
'(\m(i|we)(\s*(''|’)(m|re|ve\s+been)|\s+(am|are|was|were|have\s+been|had\s+been|became|become))(\s+(currently|now|still|recently|also|myself|actually|just|basically))*\s+(an?\s+)?(homeless|unhoused|unsheltered|houseless|living\s+(in|out\s+of)\s+(my|our|a)\s+(car|truck|van|tent|vehicle)|sleeping\s+(outside|on\s+the\s+street|in\s+(my|our|a)\s+(car|tent))|undocumented|illegal|illegal\s+immigrant|immigrant|refugee|asylum\s+seeker|daca\s+recipient|dreamer|not\s+a\s+citizen|addict|alcoholic|addicted|recovering|in\s+recovery|sober|raped|abused|assaulted|beaten|stalked|trafficked|(a\s+)?(survivor|victim)\s+of)\M)|(\mi\s+(live|lived|sleep|slept)\s+in\s+my\s+(car|truck|van|tent)\M)|(\mi\s+(lost\s+my\s+(home|house|apartment)|came\s+here\s+(illegally|undocumented|without\s+papers)|overdosed|relapsed)\M)|(\mmy\s+(overdose|addiction|relapse|deportation|asylum\s+case|immigration\s+status|green\s+card|visa)\M)|(\mmy\s+(husband|wife|boyfriend|girlfriend|ex|ex-husband|ex-wife|ex-boyfriend|ex-girlfriend|partner|father|mother|dad|stepfather)\s+(hit|beat|abused|raped|choked|stalked|assaulted|threatened)\s+me\M)'
{%- endmacro %}

{#- context: optional SQL for the text around the passage (the highlight can cut "I'm" off its front). -#}
{% macro screen_first_person_status(passage, topic_id, context=none) -%}
case
    when {{ topic_id }} in ({{ sensitive_topic_ids() }})
     and (
        regexp_replace({{ passage }}, '</?mark>', '', 'g') ~* {{ first_person_status_regex() }}
        {%- if context %}
        or coalesce({{ context }}, '') ~* {{ first_person_status_regex() }}
        {%- endif %}
     )
    then null
    else {{ passage }}
end
{%- endmacro %}

{% macro topic_quote_screen_sync() -%}
{#- #5193: last post-hook of topic_transcript_link. A saved quote is screened when it is cut, but topic_quote_stamp_sync
    changes it later: "i'm [0:04:20] homeless" passed the screen, and without the stamp it is a speaker's own status.
    So every saved quote on the sensitive topics is screened again as it now reads. This also applies a change to the
    rule to quotes already saved. A no-op when all are clean. -#}
update {{ this }}
set evidence_passage = null
where topic_id in ({{ sensitive_topic_ids() }})
  and evidence_passage is not null
  and ({{ screen_first_person_status('evidence_passage', 'topic_id') }}) is null
{%- endmacro %}
