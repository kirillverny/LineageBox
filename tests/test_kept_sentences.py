"""Sentences kept in English, said in the viewer's language (kept.py): every change, activity line and problem the code
writes down is one of those it knows, and what goes in their places is said in that language too."""
import ast
import collections
import itertools
import re
from pathlib import Path

import pytest

from lineagebox import cleanup, events, i18n, kept, private

CODE = Path(kept.__file__).parent
# what writes a sentence down, and which of its arguments is the sentence
WRITES = {"tracking": 3, "_track": 2, "hiding": 2, "_exception": 2, "log": 1, "note_problem": 2, "set_problem": 2}
HOLE = object()  # a value only known when it runs
VALUES = ("7", "Xx Yy", "a photo", "3 photos", "2.5", "1950", "June 2, 1930", "aunt or uncle", "married",
          "started", "start")


def _said_as(node, scope: dict, true: dict) -> list[tuple]:
    """Every sentence an expression can be, as its texts and HOLEs. scope: what is assigned to each name around it.
    true: which conditions hold, so that two that ask the same go the same way."""
    if isinstance(node, ast.Constant):
        return [(str(node.value),)] if node.value is not None else []
    if isinstance(node, ast.JoinedStr):
        return [sum(some, ()) for some in itertools.product(*(_said_as(v, scope, true) for v in node.values))]
    if isinstance(node, ast.FormattedValue):
        return _said_as(node.value, scope, true)
    if isinstance(node, ast.IfExp):
        return _said_as(node.body if true[ast.unparse(node.test)] else node.orelse, scope, true)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return [a + b for a in _said_as(node.left, scope, true) for b in _said_as(node.right, scope, true)]
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):  # cut to fit
        return _said_as(node.value, scope, true)
    words = node.value if isinstance(node, ast.Subscript) else getattr(getattr(node, "func", None), "value", None)
    if isinstance(words, ast.Dict):  # {"done": "moved", ...}[state], or .get(state, state)
        return [said for value in words.values for said in _said_as(value, scope, true)]
    if isinstance(node, ast.Name) and scope.get(node.id):
        others = {name: values for name, values in scope.items() if name != node.id}
        return [said for value in scope[node.id] for said in _said_as(value, others, true)]
    return [(HOLE,)]


def _assigned(function) -> dict:
    """name -> what the function assigns to it, None left out."""
    scope = {}
    for node in ast.walk(function):
        if isinstance(node, ast.Assign):
            target, value = node.targets[0], node.value
            pairs = zip(target.elts, value.elts) if isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple) \
                else [(target, value)]
            for name, given in pairs:
                if isinstance(name, ast.Name) and not (isinstance(given, ast.Constant) and given.value is None):
                    scope.setdefault(name.id, []).append(given)
    return scope


def _written() -> list[tuple[str, tuple]]:
    """Where in the code each sentence is written down, and the sentence."""
    found = []
    for file in sorted(CODE.rglob("*.py")):
        for function in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if not isinstance(function, ast.FunctionDef):
                continue
            scope = _assigned(function)
            for call in ast.walk(function):
                name = getattr(getattr(call, "func", None), "attr", getattr(getattr(call, "func", None), "id", ""))
                if not isinstance(call, ast.Call) or name not in WRITES or len(call.args) <= WRITES[name]:
                    continue
                sentence = call.args[WRITES[name]]
                named = {n.id for n in ast.walk(sentence) if isinstance(n, ast.Name)}
                asked = sorted({ast.unparse(n.test)
                                for part in (sentence, *(v for k in named for v in scope.get(k, [])))
                                for n in ast.walk(part) if isinstance(n, ast.IfExp)})
                for holds in itertools.product((True, False), repeat=len(asked)):
                    for said in _said_as(sentence, scope, collections.defaultdict(bool, zip(asked, holds))):
                        if any(part is not HOLE and part.strip(" :.;,") for part in said):
                            found.append((f"{file.relative_to(CODE)}:{call.lineno}", said))
    return found


def _known(said: tuple) -> bool:
    """Whether kept.say knows a sentence, with something in its places: none of its own words is left in English."""
    own = set(re.findall(r"\b[a-z]{3,}\b", " ".join(part for part in said if part is not HOLE).replace("ourplace.here", "")))
    holes = sum(part is HOLE for part in said)
    for values in itertools.islice(itertools.product(VALUES, repeat=holes), 3000):
        values = iter(values)
        text = "".join(next(values) if part is HOLE else part for part in said)
        now = kept.say(text)
        if now != text and not own & set(re.findall(r"\b[a-z]{3,}\b", now)):
            return True
    return False


def test_every_sentence_the_code_keeps_is_known():
    with i18n.speaking("ru"):
        unknown = {(where, "".join("…" if part is HOLE else part for part in said))
                   for where, said in _written() if not _known(said)}
    assert not unknown, "add these to kept.py, and translate them: " + "\n".join(map(str, sorted(unknown)))


def test_what_cleanup_says_a_photo_was_found_by_is_known():
    """The words it looks for in a description, and why it ticks or lists a photo, shown on the photo."""
    looked_for = {word for words in (*private.PHRASES.values(), *cleanup.REFERENCE.values()) for word in words}
    assert looked_for <= set(kept.WORDS), "add these to kept.WORDS, and translate them"
    reasons = [*(why for _, why, _, _ in private.READ), *(label.lower() for label in cleanup.REFERENCE_LABELS.values()),
               *(private.paper_private(kind, None, None)[1] for kind in private.PAPER_KINDS)]
    with i18n.speaking("ru"):
        assert not [why for why in reasons if not _known((why,))]


@pytest.mark.parametrize("lang, kept_text, said", [
    ("ru", "smaller copy (44% of the pixels)", "уменьшенная копия (44% пикселей)"),
    ("ru", "has a blank stretch of 64 KB in its picture, as a failing disk leaves",
     "в изображении пустой участок (64 КБ), какой оставляет неисправный диск"),
    ("ru", "changed, and can't be read whole since: it is cut short",
     "изменился, и с тех пор не читается целиком: файл обрывается"),
    ("ru", "a document of the kind passport or id", "документ: паспорт или удостоверение"),
    ("ru", "Tagged 3 photos “beach”", "Поставлена метка «beach»: 3 фотографии"),
    ("ja", "Tagged 3 photos “beach”", "写真3枚にタグ「beach」を付けた"),
    ("ko", "Tagged 3 photos “beach”", "사진 3장에 “beach” 태그를 붙임"),
    ("ru", "Named 5 faces Ann Lee", "Подписаны лица (5 лиц): Ann Lee"),
    ("ru", "Dated 12 photos June 1987", "Поставлена дата июнь 1987: 12 фотографий"),
    ("ru", "Took off Bob Lee as Ann Lee's parent", "Убрана связь: Bob Lee больше не родитель (ребёнок: Ann Lee)"),
    ("ru", "describe: 20 photos in 5 min (2.5 s each), 3 failed, 1,200 left",  # a sentence and three endings
     "описание: 20 фотографий за 5 мин (по 2,5 с), с ошибкой: 3, осталось: 1\xa0200"),
    ("ru", "Added Ann Lee as Bob Lee's aunt or uncle", "Добавлено: Ann Lee — дядя или тётя (для кого: Bob Lee)"),
    ("ru", "Added Ann Lee as Bob Lee's penpal", "Добавлено: Ann Lee — penpal (для кого: Bob Lee)"),  # a word of their own
    ("ja", "kept, it is the only copy", "残しました。これが唯一のコピーです"),
])
def test_what_goes_in_its_places_is_said_too(lang, kept_text, said):
    with i18n.speaking(lang):
        assert kept.say(kept_text) == said


def test_a_sentence_it_does_not_know_and_english_stay_as_they_are():
    for lang in ("en", "ru", "ja", "ko"):
        with i18n.speaking(lang):
            assert kept.say("Something else entirely") == "Something else entirely"
            assert kept.say("") == kept.say(None) == ""
    with i18n.speaking("en"):
        assert kept.say("Tagged 3 photos “beach”") == "Tagged 3 photos “beach”"


def test_an_age_is_said_in_the_viewers_language():
    assert events.say_age("about 64") == "about 64" and events.say_age(None) == ""
    with i18n.speaking("ru"):
        assert events.say_age("about 64") == "около 64" and events.say_age("0–1") == "0–1"
