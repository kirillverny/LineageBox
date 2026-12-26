-- Two more of the family's words in other languages (wording.py): what a place on the map is called, and an album's own
-- caption for one of its photos. A place is known by its name as written, so that "Дача" said in English once is said
-- for every photo put there; an album's caption by the album and the photo, and it goes when the photo leaves the
-- album. The CHECK can't be changed in place: the table is made again as it was (061), its ids going on from the last
-- one given.
CREATE TABLE wording_new (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  lang       TEXT NOT NULL,   -- as the installed languages are named (i18n.installed): 'ru', 'ja'
  field      TEXT NOT NULL,   -- which of its words: name, text, about, title, summary, caption
  text       TEXT NOT NULL,
  person_id  INTEGER REFERENCES person(id) ON DELETE CASCADE,
  comment_id INTEGER REFERENCES comment(id) ON DELETE CASCADE,      -- a photo's caption
  tag_id     INTEGER REFERENCES tag(id) ON DELETE CASCADE,
  album_id   INTEGER REFERENCES album(id) ON DELETE CASCADE,
  paper_id   INTEGER REFERENCES document(image_id) ON DELETE CASCADE,
  account_id INTEGER REFERENCES account(id) ON DELETE SET NULL,     -- who wrote it
  at         TEXT NOT NULL,
  image_id   INTEGER,         -- with album_id: the album's caption for this photo
  place_name TEXT,            -- image_place.name, folder_place.name
  FOREIGN KEY (album_id, image_id) REFERENCES album_photo(album_id, image_id) ON DELETE CASCADE,
  CHECK ((person_id IS NOT NULL) + (comment_id IS NOT NULL) + (tag_id IS NOT NULL) + (album_id IS NOT NULL)
         + (paper_id IS NOT NULL) + (place_name IS NOT NULL) = 1),
  CHECK (image_id IS NULL OR album_id IS NOT NULL)
);
INSERT INTO wording_new(id, lang, field, text, person_id, comment_id, tag_id, album_id, paper_id, account_id, at)
  SELECT id, lang, field, text, person_id, comment_id, tag_id, album_id, paper_id, account_id, at FROM wording;
DELETE FROM sqlite_sequence WHERE name = 'wording_new';
INSERT INTO sqlite_sequence(name, seq) SELECT 'wording_new', seq FROM sqlite_sequence WHERE name = 'wording';
DROP TABLE wording;
ALTER TABLE wording_new RENAME TO wording;
CREATE UNIQUE INDEX wording_person ON wording(person_id, lang, field) WHERE person_id IS NOT NULL;
CREATE UNIQUE INDEX wording_comment ON wording(comment_id, lang, field) WHERE comment_id IS NOT NULL;
CREATE UNIQUE INDEX wording_tag ON wording(tag_id, lang, field) WHERE tag_id IS NOT NULL;
CREATE UNIQUE INDEX wording_album ON wording(album_id, lang, field) WHERE album_id IS NOT NULL AND image_id IS NULL;
CREATE UNIQUE INDEX wording_album_photo ON wording(album_id, image_id, lang, field) WHERE image_id IS NOT NULL;
CREATE UNIQUE INDEX wording_paper ON wording(paper_id, lang, field) WHERE paper_id IS NOT NULL;
CREATE UNIQUE INDEX wording_place ON wording(place_name, lang, field) WHERE place_name IS NOT NULL;
CREATE INDEX wording_account ON wording(account_id);
