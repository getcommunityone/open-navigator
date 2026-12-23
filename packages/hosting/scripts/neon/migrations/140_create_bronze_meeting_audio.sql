-- Migration: bronze tracking table for every meeting's stored audio (#2970)
-- Grain: one row per (source, source_id). Written by `python -m scrapers.youtube.download_meeting_audio`
-- (it also creates the table if missing). Bronze, not served: no FKs.
BEGIN;

CREATE TABLE IF NOT EXISTS bronze.bronze_meeting_audio (
    source           text        NOT NULL,  -- youtube | granicus | suiteone | openpublica ...
    source_id        text        NOT NULL,  -- the source's stable id (YouTube video_id)
    video_id         text,
    meeting_id       text,
    blob_url         text,
    bytes            bigint,
    duration_seconds double precision,
    codec            text,
    bitrate_kbps     integer,
    fetched_at       timestamptz NOT NULL DEFAULT now(),
    status           text        NOT NULL,  -- stored | failed
    error            text,
    PRIMARY KEY (source, source_id)
);

COMMENT ON TABLE bronze.bronze_meeting_audio IS
    'Each meeting''s stored audio: source, blob URL, bytes, codec, status (#2970). Re-runs skip what is held.';

COMMIT;
