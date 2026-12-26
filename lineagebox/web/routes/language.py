"""The language someone sees the site in (i18n.py, docs/translating.md): the round button → Language, kept with their
account, for every browser they sign in with, and in a cookie, for this browser's sign-in page and where there are no
family accounts. Without one picked, the browser's own languages decide."""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from lineagebox import accounts, errors, i18n
from lineagebox.web.common import MEMBER, from_app
from lineagebox.web.deps import site
from lineagebox.web.site import Site

router = APIRouter()
ACCESS = {
    "/api/language": MEMBER,
}


class LanguageBody(BaseModel):
    lang: str = ""  # one of i18n.installed(); "" for the browser's own choice again


@router.post("/api/language", dependencies=[Depends(from_app)])
def choose_language(request: Request, body: LanguageBody, s: Site = Depends(site)):
    if body.lang and body.lang not in i18n.installed():
        raise errors.Problem(i18n.gettext("That language isn't installed here."))
    if request.state.account is not None:
        with s.own_con() as c:
            accounts.set_language(c, request.state.account["id"], body.lang or None)
    response = JSONResponse({"reload": True})
    if body.lang:
        response.set_cookie(i18n.COOKIE, body.lang, max_age=365 * 86400, samesite="lax",
                            secure=request.url.scheme == "https")
    else:
        response.delete_cookie(i18n.COOKIE)
    return response
