"""Helpers shared by all pages: who is signed in, which business they are working on, and page rendering."""
import json
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.templating import Jinja2Templates

import packs
from web import store

HERE = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=HERE / "templates")   # HTML pages with blanks that Python fills in. Text is escaped, so no HTML can be injected


class Redirect(HTTPException):
    """Raise this anywhere to send the browser to another page."""
    def __init__(self, url):
        super().__init__(status_code=303, headers={"Location": url})


def session(request: Request):
    return request.state.session


def flash(request, message, kind="ok"):
    """A message shown once, on the next page."""
    session(request)["flash"] = [kind, message]


def current_user(request):
    uid = session(request).get("uid")
    return store.user_by_id(uid) if uid else None


def require_user(request):
    user = current_user(request)
    if not user:
        raise Redirect("/signin?next=" + request.url.path)
    return user


def require_admin(request):
    user = require_user(request)
    if not user["is_admin"]:
        raise HTTPException(status_code=404)
    return user


def my_businesses(user):
    return store.all_businesses() if user["is_admin"] else store.businesses_of(user["id"])


def can_open(user, slug):
    row = store.business(slug)
    return bool(row) and (user["is_admin"] or row["owner_id"] == user["id"])


def current_business(request, user, required=True):
    """The business this user is working on. Sends them to set one up if they have none yet."""
    slug = session(request).get("biz")
    if not (slug and can_open(user, slug) and slug in packs.names()):
        owned = [b["slug"] for b in store.businesses_of(user["id"]) if b["slug"] in packs.names()]
        slug = owned[0] if owned else None
        session(request)["biz"] = slug
    if not slug and required:
        raise Redirect("/app/setup")
    return slug


def business_info(slug):
    """Name and settings of a business for the page header. Survives a client.yaml with mistakes."""
    try:
        settings = packs.read_yaml(packs.CLIENTS_DIR / slug / "client.yaml")
    except packs.PackError:
        settings = {}
    row = store.business(slug)
    return {
        "slug": slug,
        "name": settings.get("name") or slug,
        "settings": settings,
        "hours": json.loads(row["hours"]) if row else {},
        "row": row,
    }


def steps(slug):
    """The four getting-started steps and whether each is done."""
    row = store.business(slug)
    from web.connectors import ALL
    connected = any(c.available and c.status(slug) != "off" for c in ALL)
    return [
        {"key": "details", "title": "Tell us about your business", "url": "/app/setup", "done": True},
        {"key": "documents", "title": "Add your price list or documents", "url": "/app/documents", "done": bool(row and row["docs_done"])},
        {"key": "test", "title": "Try your assistant", "url": "/app/try", "done": bool(row and row["tested"])},
        {"key": "connect", "title": "Connect a channel", "url": "/app/connectors", "done": connected},
    ]


def render(request, name, user=None, slug=None, status_code=200, **values):
    """Show a page. Adds the signed-in user, their business, steps and any one-time message."""
    message = session(request).pop("flash", None)
    context = {"user": user, "flash": message, "path": request.url.path, **values}
    if user and slug:
        context["biz"] = business_info(slug)
        context["steps"] = steps(slug)
        context["businesses"] = [business_info(b["slug"]) for b in my_businesses(user) if b["slug"] in packs.names()]
    return templates.TemplateResponse(request, name, context, status_code=status_code)
