-- The family's own words in other languages (wording.py): a person's name, a photo's caption, a tag, an album's name
-- and words, a document's title and summary. What was written stays where it is; each row says one of those in one
-- language, for whoever uses the site in it. Exactly one of the five says what of, and its words go with it. An id is
-- never given again (as 056): the changes kept for Undo know a row by it.
CREATE TABLE wording (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  lang       TEXT NOT NULL,   -- as the installed languages are named (i18n.installed): 'ru', 'ja'
  field      TEXT NOT NULL,   -- which of its words: name, text, about, title, summary
  text       TEXT NOT NULL,
  person_id  INTEGER REFERENCES person(id) ON DELETE CASCADE,
  comment_id INTEGER REFERENCES comment(id) ON DELETE CASCADE,      -- a photo's caption
  tag_id     INTEGER REFERENCES tag(id) ON DELETE CASCADE,
  album_id   INTEGER REFERENCES album(id) ON DELETE CASCADE,
  paper_id   INTEGER REFERENCES document(image_id) ON DELETE CASCADE,
  account_id INTEGER REFERENCES account(id) ON DELETE SET NULL,     -- who wrote it
  at         TEXT NOT NULL,
  CHECK ((person_id IS NOT NULL) + (comment_id IS NOT NULL) + (tag_id IS NOT NULL) + (album_id IS NOT NULL)
         + (paper_id IS NOT NULL) = 1)
);
CREATE UNIQUE INDEX wording_person ON wording(person_id, lang, field) WHERE person_id IS NOT NULL;
CREATE UNIQUE INDEX wording_comment ON wording(comment_id, lang, field) WHERE comment_id IS NOT NULL;
CREATE UNIQUE INDEX wording_tag ON wording(tag_id, lang, field) WHERE tag_id IS NOT NULL;
CREATE UNIQUE INDEX wording_album ON wording(album_id, lang, field) WHERE album_id IS NOT NULL;
CREATE UNIQUE INDEX wording_paper ON wording(paper_id, lang, field) WHERE paper_id IS NOT NULL;
CREATE INDEX wording_account ON wording(account_id);
