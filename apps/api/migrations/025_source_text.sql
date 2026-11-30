-- Temporary source text for the partner processing worker.
--
-- The page behind an article is fetched on request, kept only long enough to be
-- processed, then purged. It lives apart from `content` (the partner's own
-- output) so it never changes an article's processing state, is never shown on
-- a public route, and can be dropped without touching anything the partner wrote.

ALTER TABLE articles ADD COLUMN IF NOT EXISTS source_text TEXT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS source_text_status TEXT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS source_text_error TEXT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS source_text_fetched_at TIMESTAMPTZ;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS source_text_expires_at TIMESTAMPTZ;

ALTER TABLE articles DROP CONSTRAINT IF EXISTS articles_source_text_status_check;
ALTER TABLE articles
    ADD CONSTRAINT articles_source_text_status_check
    CHECK (source_text_status IN ('ok', 'blocked', 'failed', 'skipped'));

CREATE INDEX IF NOT EXISTS ix_articles_source_text_expires
    ON articles (source_text_expires_at) WHERE source_text IS NOT NULL;
