{#
  One-time repair for #4841 (owner, 2026-12-21): two decisions about different meetings share one extraction_key and one
  event_decision_id, because bronze_events_analysis_ai ids restarted lower after the November 2026 reload. The older
  decision of each pair gets its own key and id; the newer one keeps them. Nothing is deleted.

    new extraction_key    = <old key>@<analysis_id>     (analysis_id = event_meeting_id, one per meeting)
    new event_decision_id = md5(new extraction_key)

  Why a run-operation: event_decision is append-only (full_refresh=false), and most tables that hold its id are
  protected_after_drop, so a build can't correct them.

  Rows that describe the older decision move to its new id:
    - tables built before the newer decisions arrived: every row on a shared id. The macro stops if such a table holds a
      row for any other decision as new as those, since it could no longer tell the two apart;
    - int_civic__decision_place: rows whose state isn't the newer decision's;
    - bronze_question_instance: rows copied from the older decision (same occurred_at);
    - weekly_edition_item: rows with the older decision's headline.
  Scores (int_civic__item_signals, int_civic__item_signal_norms, item_interestingness) and the live week already
  describe the newer decision and stay; the older decision gets its own scores when those tables are next built.

  All steps run in one transaction, so an error undoes them all. A second run finds no pair and changes nothing.

  Usage:
    dbt run-operation repair_reused_decision_ids                     # dry run: counts only
    dbt run-operation repair_reused_decision_ids --args '{dry_run: false}'
#}
{% macro repair_reused_decision_ids(dry_run=true) %}
    {%- set dec = ref('event_decision') -%}
    {#- run_query commits each statement unless a transaction is open -#}
    {%- do run_query('begin') -%}
    {%- do run_query(
        'create temporary table reused_decision_id on commit drop as'
        ~ ' select o.event_decision_id::text as old_id, md5(o.extraction_key || \'@\' || o.analysis_id) as new_id,'
        ~ ' o.extraction_key as old_key, o.extraction_key || \'@\' || o.analysis_id as new_key,'
        ~ ' o.extracted_at as old_at, n.extracted_at as new_at, o.headline as old_headline, n.headline as new_headline,'
        ~ ' n.state_code as new_state_code'
        ~ ' from ' ~ dec ~ ' o join ' ~ dec ~ ' n on n.extraction_key = o.extraction_key'
        ~ ' and n.extracted_at > o.extracted_at and n.analysis_id is distinct from o.analysis_id') -%}
    {%- set pairs = run_query('select count(*), count(distinct old_key), count(distinct new_id) from reused_decision_id').rows[0] -%}
    {{ log('pairs: ' ~ pairs[0], info=true) }}
    {%- if pairs[0] != pairs[1] or pairs[0] != pairs[2] -%}
        {{ exceptions.raise_compiler_error('A key is shared by more than two decisions; this repair handles pairs only.') }}
    {%- endif -%}

    {%- for m in ['int_event_decision__jurisdiction', 'decision_place_label', 'event_decision_place', 'decision_speakers',
                  'int_decision_topic', 'int_decision_cause'] -%}
        {%- set rel = ref(m) -%}
        {%- set newer = run_query(
            'select count(*) from ' ~ rel ~ ' x join ' ~ dec ~ ' d on d.event_decision_id::text = x.event_decision_id::text'
            ~ ' where d.extracted_at >= (select min(new_at) from reused_decision_id)'
            ~ ' and not exists (select 1 from reused_decision_id r where r.old_id = x.event_decision_id::text)'
        ).columns[0].values()[0] -%}
        {%- if newer | int > 0 -%}
            {{ exceptions.raise_compiler_error(m ~ ' was rebuilt after the newer decisions arrived; its rows need a different rule.') }}
        {%- endif -%}
        {%- set pk = ", event_decision_place_id = md5(r.new_id || '|' || x.place_id)" if m == 'event_decision_place' else '' -%}
        {%- do _repair_attribution_step(dry_run, m,
            'select count(*) from ' ~ rel ~ ' x join reused_decision_id r on r.old_id = x.event_decision_id::text',
            'update ' ~ rel ~ ' x set event_decision_id = r.new_id' ~ pk
            ~ ' from reused_decision_id r where r.old_id = x.event_decision_id::text') -%}
    {%- endfor -%}

    {%- set civic = ref('int_civic__decision_place') -%}
    {%- set civic_match = ' r.old_id = x.event_decision_id::text and x.state_code is distinct from r.new_state_code' -%}
    {%- do _repair_attribution_step(dry_run, 'int_civic__decision_place',
        'select count(*) from ' ~ civic ~ ' x join reused_decision_id r on' ~ civic_match,
        'update ' ~ civic ~ ' x set event_decision_id = r.new_id from reused_decision_id r where' ~ civic_match) -%}

    {%- for rel in [source('pq_bronze', 'bronze_question_instance'), ref('question_instance')] -%}
        {%- set qi_match = " r.old_id = x.source_id and x.source_type = 'local_decision' and x.occurred_at = r.old_at" -%}
        {%- do _repair_attribution_step(dry_run, rel.identifier,
            'select count(*) from ' ~ rel ~ ' x join reused_decision_id r on' ~ qi_match,
            'update ' ~ rel ~ ' x set source_id = r.new_id from reused_decision_id r where' ~ qi_match) -%}
    {%- endfor -%}

    {%- set wk = ref('weekly_edition_item') -%}
    {%- set wk_match = " r.old_id = x.source_id and x.source_kind = 'decision' and x.title = r.old_headline and x.title is distinct from r.new_headline" -%}
    {%- do _repair_attribution_step(dry_run, 'weekly_edition_item',
        'select count(*) from ' ~ wk ~ ' x join reused_decision_id r on' ~ wk_match,
        'update ' ~ wk ~ ' x set source_id = r.new_id, weekly_edition_item_id ='
        ~ " md5(x.jurisdiction_id || '|' || x.week_start::text || '|' || x.section || '|' || r.new_id)"
        ~ ' from reused_decision_id r where' ~ wk_match) -%}

    {%- set dec_match = ' r.old_key = d.extraction_key and r.old_at = d.extracted_at' -%}
    {%- do _repair_attribution_step(dry_run, 'event_decision',
        'select count(*) from ' ~ dec ~ ' d join reused_decision_id r on' ~ dec_match,
        'update ' ~ dec ~ ' d set extraction_key = r.new_key, event_decision_id = r.new_id'
        ~ ' from reused_decision_id r where' ~ dec_match) -%}

    {#- The question rows' own key is built from source_id (policy_questions/assign_instances.py). Left on the shared id, the
        next clustering run would write the newer decision over the moved row. A dry run before the repair counts 0. -#}
    {%- for rel in [source('pq_bronze', 'bronze_question_instance'), ref('question_instance')] -%}
        {%- set key = "md5(x.source_type || '|' || x.source_id || '|' || x.question_id)" -%}
        {%- set key_match = " d.event_decision_id::text = x.source_id and d.extraction_key like '%@%'"
            ~ " and x.source_type = 'local_decision' and x.instance_id is distinct from " ~ key -%}
        {%- do _repair_attribution_step(dry_run, rel.identifier ~ ' (row key)',
            'select count(*) from ' ~ rel ~ ' x join ' ~ dec ~ ' d on' ~ key_match,
            'update ' ~ rel ~ ' x set instance_id = ' ~ key ~ ' from ' ~ dec ~ ' d where' ~ key_match) -%}
    {%- endfor -%}

    {%- do run_query('rollback' if dry_run else 'commit') -%}
{% endmacro %}


{#
  The same repair for event_topic (#4841): 9 topic rows from May and June 2026 share their extraction_key and
  event_topic_id with a row about a different meeting, loaded in November or December 2026. The older row of each pair gets
  its own key and id, in the form the decisions use; the newer one keeps them. Nothing is deleted, and no other table
  stores event_topic_id. A second run finds no pair and changes nothing.

  Usage:
    dbt run-operation repair_reused_topic_ids                     # dry run: counts only
    dbt run-operation repair_reused_topic_ids --args '{dry_run: false}'
#}
{% macro repair_reused_topic_ids(dry_run=true) %}
    {%- set topic = ref('event_topic') -%}
    {%- do run_query('begin') -%}
    {%- do run_query(
        'create temporary table reused_topic_id on commit drop as'
        ~ ' select o.extraction_key as old_key, o.extracted_at as old_at, o.analysis_id as old_analysis_id,'
        ~ ' o.extraction_key || \'@\' || o.analysis_id as new_key'
        ~ ' from ' ~ topic ~ ' o join ' ~ topic ~ ' n on n.extraction_key = o.extraction_key'
        ~ ' and n.extracted_at > o.extracted_at and n.analysis_id is distinct from o.analysis_id') -%}
    {%- set pairs = run_query('select count(*), count(distinct old_key), count(distinct new_key) from reused_topic_id').rows[0] -%}
    {{ log('pairs: ' ~ pairs[0], info=true) }}
    {%- if pairs[0] != pairs[1] or pairs[0] != pairs[2] -%}
        {{ exceptions.raise_compiler_error('A key is shared by more than two topic rows; this repair handles pairs only.') }}
    {%- endif -%}

    {%- set match = ' r.old_key = t.extraction_key and r.old_at = t.extracted_at and r.old_analysis_id = t.analysis_id' -%}
    {%- do _repair_attribution_step(dry_run, 'event_topic',
        'select count(*) from ' ~ topic ~ ' t join reused_topic_id r on' ~ match,
        'update ' ~ topic ~ ' t set extraction_key = r.new_key, event_topic_id = md5(r.new_key)'
        ~ ' from reused_topic_id r where' ~ match) -%}

    {%- do run_query('rollback' if dry_run else 'commit') -%}
{% endmacro %}
