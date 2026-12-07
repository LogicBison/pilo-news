-- A paywalled story can be kept as title-only.
-- `partial` stays on the public desk and is not offered for another summary.
-- `saved` means a summary was written. Null is an ordinary story.

ALTER TABLE articles ADD COLUMN IF NOT EXISTS coverage TEXT;

ALTER TABLE articles DROP CONSTRAINT IF EXISTS articles_coverage_check;
ALTER TABLE articles
    ADD CONSTRAINT articles_coverage_check
    CHECK (coverage IS NULL OR coverage IN ('partial', 'saved'));
