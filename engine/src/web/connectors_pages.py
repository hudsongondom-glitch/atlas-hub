"""The Connectors page, each connector's setup page, and the sample shop website that shows the chat bubble."""
from fastapi import APIRouter, HTTPException, Request

import packs
from web.common import Redirect, business_info, current_business, flash, render, require_user
from web.connectors import ALL, BY_KIND

router = APIRouter()


def base_url(request):
    return str(request.base_url).rstrip("/")


@router.get("/app/connectors")
def connectors_page(request: Request):
    user = require_user(request)
    slug = current_business(request, user)
    return render(request, "connectors.html", user=user, slug=slug, cards=[(c, c.status(slug)) for c in ALL])


@router.get("/app/connectors/{kind}")
def connector_page(request: Request, kind: str):
    user = require_user(request)
    slug = current_business(request, user)
    connector = BY_KIND.get(kind)
    if not connector or not connector.available:
        raise HTTPException(status_code=404)
    return render(request, "connector.html", user=user, slug=slug, c=connector, status=connector.status(slug), extra=connector.page(slug, base_url(request)))


@router.post("/app/connectors/{kind}/{action}")
async def connector_action(request: Request, kind: str, action: str):
    """save, test, on or off. Every action shows a plain message on the same page."""
    user = require_user(request)
    slug = current_business(request, user)
    connector = BY_KIND.get(kind)
    if not connector or not connector.available or action not in ("save", "test", "on", "off"):
        raise HTTPException(status_code=404)
    form = await request.form()
    if action == "save":
        ok, message = connector.save(slug, form)
    elif action == "test":
        ok, message = connector.test(slug)
    elif action == "on":
        ok, message = connector.turn_on(slug)
    else:
        ok, message = connector.turn_off(slug)
    flash(request, message, "ok" if ok else "error")
    raise Redirect(f"/app/connectors/{kind}")


@router.get("/demo-site/{slug}")
def demo_site(request: Request, slug: str):
    """A made-up web page for the business, with the chat bubble on it, to show what visitors would see."""
    user = require_user(request)
    if slug not in packs.names() or slug != current_business(request, user):
        raise HTTPException(status_code=404)
    return render(request, "demo_site.html", info=business_info(slug), base=base_url(request))
