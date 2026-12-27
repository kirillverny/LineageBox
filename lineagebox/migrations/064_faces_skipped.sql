-- Name faces → Skip: the faces an account left for later, listed under Skipped until they are answered. grouped: the
-- clearest face of a group skipped as a whole (a group's own number changes as the worker groups faces again).
CREATE TABLE face_skipped (
  face_id    INTEGER NOT NULL,
  account_id INTEGER NOT NULL REFERENCES account(id) ON DELETE CASCADE,
  grouped    INTEGER NOT NULL DEFAULT 0,
  at         TEXT NOT NULL,
  PRIMARY KEY (face_id, account_id)
) WITHOUT ROWID;
