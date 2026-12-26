"""Dates typed in Russian, Japanese or Korean ("около 1932", "лето 1996", "1932年ごろ", "1930년대"), put in the English
words that events.parse_date and dates.photo_date read. Both ask english() first, so every date box takes them, and so
does a table brought in (word_table.py). What the pages say of a date in these languages (events.say_date,
dates.say_date) can be typed back. A text it can't make out is left as it is, for those two to say so."""
import re
import unicodedata

from lineagebox import i18n

_MONTHS = ("янв(?:ар[ьяе])?", "фев(?:р(?:ал[ьяе])?)?", "мар(?:т[ае]?)?", "апр(?:ел[ьяе])?", "ма[йяе]", "июн[ьяе]?",
           "июл[ьяе]?", "авг(?:уст[ае]?)?", "сен(?:т(?:ябр[ьяе])?)?", "окт(?:ябр[ьяе])?", "ноя(?:б(?:р[ьяе])?)?",
           "дек(?:абр[ьяе])?")
_SEASONS = {"winter": "зим(?:а|ы|ой|у)|冬|겨울", "spring": "весн(?:а|ы|ой|у)|春|봄", "summer": "лет(?:о|а|ом)|夏|여름",
            "fall": "осен(?:ь|и|ью)|秋|가을"}
# Not Christmas and Easter in Russian: the Orthodox ones fall on other days than those dates.py knows
_HOLIDAYS = {"christmas eve": "クリスマス・?イブ|크리스마스 ?이브", "christmas": "クリスマス|크리스마스|성탄절",
             "new year's eve": "канун нового года|大みそか|大晦日|마지막 날 밤", "new year's day": "новый год|元日|새해 첫날"}
# What goes around a date, or two: each {} is read by itself
_AROUND = [(re.compile(pattern), said) for pattern, said in (
    (r"(?:между|в промежутке:?|в период:?) (.+?) (?:и|до|по|[—–-]) (.+)", "between {} and {}"),
    (r"(?:с|со|от) (.+?) (?:по|до) (.+)", "from {} to {}"),
    (r"(.+?)(?:から| ?~) ?(.+?) ?の?間", "between {} and {}"),
    (r"(.+?)から ?(.+?)まで", "from {} to {}"),
    (r"(.+?)(?:부터|에서| ?~) ?(.+?) ?사이", "between {} and {}"),
    (r"(.+?)부터 ?(.+?)까지", "from {} to {}"),
    (r"(.+?)(?: ?[—–~] ?| - )(.+)", "between {} and {}"),
    (r"(.+?) или (.+)", "{} or {}"),
    (r"(?:около|ок\.?|примерно|приблизительно|прибл\.?|где-то) ?(.+)|(?:約|약|대략) ?(.+)", "about {}"),
    (r"(?:до|раньше|ранее):? (.+)|(.+?)(?:より前|以前)|(.+?) ?이전", "before {}"),
    (r"(?:после|позже|позднее):? (.+)|(.+?)(?:より後|以降|以後)|(.+?) ?이후", "after {}"),
    (r"по оценке:? (.+)|(.+?) ?\(推定\)|(.+?) ?추정", "estimated {}"),
    (r"по расчету:? (.+)|(.+?) ?\(計算による\)|(.+?) ?\(계산한 날짜\)", "calculated {}"),
    (r"(?:начало:|с|со|начиная с) (.+)|(.+?)から|(.+?)부터", "from {}"),
    (r"(?:конец:|по) (.+)|(.+?)まで|(.+?)까지", "to {}"),
    (r"(?:начал[оае]|нач\.?) (.+)|(.+?)の?(?:初め|始め|はじめ|初頭)|(.+?) ?(?:초|초반)", "early {}"),
    (r"(?:середин[аеы]|сер\.?) (.+)|(.+?)の?(?:半ば|中頃|中ごろ)|(.+?) ?중반", "mid {}"),
    (r"(?:кон(?:ец|це|ца)|кон\.?) (.+)|(.+?)の?(?:終わり|おわり|末)|(.+?) ?(?:말|후반)", "late {}"),
    (r"(.+?) ?(?:ごろ|ころ|頃)|(.+?) ?(?:경|쯤|무렵)", "about {}"),
    (r"(?:в|во|на) (.+)", "{}"),
)]

# Letters of these languages, digits as wide as theirs, or a dot (14.08.1987): any other text is English, left alone
_THEIRS = re.compile("[а-яё\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7a3\uff10-\uff19.]", re.IGNORECASE)


def english(text: str) -> str:
    """The date in English words, or the text as it is when it is English already, or can't be made out."""
    if not _THEIRS.search(text):
        return text
    said = unicodedata.normalize("NFKC", text).lower().replace("ё", "е").replace("〜", "~").replace(",", " ")
    said = re.sub(r"(?<=\d) ?(?:гг?\b\.?|год(?:а|у|ы|ов|ах)?\b)", "", " ".join(said.split()))  # "1932 г.", "1932 года"
    return _read(said.strip()) or text


def _read(t: str) -> str | None:
    if m := re.fullmatch(r"(\d{4})\. ?(\d{1,2})\. ?(\d{1,2})\.?", t):  # 1987.8.14, as Japanese and Korean write it
        return _day(m[1], m[2], m[3])
    # 14.08.1987: the day is first in Russian, whatever Settings say of 5/6/1990, and where nothing else can be meant
    if (m := re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", t)) and (i18n.language() == "ru" or int(m[1]) > 12):
        return _day(m[3], m[2], m[1])
    if t.isascii():
        return t
    for pattern, said in _AROUND:
        if m := pattern.fullmatch(t):
            parts = [_read(part) for part in m.groups() if part]
            if all(parts):
                return said.format(*parts)
    return _one(t)


def _one(t: str) -> str | None:
    """A day, a month, a season, a holiday, a year or a decade."""
    if m := re.fullmatch(r"(?:(\d{1,2})(?:-?го)? )?([а-я]+)\.? (\d{4})", t):
        for n, month in enumerate(_MONTHS, 1):
            if re.fullmatch(month, m[2]):
                return _day(m[3], n, m[1])
    if m := re.fullmatch(r"(\d{4}) ?[年년](?: ?(\d{1,2}) ?[月월](?: ?(\d{1,2}) ?[日일])?)?", t):
        return _day(*m.groups())
    if m := re.fullmatch(r"(\d{3}0)(?:-?(?:е|х|ые|ых)(?: (?:гг?\.?|год(?:ы|ов|ах)))?| ?年代| ?년대)", t):
        return f"{m[1]}s"
    for name, words in (*_HOLIDAYS.items(), *_SEASONS.items()):
        if m := re.fullmatch(rf"(?:{words})(?: ?(\d{{4}}))?|(\d{{4}}) ?[年년] ?の?(?:{words})", t):
            return f"{name} {m[1] or m[2] or ''}".strip()  # with no year: "лето или осень 1987"
    return None


def _day(year, month=None, day=None) -> str:
    return "-".join([str(year), *(f"{int(n):02d}" for n in (month, day) if n)])
