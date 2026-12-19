-- Migration: bronze tables for archive.org community_media meetings and their caption files (#4754)
-- Purpose: towns' own meeting recordings on archive.org (collection community_media) and the caption /
-- transcript file we read for each, best first (civic questions, then topics, then the rest).
-- Written by `python -m ingestion.archive_org.community_media` (list, rank, fetch-captions).
-- Grain: bronze_archive_org_meeting_item = one row per archive.org identifier;
--        bronze_archive_org_transcript   = one row per identifier (FK to the item), the gzipped caption file.
--
-- Usage:
-- psql $OPEN_NAVIGATOR_DATABASE_URL -f 135_create_bronze_archive_org.sql

BEGIN;

CREATE TABLE IF NOT EXISTS bronze.bronze_archive_org_meeting_item (
    identifier      text        PRIMARY KEY,           -- archive.org item identifier
    title           text,
    creator         text,                              -- the uploader; maps to a jurisdiction via the seed archive_org_uploader_jurisdiction
    meeting_date    date,
    addeddate       timestamptz,                       -- when archive.org added it; the incremental cursor
    description     text,                              -- description plus subjects, when read
    priority_class  smallint,                          -- 1 civic question, 2 topic, 3 rest; null = not ranked yet
    questions       text[],
    topics          text[],
    has_caption     boolean,                           -- null = metadata not read yet; false = no caption file
    caption_file    text,
    fetched_at      timestamptz
);

CREATE INDEX IF NOT EXISTS idx_bronze_archive_org_item_priority
    ON bronze.bronze_archive_org_meeting_item (priority_class, addeddate DESC);
CREATE INDEX IF NOT EXISTS idx_bronze_archive_org_item_creator
    ON bronze.bronze_archive_org_meeting_item (creator);

CREATE TABLE IF NOT EXISTS bronze.bronze_archive_org_transcript (
    identifier  text        PRIMARY KEY
                REFERENCES bronze.bronze_archive_org_meeting_item (identifier),
    format      text        NOT NULL,                  -- srt | vtt | txt
    text_gz     bytea       NOT NULL,                  -- the caption file, gzipped, as archive.org serves it
    source_url  text        NOT NULL,
    fetched_at  timestamptz NOT NULL DEFAULT now()
);

COMMENT ON TABLE bronze.bronze_archive_org_meeting_item IS
    'archive.org community_media meeting items, ranked by our topics and civic questions (#4754).';
COMMENT ON TABLE bronze.bronze_archive_org_transcript IS
    'Gzipped caption/transcript file for an archive.org meeting item (#4754).';

COMMIT;
