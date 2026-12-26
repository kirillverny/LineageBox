"""What a person is told when something they asked for can't be done. Every module's own Problem (people.Problem,
settings.Invalid, ...) is one of these, and the web app answers each with its message (web/app.py), as JSON for the
page's scripts or as a page of its own, so no route has to translate each module's errors itself. It is answered in the
viewer's language (i18n.py): a message that names something has its place in it, %(name)s, and gets the name beside it,
so that a translation can put it elsewhere."""
from lineagebox.i18n import gettext


class Problem(ValueError):
    """Shown to the person who asked, as it is. status: the HTTP answer for it."""
    status = 400

    def __init__(self, message: str = "", **values):
        super().__init__(gettext(message) % values if values else message)
