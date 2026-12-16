-- Migration 121: one parent row per batch job, with YouTube, GPU, and dbt subtypes (#3640)
--
-- bronze.youtube_batch_job_runs and bronze.bronze_gpu_run stay in place and stay
-- readable. New runs are copied here as well. This file does not drop them.
-- Requires migration 111 (bronze.bronze_gpu_run) before the GPU backfill.
--
-- Apply:
--   psql "$OPEN_NAVIGATOR_DATABASE_URL" -v ON_ERROR_STOP=1 \
--     -f packages/hosting/scripts/neon/migrations/123_batch_job_run.sql

BEGIN;

CREATE TABLE IF NOT EXISTS bronze.batch_job_run (
    id                uuid PRIMARY KEY,
    source_ref        text NOT NULL UNIQUE,
    job_kind          text NOT NULL CHECK (job_kind IN ('youtube', 'gpu', 'dbt', 'load', 'deploy')),
    command           text,
    status            text NOT NULL,
    started_at        timestamptz,
    finished_at       timestamptz,
    duration_seconds  double precision,
    exit_code         integer,
    created_at        timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_batch_job_run_started
    ON bronze.batch_job_run (started_at DESC);

CREATE INDEX IF NOT EXISTS idx_batch_job_run_kind_started
    ON bronze.batch_job_run (job_kind, started_at DESC);

COMMENT ON TABLE bronze.batch_job_run IS
    'One row per batch, GPU, dbt, load, or deploy run. Owns command, status, start, finish, duration, and exit code (#3640).';

CREATE TABLE IF NOT EXISTS bronze.batch_job_run_youtube (
    batch_job_run_id  uuid PRIMARY KEY REFERENCES bronze.batch_job_run (id) ON DELETE CASCADE,
    batch_id          varchar(128) NOT NULL UNIQUE,
    step              varchar(32) NOT NULL,
    updated_at        timestamptz NOT NULL,
    config            jsonb NOT NULL DEFAULT '{}',
    summary           jsonb NOT NULL DEFAULT '{}',
    payload           jsonb NOT NULL
);

COMMENT ON TABLE bronze.batch_job_run_youtube IS
    'YouTube-only fields for one batch_job_run. One row per bronze.youtube_batch_job_runs row (#3640).';

CREATE TABLE IF NOT EXISTS bronze.batch_job_run_gpu (
    batch_job_run_id          uuid PRIMARY KEY REFERENCES bronze.batch_job_run (id) ON DELETE CASCADE,
    gpu_run_id                uuid NOT NULL UNIQUE,
    step_name                 text NOT NULL,
    gpu_count                 integer NOT NULL,
    gpu_name                  text,
    gpu_hours                 double precision NOT NULL,
    gpu_sample_count          integer,
    avg_gpu_utilization_pct   double precision,
    max_gpu_memory_used_mb    double precision,
    energy_wh                 double precision,
    video_id                  text,
    jurisdiction_id           text,
    run_id                    text,
    host_name                 text
);

COMMENT ON TABLE bronze.batch_job_run_gpu IS
    'GPU-only fields for one batch_job_run. Wall time stays on the parent as duration_seconds (#3640).';

CREATE TABLE IF NOT EXISTS bronze.batch_job_run_dbt (
    batch_job_run_id  uuid PRIMARY KEY REFERENCES bronze.batch_job_run (id) ON DELETE CASCADE,
    selector          text,
    target_name       text,
    invocation_id     text,
    project_dir       text
);

COMMENT ON TABLE bronze.batch_job_run_dbt IS
    'dbt-only fields for one invocation. The parent holds the full command line, status, and duration (#3640).';

CREATE TABLE IF NOT EXISTS bronze.batch_job_run_step (
    id                 uuid PRIMARY KEY,
    batch_job_run_id   uuid NOT NULL REFERENCES bronze.batch_job_run (id) ON DELETE CASCADE,
    node_name          text NOT NULL,
    status             text NOT NULL,
    started_at         timestamptz,
    finished_at        timestamptz,
    duration_seconds   double precision,
    UNIQUE (batch_job_run_id, node_name)
);

CREATE INDEX IF NOT EXISTS idx_batch_job_run_step_run
    ON bronze.batch_job_run_step (batch_job_run_id);

COMMENT ON TABLE bronze.batch_job_run_step IS
    'One dbt node (model, test, hook, or operation) inside a batch_job_run invocation (#3640).';

-- Copy YouTube history. Duration is the clock difference when both ends are stored.
INSERT INTO bronze.batch_job_run (
    id, source_ref, job_kind, command, status, started_at, finished_at, duration_seconds, exit_code
)
SELECT
    gen_random_uuid(),
    'youtube:' || y.batch_id,
    'youtube',
    NULL,
    y.status,
    y.started_at,
    y.finished_at,
    CASE
        WHEN y.started_at IS NOT NULL AND y.finished_at IS NOT NULL
            THEN EXTRACT(EPOCH FROM (y.finished_at - y.started_at))
        ELSE NULL
    END,
    NULL
FROM bronze.youtube_batch_job_runs y
WHERE NOT EXISTS (
    SELECT 1 FROM bronze.batch_job_run r
    WHERE r.source_ref = 'youtube:' || y.batch_id
);

INSERT INTO bronze.batch_job_run_youtube (
    batch_job_run_id, batch_id, step, updated_at, config, summary, payload
)
SELECT
    r.id,
    y.batch_id,
    y.step,
    y.updated_at,
    y.config,
    y.summary,
    y.payload
FROM bronze.youtube_batch_job_runs y
JOIN bronze.batch_job_run r ON r.source_ref = 'youtube:' || y.batch_id
WHERE NOT EXISTS (
    SELECT 1 FROM bronze.batch_job_run_youtube u WHERE u.batch_id = y.batch_id
);

INSERT INTO bronze.batch_job_run (
    id, source_ref, job_kind, command, status, started_at, finished_at, duration_seconds, exit_code
)
SELECT
    gen_random_uuid(),
    'gpu:' || g.gpu_run_id::text,
    'gpu',
    NULL,
    'completed',
    g.started_at,
    g.ended_at,
    CASE
        WHEN g.started_at IS NOT NULL AND g.ended_at IS NOT NULL
            THEN EXTRACT(EPOCH FROM (g.ended_at - g.started_at))
        ELSE g.wall_seconds
    END,
    NULL
FROM bronze.bronze_gpu_run g
WHERE NOT EXISTS (
    SELECT 1 FROM bronze.batch_job_run r
    WHERE r.source_ref = 'gpu:' || g.gpu_run_id::text
);

INSERT INTO bronze.batch_job_run_gpu (
    batch_job_run_id, gpu_run_id, step_name, gpu_count, gpu_name, gpu_hours,
    gpu_sample_count, avg_gpu_utilization_pct, max_gpu_memory_used_mb, energy_wh,
    video_id, jurisdiction_id, run_id, host_name
)
SELECT
    r.id, g.gpu_run_id, g.step_name, g.gpu_count, g.gpu_name, g.gpu_hours,
    g.gpu_sample_count, g.avg_gpu_utilization_pct, g.max_gpu_memory_used_mb, g.energy_wh,
    g.video_id, g.jurisdiction_id, g.run_id, g.host_name
FROM bronze.bronze_gpu_run g
JOIN bronze.batch_job_run r ON r.source_ref = 'gpu:' || g.gpu_run_id::text
WHERE NOT EXISTS (
    SELECT 1 FROM bronze.batch_job_run_gpu u WHERE u.gpu_run_id = g.gpu_run_id
);

COMMIT;
