-- Partner article API: content write-back and processing state.
--
-- A third party reads articles, fetches and parses the source page itself, and
-- writes back title, content and summary. This migration only adds the places to
-- keep that work; the processing state (new / parsed / summarized / ready) is
-- derived in SQL from `content` and `summary`, so it cannot drift.
--
-- `partner_updated_at` marks an article a partner has edited: ingestion keeps
-- the partner's title instead of overwriting it on the next re-fetch.
-- `revision` is an optimistic-concurrency counter for partner writes.

ALTER TABLE articles ADD COLUMN IF NOT EXISTS content TEXT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS content_updated_at TIMESTAMPTZ;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS partner_updated_at TIMESTAMPTZ;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS revision INTEGER NOT NULL DEFAULT 1;

ALTER TABLE articles DROP CONSTRAINT IF EXISTS articles_summary_source_check;
ALTER TABLE articles
    ADD CONSTRAINT articles_summary_source_check
    CHECK (summary_source IN ('ai', 'editor', 'partner'));

CREATE INDEX IF NOT EXISTS ix_articles_updated_id ON articles (updated_at, id);
