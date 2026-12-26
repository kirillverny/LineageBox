-- Scans of the backs of photos, attached by hand on a photo's page (back_scans.py), which turns the photo over to
-- show them. Each is a file in the data folder's backs/ (never on the photo share). Taking one away, or putting another
-- in its place, only hides it (removed_at) for a while, so Undo can bring it back; the worker deletes it for good later.
CREATE TABLE back_scan (
  id         INTEGER PRIMARY KEY,
  image_id   INTEGER NOT NULL REFERENCES image(id) ON DELETE CASCADE, -- the photo it is the back of
  file       TEXT NOT NULL UNIQUE,                                    -- in backs/, as it was sent: 'ab/ab12....tif'
  sha256     TEXT NOT NULL,                                           -- of the file; its preview is kept under it
  bytes      INTEGER NOT NULL,
  account_id INTEGER REFERENCES account(id) ON DELETE SET NULL,       -- who attached it; NULL without family accounts
  at         TEXT NOT NULL,
  removed_at TEXT                                                     -- taken away: hidden, its file kept a while
);
CREATE INDEX back_scan_image ON back_scan(image_id);

-- A photo that is the back of another by its file's name (Settings → Folders → Backs of prints: back_scans.pair): the
-- photo it is the back of, which turns over to it. Like a Live Photo's clip, it is shown only through that one.
ALTER TABLE image ADD COLUMN back_of INTEGER REFERENCES image(id) ON DELETE SET NULL;
CREATE INDEX image_back_of ON image(back_of) WHERE back_of IS NOT NULL;
