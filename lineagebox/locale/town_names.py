"""Makes locale/<language>/towns.tsv.gz: what the towns, regions and countries of data/towns.tsv.gz are called in a
language, for towns.py. A developer's tool, like the .cfg files beside it: LineageBox doesn't need it to run.

    python lineagebox/locale/town_names.py FOLDER ru ja ko

FOLDER holds GeoNames' cities5000.zip, admin1CodesASCII.txt and alternateNamesV2.zip, as downloaded from
https://download.geonames.org/export/dump/ (CC BY 4.0). Countries are named as Unicode's CLDR does, from Babel, which
the development install brings. Run it again when data/towns.tsv.gz changes: the names count its rows.
"""
import gzip
import io
import re
import sys
import zipfile
import zlib
from pathlib import Path

from babel import Locale

HERE = Path(__file__).resolve().parent
TOWNS = HERE.parent / "data" / "towns.tsv.gz"
# the letters a name in the language is written with: GeoNames has names in Latin letters under every language
LETTERS = {"ru": r"[а-яё]", "ja": r"[\u3040-\u30ff\u3400-\u9fff]", "ko": r"[\uac00-\ud7a3]"}
# letters no other language has: a name in them that GeoNames gives no language for is this one's
OWN_LETTERS = {"ja": r"[\u3040-\u30ff]", "ko": LETTERS["ko"]}
# what CLDR calls short names, which Babel leaves out
SHORTER = {("ru", "US"): "США", ("ja", "HK"): "香港", ("ja", "MO"): "マカオ"}


def rows_of(folder: Path, name: str):
    """The rows of one of GeoNames' files, zipped (name.zip holds name.txt) or not."""
    if (packed := folder / f"{name}.zip").exists():
        with zipfile.ZipFile(packed) as z, z.open(f"{name}.txt") as f:
            for line in io.TextIOWrapper(f, "utf-8"):
                yield line.rstrip("\n").split("\t")
    else:
        with open(folder / f"{name}.txt", encoding="utf-8") as f:
            for line in f:
                yield line.rstrip("\n").split("\t")


def names_in(folder: Path, langs: list[str], wanted: set[str], regions: set[str]) -> dict[str, dict[str, str]]:
    """{language: {GeoNames id: its name}}: the preferred one, else the one GeoNames has had the longest; none that is
    out of use or colloquial, or not in the language's own letters. A region by its whole name (Sakhalin Oblast, not
    Sakhalin), and a Japanese place by its characters rather than how they are read."""
    best: dict[str, dict[str, tuple]] = {lang: {} for lang in langs}
    for number, place, lang, name, preferred, short, colloquial, historic, _, until in rows_of(folder,
                                                                                              "alternateNamesV2"):
        if place not in wanted or (colloquial and not preferred) or historic or until:
            continue
        tagged = bool(lang)
        lang = lang or next((own for own, letters in OWN_LETTERS.items() if re.search(letters, name)), "")
        if lang not in best or not re.search(LETTERS.get(lang, r"\w"), name, re.I):
            continue
        name = " ".join(name.split())
        if place not in regions:  # what only tells it from others: Рид (Инкрайс), デルシティ/Del City
            name = re.split(r"\s*\(|, |/(?=[A-Za-z])", name)[0]
        if lang == "ru":  # GeoNames has Амурская Область beside Московская область
            name = re.sub(r"(?<= )(Область|Край|Район|Автономн|Округ)", lambda m: m[1].lower(), name)
        reading = lang == "ja" and not re.search(r"[^\u3040-\u309f]", name)
        rank = (not tagged, reading, bool(place in regions and short), not preferred, int(number))
        if place not in best[lang] or rank < best[lang][place][0]:
            best[lang][place] = (rank, name)
    return {lang: {place: name for place, (_, name) in found.items()} for lang, found in best.items()}


def main(folder: Path, langs: list[str]) -> None:
    listed = gzip.decompress(TOWNS.read_bytes())
    rows = [line.split("\t") for line in listed.decode("utf-8").splitlines() if not line.startswith("#")]
    countries = {r[1]: r[2] for r in rows if r[0] == "C" and len(r) == 3}
    regions = {r[1]: r[2] for r in rows if r[0] == "R" and len(r) == 3}
    towns = [r for r in rows if len(r) == 6]

    # the list has no ids: a town is GeoNames' of that name and country at that spot, or, under a new name since, the
    # one at that very spot
    named, there = {}, {}
    for r in rows_of(folder, "cities5000"):
        named.setdefault((r[1], r[8]), []).append((float(r[4]), float(r[5]), r[0]))
        there.setdefault((round(float(r[4]), 3), round(float(r[5]), 3), r[8]), r[0])
    ids = []
    for name, lat, lon, country, *_ in towns:
        far, found = min(((abs(a - float(lat)) + abs(b - float(lon)), i) for a, b, i in named.get((name, country), ())),
                         default=(1, None))
        ids.append(found if far < 0.01 else there.get((float(lat), float(lon), country)))
    print(f"{sum(i is None for i in ids):,} towns of the list aren't in cities5000 now")
    region_ids = {r[0]: r[3] for r in rows_of(folder, "admin1CodesASCII") if r[0] in regions}
    said = names_in(folder, langs, {i for i in ids if i} | set(region_ids.values()), set(region_ids.values()))

    for lang in langs:
        called, locale = said[lang], Locale.parse(lang)
        territories = {code: SHORTER.get((lang, code)) or name.partition("(")[0].strip()  # Гонконг (САР)
                       for code, name in locale.territories.items()}
        out = [f"# What the places of data/towns.tsv.gz are called in {locale.english_name}, "
               "from GeoNames (https://www.geonames.org/), CC BY 4.0",
               "# (countries: Unicode CLDR). L: the list whose rows are counted; C: a country's code and name; R: a "
               "region's; the rest: a town's row and name.",
               f"L\t{zlib.crc32(listed)}"]
        out += [f"C\t{code}\t{territories[code]}" for code in countries if code in territories]
        out += [f"R\t{code}\t{called[region_ids[code]]}" for code in regions if region_ids.get(code) in called]
        its = [f"{row}\t{called[i]}" for row, i in enumerate(ids) if i in called]
        path = HERE / lang / "towns.tsv.gz"
        path.write_bytes(gzip.compress(("\n".join(out + its) + "\n").encode("utf-8"), 9, mtime=0))
        print(f"{lang}: {len(its):,} of {len(towns):,} towns, {sum(o.startswith('R') for o in out):,} of "
              f"{len(regions):,} regions, {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), sys.argv[2:])
