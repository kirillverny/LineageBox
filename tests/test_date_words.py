"""Dates typed in Russian, Japanese and Korean (date_words.py) are read as the same dates in English are, in the tree
and for photos, and what the pages say of a date in those languages can be typed back."""
import pytest

from lineagebox import dates, date_words, errors, events, i18n


@pytest.mark.parametrize("typed, english", [
    ("около 1932", "about 1932"), ("ок. 1932 г.", "about 1932"), ("1932 год", "1932"),
    ("14 августа 1987", "1987-08-14"), ("14.08.1987", "1987-08-14"), ("август 1987", "August 1987"),
    ("в августе 1987 года", "August 1987"), ("до 1960", "before 1960"), ("после 1960", "after 1960"),
    ("между 1950 и 1955", "between 1950 and 1955"), ("3 июня 1931", "June 3, 1931"),
    ("1932年ごろ", "about 1932"), ("1987年8月14日", "1987-08-14"), ("1987年8月", "August 1987"),
    ("1960年以前", "before 1960"), ("1950年から1955年の間", "between 1950 and 1955"),
    ("1932년경", "about 1932"), ("1987년 8월 14일", "1987-08-14"), ("1987년 8월", "August 1987"),
    ("1960년 이전", "before 1960"), ("1950년에서 1955년 사이", "between 1950 and 1955"),
])
def test_a_life_events_date(typed, english):
    assert events.parse_date(typed) == events.parse_date(english)


@pytest.mark.parametrize("typed, english", [
    ("лето 1996", "summer 1996"), ("летом 1996", "summer 1996"), ("1930-е", "the 1930s"),
    ("30 мая 1996", "May 30, 1996"),
    ("между летом 1987 и летом 1988", "between summer 1987 and summer 1988"), ("около 1987", "about 1987"),
    ("1996年夏", "summer 1996"), ("1930年代", "the 1930s"), ("1987年クリスマス", "Christmas 1987"),
    ("クリスマス1987", "Christmas 1987"),
    ("1996년 여름", "summer 1996"), ("1930년대", "the 1930s"), ("1987년 크리스마스", "Christmas 1987"),
])
def test_a_photos_date(typed, english):
    said, meant = dates.photo_date(typed), dates.photo_date(english)
    assert (said.first, said.last) == (meant.first, meant.last)


@pytest.mark.parametrize("lang", ["ru", "ja", "ko"])
@pytest.mark.parametrize("english", ["1987-08-14", "August 1987", "1987", "about 1932", "before 1960", "after 1960",
                                     "between 1950 and 1955"])
def test_a_date_as_the_pages_say_it_can_be_typed_back(lang, english):
    kept = events.parse_date(english)
    with i18n.speaking(lang):
        assert events.parse_date(events.say_date(kept.gedcom)).gedcom == kept.gedcom
        assert events.box_date(kept.gedcom) == events.say_date(kept.gedcom)


@pytest.mark.parametrize("lang, day, summer", [("en", "Jul 15, 1991", "summer 1987"),
                                               ("ru", "15 июл. 1991", "лето 1987"),
                                               ("ja", "1991年7月15日", "1987年の夏"), ("ko", "1991년 7월 15일", "1987년 여름")])
def test_a_date_box_holds_the_viewers_words_where_they_can_be_read_back(lang, day, summer):
    with i18n.speaking(lang):
        assert dates.box_date("Jul 15, 1991") == day and dates.photo_date(day).text == "Jul 15, 1991"
        assert dates.box_date("summer 1987") == summer and dates.photo_date(summer).text == "summer 1987"
        # "Рождество" is another day in Russian, and nobody types an Easter in Japanese: these stay as they are kept
        assert dates.box_date("Easter 1987") == "Easter 1987"
        assert events.parse_date(events.box_date("FROM 1950 TO 1955")).gedcom == "FROM 1950 TO 1955"
        assert dates.box_date("") == dates.box_date(None) == events.box_date(None) == ""


def test_english_and_what_it_cannot_read_are_left_alone():
    for text in ("summer 1987", "5/6/1990", "ABT 1932", "когда-то давно", "昔", ""):
        assert date_words.english(text) == text
    with pytest.raises(errors.Problem):
        events.parse_date("когда-то давно")
