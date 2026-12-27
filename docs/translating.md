# Translating LineageBox

LineageBox is written in English, and comes with Japanese, Korean and Russian. Everything the pages and their
scripts say goes through one function, so a family that wants LineageBox in another language can add a translation
without changing the code, and send it back to be included for everyone.

This page is for translators. How to write new text so that it can be translated is in
[development](development.md#text-people-read), and how it works in [architecture](architecture.md#other-languages).

## What is translated

- **The pages**: every template in `lineagebox/web/templates/`, including the help panel (`lineagebox/web/help.py`).
- **The scripts' messages**: `app.js`, `map.js`, `journey.js` and `frame.js` in `lineagebox/web/static/` (Saved, That
  didn't work, the upload progress, the map's legend...).
- **Dates, numbers and sizes**: the order of a date, the names of the months and days, the thousands separator and
  decimal mark, and the units of sizes (MB, GB) are messages of their own, so a translation sets them too.
- **What the Python code says**: what a change did, or why it can't be made, life events, dates such as *about 1950* and *summer 1987*,
  and the family's words such as *niece* or *former sister-in-law* (`lineagebox/kin_words.py`).
- **Sentences the catalog keeps**: Recent changes, the activity list, what is wrong with a service, why a match was
  made. They are kept in English and said in the reader's language as a page shows them (`lineagebox/kept.py` lists
  them). `%(photos)s` and `%(faces)s` in them are already *3 photos*, *a face* in your language, and `%(date)s` a date.
- **Towns, regions and countries** that name where a photo was taken: [names of towns](#names-of-towns).

Not yet: what a file system, a web server or another program answers when something fails, `lineagebox`'s command line,
and these documents. Those stay in English in a translated LineageBox for now. The AI describes and tags photos in
English in every language.

Dates typed into a box are read in English in every language, and also in Russian, Japanese and Korean
(`lineagebox/date_words.py`). For another language, keep the example dates in a message (*summer 1987*) in English, or
add its words there first. A box shows a date in the viewer's words only where they are read back as the same date.
The words for what someone is to someone else are read in the viewer's language.

## The files

A language is a folder under `lineagebox/locale/`, named by its code (`de`, `fr`, `pt_BR`):

```
lineagebox/locale/
  pages.cfg, scripts.cfg            what pybabel reads, for each catalog
  de/LC_MESSAGES/
    lineagebox.po, lineagebox.mo        the pages, the help and the formats
    lineagebox-js.po, lineagebox-js.mo  the scripts' messages
  de/towns.tsv.gz                   what towns, regions and countries are called
```

The `.po` files are what you translate; the `.mo` files are compiled from them, and are what LineageBox reads. Both
are committed. The templates of the catalogs (`lineagebox.pot`, `lineagebox-js.pot`) are made again from the code
whenever you start or update a translation, and are not kept in the repository.

## Adding a language

You need a development copy ([development](development.md#setting-up)): `pip install -e ".[dev]"` brings
[Babel](https://babel.pocoo.org)'s `pybabel` (BSD-3-Clause), the tool these steps use. LineageBox itself doesn't need
it to run. Any `.po` editor works for the translating itself, such as [Poedit](https://poedit.net).

1. **Extract** the text, from the repository's top folder:

   ```sh
   pybabel extract -F lineagebox/locale/pages.cfg -k Problem -k Invalid -k TooBig -k Failed -k Conflict -k Changed \
       -k Away -k Stale -k TooLong -k NeedsMerge -k Refused:2 -k HTTPException:2 \
       -o lineagebox/locale/lineagebox.pot --no-wrap --sort-by-file .
   pybabel extract -F lineagebox/locale/scripts.cfg --no-default-keywords -k t -k tn:1,2 \
       -o lineagebox/locale/lineagebox-js.pot --no-wrap .
   ```

   (The `-k` ones are the errors a person is told of, which are written in plain English where they are raised.) It
   warns of f-strings: those stay in English, and any piece of one that ends up in the catalog (`few minutes.`) is
   left untranslated.

2. **Start** the language (here German, `de`):

   ```sh
   pybabel init -i lineagebox/locale/lineagebox.pot -d lineagebox/locale -D lineagebox -l de
   pybabel init -i lineagebox/locale/lineagebox-js.pot -d lineagebox/locale -D lineagebox-js -l de
   ```

3. **Translate** `de/LC_MESSAGES/lineagebox.po` and `lineagebox-js.po` (see [the rules](#the-rules) below).

4. **Compile** them:

   ```sh
   pybabel compile -d lineagebox/locale -D lineagebox --statistics
   pybabel compile -d lineagebox/locale -D lineagebox-js --statistics
   ```

5. **Try it**: restart LineageBox (`serve`, or the containers after building the image). With more than one language
   installed, the round button at the top has **Language**, which each account keeps for itself (without family
   accounts, each browser); until someone picks one there, each visitor gets the first language their browser asks for that LineageBox has, else `[web] language`
   ([configuration](configuration.md#web-and-network)), else English. A message left untranslated shows in English.

## Names of towns

Photos with GPS are named after the nearest town, from a list that comes with LineageBox. What its towns, regions and
countries are called in your language is not in the `.po` files: `lineagebox/locale/town_names.py` takes it from
GeoNames and Unicode CLDR. Download `cities5000.zip`, `admin1CodesASCII.txt` and `alternateNamesV2.zip` (200 MB) from
[GeoNames](https://download.geonames.org/export/dump/) into a folder, and run

```sh
python lineagebox/locale/town_names.py that-folder de
```

It writes `de/towns.tsv.gz`, which is committed with your `.po` and `.mo` files, and says how many names it found. A
place it has no name for shows as in English, and so does every place without this file. For a language not written in
Latin letters, add its letters to `LETTERS` in the script first, so that names in Latin letters are passed over. The
order of a town, its region and its country, and *near* and *60 km from*, are messages in `lineagebox.po`.

## Updating a translation

When the code changes, extract again (step 1), bring the new and changed text into your `.po` files, translate what
is marked new or *fuzzy*, and compile (step 4):

```sh
pybabel update -i lineagebox/locale/lineagebox.pot -d lineagebox/locale -D lineagebox --no-wrap
pybabel update -i lineagebox/locale/lineagebox-js.pot -d lineagebox/locale -D lineagebox-js --no-wrap
```

## The rules

- **The pages' text is HTML.** Keep the tags in a message (`<a href="%(href)s">`, `<b>`, `<kbd>`) and write
  `&amp;` for &, `&lt;` for <, as the English does. Quotes are fine as they are: LineageBox turns them into
  character references, so they can't break a page. (The scripts' messages, and the messages a page puts into a
  button's title or a box's placeholder, are plain text: write & and < as they are.)
- **Keep the placeholders**, in any order your language needs: `%(name)s` in the pages, `{name}` in the scripts and
  in labels such as `Move {n} to Removed`. `%%` is a % sign.
- **Plurals**: the `.po` file's `Plural-Forms` line (filled in by `pybabel init`) says how many forms your language
  has; each message with a number has one line for each. `{n}` or `%(num)s` is the number, already written your
  way.
- **Dates, numbers and sizes** have messages of their own, each with a *context* that says what it is:
  - `thousands separator in numbers, as in 12,345` (`,`) and `decimal mark in numbers, as in 3.5` (`.`);
  - `a date, as Jun 3, 2012`: `{month} {day}, {year}`, reordered as your language writes a date
    (`{day}. {month} {year}`); `a time of day, as 14:05`: `{hour:02}:{minute:02}`; `a date and its time of day`:
    `{date} {time}`;
  - the months (`month`: January..., `month, short`: Jan...) and days of the week (`weekday`, `weekday, short`);
  - `a size, as 74.8 GB` (`{number} {unit}`) and the units (`kilobytes`: KB...).
- **`the name of this language, in this language`**: write your language's own name (Deutsch, Français). It is how
  the Language menu lists it.
- **The family's words** (the contexts that start with `kinship`) are translated one by one and put together: *former
  {word}* and *sister-in-law*, *{whose}'s {word}* with *wife* and *brother*. A language with cases adds the form that
  goes in *{whose}* after a `|`: Russian has `жена|жены`, so *wife's brother* is *брат жены*, and `бывший {word}|бывшего
  {word}` for the phrases. The message whose context says `words people also type` is a list for your own language
  of the everyday words and what they stand for: `мама=мать, папа=отец`.
- **Short pieces.** Some sentences are in pieces around a number, a link or a choice: a card's count stands on its
  own, and *files are identical copies...* follows it. The `#:` lines above each message in the `.po` file name the
  template and line it comes from; open it to see a piece in its place.
- **Who it is for**: the family, most of them not technical. Plain words, as the English tries to be.

## Sending it back

Open a pull request with the `.po` and `.mo` files of your language
([contributing](../CONTRIBUTING.md#translations)). A translation is shared under the same license as LineageBox.
