{% macro event_documents_analyze(min_changed_fraction=0.10) -%}
{#-
    Post-hook for event_documents (#3666, part of #3642), run outside the transaction after the sync hook.

    ANALYZE on event_documents costs 6 to 17 minutes, almost all of it in compute_index_stats for the expression GIN
    over to_tsvector('english', content): every sampled row (300 x 100 = 30,000 transcripts) is detoasted and
    tokenised again. Running it on every incremental night paid that cost even when a few hundred rows changed.

    It now runs only when the statistics are likely to be wrong for the downstream models built in the same run (#533):
      * a full refresh, `--vars '{full_run: true}'`, or `--vars '{event_documents_analyze: true}'` (always);
      * otherwise, when the table was never analyzed, or when the rows changed since the last analyze
        (pg_stat_user_tables.n_mod_since_analyze) exceed min_changed_fraction of the table (pg_class.reltuples).
        10% is autoanalyze's own default threshold, so below it the planner keeps estimates autovacuum also accepts.

    The counter is read after the model's transaction has committed; the backend flushes its table counters to the
    shared statistics when it goes idle after that commit, so the night's inserts and deletes are counted.

    Not changed here (needs the API plans checked first): the STATISTICS target of the expression index column. Setting
    it to 0 or 10 would remove most of this cost from every ANALYZE, autoanalyze included, but `to_tsvector(...) @@ q`
    would then plan with the default selectivity (api/routes/search_postgres.py, api/routes/search.py).
-#}
{%- if flags.FULL_REFRESH or var('full_run', false) or var('event_documents_analyze', false) -%}
ANALYZE {{ this }}
{%- else -%}
DO $event_documents_analyze$
DECLARE
    v_changed bigint;
    v_rows    double precision;
    v_never   boolean;
BEGIN
    SELECT s.n_mod_since_analyze, c.reltuples, (s.last_analyze IS NULL AND s.last_autoanalyze IS NULL)
      INTO v_changed, v_rows, v_never
    FROM pg_stat_user_tables s
    JOIN pg_class c ON c.oid = s.relid
    WHERE s.relid = '{{ this }}'::regclass;

    IF v_never IS DISTINCT FROM FALSE OR v_rows < 1 OR v_changed > {{ min_changed_fraction }} * v_rows THEN
        RAISE NOTICE 'event_documents: % rows changed since the last analyze of about %; running ANALYZE',
            v_changed, v_rows::bigint;
        EXECUTE 'ANALYZE {{ this }}';
    ELSE
        RAISE NOTICE 'event_documents: % rows changed since the last analyze of about %; ANALYZE skipped',
            v_changed, v_rows::bigint;
    END IF;
END
$event_documents_analyze$
{%- endif %}
{%- endmacro %}
