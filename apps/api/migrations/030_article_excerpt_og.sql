-- The first fetched excerpt. Later excerpt writes change `excerpt` only.

ALTER TABLE articles ADD COLUMN IF NOT EXISTS excerpt_og TEXT;

UPDATE articles SET excerpt_og = excerpt WHERE excerpt_og IS NULL;
