-- Migration: bronze speaker turns from diarization of stored meeting audio (#2970)
-- Grain: one row per speaker turn. Written by `python -m llm.gpu.diarization_bronze`.
-- Bronze, not served: no FKs. Speaker labels are model labels (SPEAKER_00), never names.
BEGIN;

CREATE TABLE IF NOT EXISTS bronze.bronze_meeting_diarization (
    source         text             NOT NULL,  -- same as bronze.bronze_meeting_audio.source
    source_id      text             NOT NULL,  -- same as bronze.bronze_meeting_audio.source_id
    turn_index     integer          NOT NULL,
    start_seconds  double precision NOT NULL,
    end_seconds    double precision NOT NULL,
    speaker_label  text             NOT NULL,
    model          text,
    model_version  text,
    run_id         text,
    PRIMARY KEY (source, source_id, turn_index)
);

COMMENT ON TABLE bronze.bronze_meeting_diarization IS
    'One row per speaker turn of a diarized meeting audio (#2970). Labels are model labels, not names.';

COMMIT;
