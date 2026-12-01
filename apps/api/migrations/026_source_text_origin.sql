-- Where the temporary article text came from: the publisher's own feed entry
-- ('feed', no extra request needed) or a page download on request ('page').
ALTER TABLE articles ADD COLUMN IF NOT EXISTS source_text_origin TEXT;
ALTER TABLE articles DROP CONSTRAINT IF EXISTS articles_source_text_origin_check;
ALTER TABLE articles
    ADD CONSTRAINT articles_source_text_origin_check
    CHECK (source_text_origin IS NULL OR source_text_origin IN ('feed', 'page'));
