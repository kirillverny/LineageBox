-- The language someone picked under the round button → Language (i18n.py, web/routes/language.py), so that they have it
-- in every browser they sign in with. NULL: none picked, their browser's own languages decide.
ALTER TABLE account ADD COLUMN language TEXT;
