-- The first fetched headline. Later title writes change `title` only.

ALTER TABLE articles ADD COLUMN IF NOT EXISTS title_og TEXT;

UPDATE articles SET title_og = title WHERE title_og IS NULL;
