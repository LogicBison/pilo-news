-- Source-text requests become a durable queue.
--
-- A request no longer has to win the per-host pacing race at the moment it is
-- made: it is recorded as 'pending', and a worker downloads the page when the
-- host's pacing allows, one request at a time per host. The columns say when it
-- was asked for, when it is next due (also the lease while a worker holds it) and
-- how many real attempts it has had.

ALTER TABLE articles ADD COLUMN IF NOT EXISTS source_text_requested_at TIMESTAMPTZ;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS source_text_next_at TIMESTAMPTZ;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS source_text_attempts INTEGER NOT NULL DEFAULT 0;

ALTER TABLE articles DROP CONSTRAINT IF EXISTS articles_source_text_status_check;
ALTER TABLE articles
    ADD CONSTRAINT articles_source_text_status_check
    CHECK (source_text_status IN ('pending', 'ok', 'blocked', 'failed', 'skipped'));

CREATE INDEX IF NOT EXISTS ix_articles_source_text_due
    ON articles (source_text_next_at) WHERE source_text_status = 'pending';
