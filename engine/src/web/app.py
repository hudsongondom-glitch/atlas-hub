"""The Atlas Hub demo website. Start it with  .\\bot.ps1 site  and open http://localhost:8080

Public pages and sign-in are in this file. The business area is in business.py, the connectors in
connectors_pages.py, and the chat endpoints used by the pages' JavaScript in api.py.
"""
from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from web import api, auth, business, connectors_pages, store
from web.common import HERE, Redirect, current_user, flash, render, session

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)   # No public API documentation pages
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


@app.middleware("http")
async def keep_session(request: Request, call_next):
    """Read the signed session cookie before each page, and save it again afterwards if it changed."""
    request.state.session = auth.read_cookie(request.cookies.get(auth.COOKIE))
    before = dict(request.state.session)
    response = await call_next(request)
    if request.state.session != before:
        if request.state.session:
            response.set_cookie(auth.COOKIE, auth.make_cookie(request.state.session), max_age=auth.MAX_AGE,
                                httponly=True, samesite="lax")   # httponly: page scripts can't read it. lax: other sites can't send it with a form
        else:
            response.delete_cookie(auth.COOKIE)
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(Redirect)
async def go_to(request, error):
    return RedirectResponse(error.headers["Location"], status_code=303)   # The session cookie is saved by keep_session above


# Public pages

@app.get("/")
def home(request: Request):
    return render(request, "home.html", user=current_user(request))


@app.get("/how-it-works")
def how_it_works(request: Request):
    return render(request, "how.html", user=current_user(request))


@app.get("/help")
def help_page(request: Request):
    return render(request, "help.html", user=current_user(request))


# Sign up, sign in, sign out

def safe_next(url):
    """Only go back to a page on this site after sign-in, never to another website."""
    return url if url.startswith("/") and not url.startswith("//") else "/app"


@app.get("/signup")
def signup_page(request: Request):
    if current_user(request):
        raise Redirect("/app")
    return render(request, "signup.html", values={})


@app.post("/signup")
def signup(request: Request, name: str = Form(""), email: str = Form(""), password: str = Form("")):
    problems = auth.signup_problems(name, email, password)
    if not problems and store.user_by_email(email.strip()):
        problems = ["There is already an account with this email. Sign in instead."]
    if problems:
        return render(request, "signup.html", errors=problems, values={"name": name, "email": email}, status_code=400)
    uid = store.create_user(name.strip(), email.strip(), auth.hash_password(password))
    session(request).clear()
    session(request)["uid"] = uid
    flash(request, f"Welcome, {name.strip().split()[0]}! Let's set up your assistant. It takes about 5 minutes.")
    raise Redirect("/app/setup")


@app.get("/signin")
def signin_page(request: Request, next: str = "/app"):
    if current_user(request):
        raise Redirect(safe_next(next))
    return render(request, "signin.html", next=safe_next(next), values={})


@app.post("/signin")
def signin(request: Request, email: str = Form(""), password: str = Form(""), next: str = Form("/app")):
    user = store.user_by_email(email.strip())
    if not user or not auth.password_ok(password, user["password_hash"]):
        return render(request, "signin.html", errors=["That email and password don't match. Check them and try again."],
                      next=safe_next(next), values={"email": email}, status_code=400)
    session(request).clear()
    session(request)["uid"] = user["id"]
    raise Redirect(safe_next(next))


@app.post("/signout")
def signout(request: Request):
    session(request).clear()
    raise Redirect("/")


app.include_router(business.router)
app.include_router(connectors_pages.router)
app.include_router(api.router)
