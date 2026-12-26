"""The family's words in the viewer's language. family.py works out what people are to each other in English ("former
sister-in-law", "wife's great-aunt"), and search, the add-a-relative form and the family's rules read those words, so
they stay English there and are translated only where they are shown (say(), the templates' `kinship` filter) and read
back where they are typed (entered()). In English both give back what they are given.

A label is translated from its parts: the words of _words() whole, and what goes around them (former, foster, step-,
"'s") by a phrase of its own, one for a man, a woman and either, for the languages whose adjectives agree. A language
with cases adds the form that goes in "wife's brother" after a |, in the words and in the phrases: "жена|жены"."""
import functools
import re

from lineagebox import family, i18n
from lineagebox.i18n import npgettext, pgettext

_MAN = re.compile(r"(?:father|brother|son|husband|boyfriend|nephew|uncle)(?:-in-law)?$")
_WOMAN = re.compile(r"(?:mother|sister|daughter|wife|girlfriend|niece|aunt)(?:-in-law)?$")
_AROUND = ("former ", "adoptive ", "adopted ", "birth ", "foster ", "ex-", "step-")  # as family.py puts them


@functools.cache
def _words(lang: str) -> dict[str, str]:
    """The words translated whole, and the Family page's headings: English -> as lang's catalog has it, with its |."""
    with i18n.speaking(lang):
        return {
            "you": pgettext("kinship", "you"),
            "father": pgettext("kinship", "father"), "mother": pgettext("kinship", "mother"),
            "parent": pgettext("kinship", "parent"),
            "son": pgettext("kinship", "son"), "daughter": pgettext("kinship", "daughter"),
            "child": pgettext("kinship", "child"),
            "brother": pgettext("kinship", "brother"), "sister": pgettext("kinship", "sister"),
            "sibling": pgettext("kinship", "sibling"),
            "husband": pgettext("kinship", "husband"), "wife": pgettext("kinship", "wife"),
            "spouse": pgettext("kinship", "spouse"),
            "partner": pgettext("kinship", "partner"), "boyfriend": pgettext("kinship", "boyfriend"),
            "girlfriend": pgettext("kinship", "girlfriend"),
            "grandfather": pgettext("kinship", "grandfather"), "grandmother": pgettext("kinship", "grandmother"),
            "grandparent": pgettext("kinship", "grandparent"),
            "great-grandfather": pgettext("kinship", "great-grandfather"),
            "great-grandmother": pgettext("kinship", "great-grandmother"),
            "great-grandparent": pgettext("kinship", "great-grandparent"),
            "great-great-grandfather": pgettext("kinship", "great-great-grandfather"),
            "great-great-grandmother": pgettext("kinship", "great-great-grandmother"),
            "great-great-grandparent": pgettext("kinship", "great-great-grandparent"),
            "grandson": pgettext("kinship", "grandson"), "granddaughter": pgettext("kinship", "granddaughter"),
            "grandchild": pgettext("kinship", "grandchild"),
            "great-grandson": pgettext("kinship", "great-grandson"),
            "great-granddaughter": pgettext("kinship", "great-granddaughter"),
            "great-grandchild": pgettext("kinship", "great-grandchild"),
            "great-great-grandson": pgettext("kinship", "great-great-grandson"),
            "great-great-granddaughter": pgettext("kinship", "great-great-granddaughter"),
            "great-great-grandchild": pgettext("kinship", "great-great-grandchild"),
            "uncle": pgettext("kinship", "uncle"), "aunt": pgettext("kinship", "aunt"),
            "aunt or uncle": pgettext("kinship", "aunt or uncle"),
            "great-uncle": pgettext("kinship", "great-uncle"), "great-aunt": pgettext("kinship", "great-aunt"),
            "great-aunt or uncle": pgettext("kinship", "great-aunt or uncle"),
            "nephew": pgettext("kinship", "nephew"), "niece": pgettext("kinship", "niece"),
            "niece or nephew": pgettext("kinship", "niece or nephew"),
            "great-nephew": pgettext("kinship", "great-nephew"), "great-niece": pgettext("kinship", "great-niece"),
            "great-niece or nephew": pgettext("kinship", "great-niece or nephew"),
            "cousin": pgettext("kinship", "cousin"), "second cousin": pgettext("kinship", "second cousin"),
            "third cousin": pgettext("kinship", "third cousin"),
            "half-brother": pgettext("kinship", "half-brother"), "half-sister": pgettext("kinship", "half-sister"),
            "half-sibling": pgettext("kinship", "half-sibling"),
            "stepfather": pgettext("kinship", "stepfather"), "stepmother": pgettext("kinship", "stepmother"),
            "stepparent": pgettext("kinship", "stepparent"),
            "stepson": pgettext("kinship", "stepson"), "stepdaughter": pgettext("kinship", "stepdaughter"),
            "stepchild": pgettext("kinship", "stepchild"),
            "stepbrother": pgettext("kinship", "stepbrother"), "stepsister": pgettext("kinship", "stepsister"),
            "stepsibling": pgettext("kinship", "stepsibling"),
            "father-in-law": pgettext("kinship", "father-in-law"),
            "mother-in-law": pgettext("kinship", "mother-in-law"),
            "parent-in-law": pgettext("kinship", "parent-in-law"),
            "son-in-law": pgettext("kinship", "son-in-law"), "daughter-in-law": pgettext("kinship", "daughter-in-law"),
            "child-in-law": pgettext("kinship", "child-in-law"),
            "brother-in-law": pgettext("kinship", "brother-in-law"),
            "sister-in-law": pgettext("kinship", "sister-in-law"),
            "sibling-in-law": pgettext("kinship", "sibling-in-law"),
            "grandfather-in-law": pgettext("kinship", "grandfather-in-law"),
            "grandmother-in-law": pgettext("kinship", "grandmother-in-law"),
            "grandparent-in-law": pgettext("kinship", "grandparent-in-law"),
            "grandson-in-law": pgettext("kinship", "grandson-in-law"),
            "granddaughter-in-law": pgettext("kinship", "granddaughter-in-law"),
            "grandchild-in-law": pgettext("kinship", "grandchild-in-law"),
            "nephew-in-law": pgettext("kinship", "nephew-in-law"), "niece-in-law": pgettext("kinship", "niece-in-law"),
            "niece- or nephew-in-law": pgettext("kinship", "niece- or nephew-in-law"),
            "cousin-in-law": pgettext("kinship", "cousin-in-law"),
            "friend": pgettext("kinship", "friend"), "best friend": pgettext("kinship", "best friend"),
            "family friend": pgettext("kinship", "family friend"),
            "coworker": pgettext("kinship", "coworker"), "neighbor": pgettext("kinship", "neighbor"),
            "classmate": pgettext("kinship", "classmate"),
            "teammate": pgettext("kinship", "teammate"), "teacher": pgettext("kinship", "teacher"),
            "coach": pgettext("kinship", "coach"),
            "babysitter": pgettext("kinship", "babysitter"), "pet": pgettext("kinship", "pet"),
            "parents": pgettext("kinship", "parents"), "siblings": pgettext("kinship", "siblings"),
            "children": pgettext("kinship", "children"),
            "grandparents": pgettext("kinship", "grandparents"), "grandchildren": pgettext("kinship", "grandchildren"),
            "cousins": pgettext("kinship", "cousins"),
            "great-grandparents": pgettext("kinship", "great-grandparents"),
            "great-grandchildren": pgettext("kinship", "great-grandchildren"),
            "aunts and uncles": pgettext("kinship", "aunts and uncles"),
            "nieces and nephews": pgettext("kinship", "nieces and nephews"),
            "in-laws": pgettext("kinship", "in-laws"), "step-family": pgettext("kinship", "step-family"),
            "former family": pgettext("kinship", "former family"),
            "family": pgettext("kinship", "family"), "relatives": pgettext("kinship", "relatives"),
            "extended family": pgettext("kinship", "extended family"),
        }


def _around(before: str, word: str) -> str:
    """The phrase that puts former, foster, step- and the like before a word."""
    if _MAN.search(word):
        return {"former ": pgettext("kinship, a man", "former {word}"),
                "adoptive ": pgettext("kinship, a man", "adoptive {word}"),
                "adopted ": pgettext("kinship, a man", "adopted {word}"),
                "birth ": pgettext("kinship, a man", "birth {word}"),
                "foster ": pgettext("kinship, a man", "foster {word}"),
                "ex-": pgettext("kinship, a man", "ex-{word}"),
                "step-": pgettext("kinship, a man", "step-{word}")}[before]
    if _WOMAN.search(word) and " or " not in word:
        return {"former ": pgettext("kinship, a woman", "former {word}"),
                "adoptive ": pgettext("kinship, a woman", "adoptive {word}"),
                "adopted ": pgettext("kinship, a woman", "adopted {word}"),
                "birth ": pgettext("kinship, a woman", "birth {word}"),
                "foster ": pgettext("kinship, a woman", "foster {word}"),
                "ex-": pgettext("kinship, a woman", "ex-{word}"),
                "step-": pgettext("kinship, a woman", "step-{word}")}[before]
    return {"former ": pgettext("kinship, a man or a woman", "former {word}"),
            "adoptive ": pgettext("kinship, a man or a woman", "adoptive {word}"),
            "adopted ": pgettext("kinship, a man or a woman", "adopted {word}"),
            "birth ": pgettext("kinship, a man or a woman", "birth {word}"),
            "foster ": pgettext("kinship, a man or a woman", "foster {word}"),
            "ex-": pgettext("kinship, a man or a woman", "ex-{word}"),
            "step-": pgettext("kinship, a man or a woman", "step-{word}")}[before]


def _form(said: str, of: bool) -> str:
    """The part of a translation to use: what comes after its | in "wife's brother", where the language has one."""
    plain, _, whose = said.partition("|")
    return whose if of and whose else plain


@functools.cache
def _one_of(lang: str) -> dict[str, str]:
    """'pets' -> 'pet': the plurals family.py makes, for languages whose catalog has only the word for one."""
    return {family.plural(word): word for word in _words(lang)}


def _say(label: str, of: bool = False) -> str | None:
    """A label in the viewer's language, or None for a word of the family's own (someone typed it)."""
    words = _words(i18n.language())
    if (said := words.get(label) or words.get(_one_of(i18n.language()).get(label, ""))) is not None:
        return _form(said, of)
    whose, cut, word = label.rpartition("'s ")
    if cut:
        parts = {"whose": _say(whose, True), "word": _say(word, of)}
        phrase = pgettext("kinship, as wife's brother", "{whose}'s {word}")
    elif label.endswith(" of"):
        parts, phrase = {"word": _say(label[:-3])}, pgettext("kinship, a heading, as Friend of: Tom", "{word} of")
    elif before := next((b for b in _AROUND if label.startswith(b)), ""):
        word = label.removeprefix(before)
        parts, phrase = {"word": _say(word, of)}, _around(before, word)
    elif m := re.fullmatch(r"(.*\bcousins?) (once|twice|(\d+) times) removed", label):
        n = {"once": 1, "twice": 2}.get(m[2]) or int(m[3])
        parts = {"word": _say(m[1], of), "n": str(n)}
        phrase = npgettext("kinship", "{word} once removed", "{word} {n} times removed", n)
    elif m := re.fullmatch(r"(\w+) cousins?", label):
        parts, phrase = {"n": re.sub(r"\D", "", m[1]) or {"fourth": "4", "fifth": "5"}.get(m[1])}, pgettext(
            "kinship, from the fourth on", "{n}th cousin")
    elif m := re.fullmatch(r"(?:(\d+)× )?((?:great-)+)(.+)", label):
        n = int(m[1] or 0) or len(m[2]) // len("great-")
        parts = {"word": _say(m[3], of), "n": str(n)}
        phrase = npgettext("kinship", "great-{word}", "{n}× great-{word}", n)
    else:
        return None
    return _form(phrase, of).format(**parts) if all(parts.values()) else None


def say(label: str | None) -> str:
    """What someone is to someone else (family.Kin.label), a heading of the Family page or a kind of relationship, in
    the viewer's language; a capital stays one. A word of the family's own stays as they wrote it."""
    if not label or i18n.language() == i18n.ENGLISH or (said := _say(label[0].lower() + label[1:])) is None:
        return label or ""
    return said[0].upper() + said[1:] if label[0].isupper() else said


def entered(word: str) -> str:
    """The English for what someone is, typed or picked in the viewer's language ("мама" -> "mother"), for
    family.link; any other word as it is."""
    if i18n.language() == i18n.ENGLISH:
        return word
    typed = " ".join(word.lower().split())
    others = pgettext("kinship, words people also type, each = a word translated above, with commas between",
                      "mom=mother, dad=father")
    also = dict(pair.split("=", 1) for pair in re.split(r"\s*,\s*", others.strip()) if "=" in pair)
    typed = also.get(typed, typed)
    known = (*family.FAMILY_WORDS, *family.OTHER_WORDS, *_words(i18n.language()))
    return next((w for w in known if say(w) == typed), word)
