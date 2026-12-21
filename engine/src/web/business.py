"""The business area: overview, setup wizard, documents, knowledge, opening hours, activity and the admin page.

The setup wizard asks the same questions as  .\\bot.ps1 new  and builds the pack with the same code
(onboard.py), and the documents page uses the same code as  .\\bot.ps1 import  (docimport.py).
So the commands and the website always make the same files.
"""
import re
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import PlainTextResponse, RedirectResponse

import docimport
import onboard
import packs
from web import hours as opening_hours
from web import store
from web.common import Redirect, business_info, can_open, current_business, flash, render, require_admin, require_user, session

router = APIRouter()
MAX_UPLOAD = 10 * 1024 * 1024        # 10 MB per file
UPLOAD_TYPES = {".pdf", ".docx", ".txt", ".md", ".csv", ".html", ".htm"}
COMMON_LANGUAGES = ["English", "Shona", "Ndebele", "Shona-English mix"]


def folder_name(text):
    """'Harare Hardware' -> 'harare-hardware'. Same rule as the bot.ps1 commands."""
    import manage
    return manage.folder_name(text)


def free_folder_name(name):
    """A folder name for a new business that isn't taken yet: harare-hardware, harare-hardware-2, ..."""
    base = folder_name(name) or "business"
    slug, n = base, 2
    while (packs.CLIENTS_DIR / slug).exists() or slug == packs.TEMPLATE:
        slug, n = f"{base}-{n}", n + 1
    return slug


# FAQ file: a title and notes at the top, then one "## question" card after another

def read_faq_file(slug):
    path = packs.CLIENTS_DIR / slug / "faq.md"
    text = packs.read_text(path) if path.is_file() else ""
    top, _, _ = ("\n" + text).partition("\n## ")
    return top.strip("\n"), packs.read_faq(path) if path.is_file() else []


def write_faq_file(slug, top, cards):
    """Write the FAQ back. Returns the problems found, and writes nothing if there are any."""
    chunks = [{"question": q.strip(), "answer": a.strip()} for q, a in cards]
    found = packs.faq_problems(chunks)
    if not found:
        body = "".join(f"\n## {c['question']}\n\n{c['answer']}\n" for c in chunks)
        (packs.CLIENTS_DIR / slug / "faq.md").write_text(top.rstrip("\n") + "\n" + body, encoding="utf-8")
    return found


# Overview

@router.get("/app")
def overview(request: Request):
    user = require_user(request)
    slug = current_business(request, user)
    from web.connectors import ALL
    return render(request, "dashboard.html", user=user, slug=slug, stats=store.activity(slug),
                  connectors=[(c, c.status(slug)) for c in ALL if c.available])


@router.post("/app/switch/{slug}")
def switch(request: Request, slug: str):
    user = require_user(request)
    if can_open(user, slug):
        session(request)["biz"] = slug
    raise Redirect("/app")


# Setup wizard

def wizard_values(answers=None):
    """What the wizard boxes start with: empty, or the answers read from an uploaded intake form."""
    answers = answers or {}
    return {**{key: answers.get(key, "") for key, _, _, _ in onboard.QUESTIONS}, "extra_pairs": onboard.extra_pairs(answers.get("extra")),
            "hours_notes": answers.get("hours_notes", answers.get("hours", ""))}


@router.get("/app/setup")
def setup_page(request: Request):
    user = require_user(request)
    slug = current_business(request, user, required=False)
    return render(request, "setup.html", user=user, slug=slug, values=wizard_values(), questions={q[0]: q for q in onboard.QUESTIONS},
                  days=store.DAYS, languages=COMMON_LANGUAGES, default_hours=default_hours(), errors=[])


def default_hours():
    return {day: (["08:00", "17:00"] if i < 5 else ["08:00", "13:00"] if i == 5 else None) for i, day in enumerate(store.DAYS)}


@router.get("/app/setup/intake-form.txt")
def blank_form():
    """The paper version of the wizard, for businesses that prefer to fill it in first."""
    return PlainTextResponse(onboard.blank_form(), headers={"Content-Disposition": 'attachment; filename="atlas-hub-intake-form.txt"'})


@router.post("/app/setup/form")
async def setup_from_form(request: Request, form_file: UploadFile = File(...)):
    """Read a filled-in intake form and show the wizard with its answers, so the owner can check them before creating anything."""
    user = require_user(request)
    slug = current_business(request, user, required=False)
    data = await form_file.read(MAX_UPLOAD + 1)
    errors, answers = [], {}
    try:
        answers = onboard.read_form(data.decode("utf-8-sig"))
    except UnicodeDecodeError:
        errors.append("That file isn't a plain text form. Upload the .txt intake form.")
    except onboard.FormError as error:
        errors.append(str(error))
    if not errors:
        flash(request, "We read your form. Check each step, then press Create my assistant.")
    return render(request, "setup.html", user=user, slug=slug, values=wizard_values(answers), questions={q[0]: q for q in onboard.QUESTIONS},
                  days=store.DAYS, languages=COMMON_LANGUAGES, errors=errors, from_form=not errors,
                  default_hours={d: None for d in store.DAYS} if answers.get("hours") else default_hours(), blank_hours=bool(answers.get("hours")))


@router.post("/app/setup")
async def setup(request: Request):
    user = require_user(request)
    form = await request.form()
    answers = {key: (form.get(key) or "").strip() for key, _, _, _ in onboard.QUESTIONS}
    answers["languages"] = ", ".join(dict.fromkeys(
        [lang for lang in form.getlist("language")] + [p.strip() for p in re.split(r"[,;]", form.get("other_languages") or "") if p.strip()])) or "English"
    hours, errors = opening_hours.from_form(form)
    hours_text = opening_hours.as_text(hours)
    notes = (form.get("hours_notes") or "").strip()
    answers["hours"] = " ".join(part for part in (hours_text, notes) if part)
    pairs = [(q.strip(), a.strip()) for q, a in zip(form.getlist("extra_q"), form.getlist("extra_a")) if q.strip() and a.strip()]
    answers["extra"] = "\n".join(f"Q: {q}\nA: {a}" for q, a in pairs)
    answers["strict"] = "yes" if form.get("strict") == "yes" else "no"
    errors += [f"Please answer: {heading}" for heading in onboard.missing(answers)]
    if errors:
        values = {**wizard_values(answers), "extra_pairs": [(q.rstrip("?") + "?", a) for q, a in pairs], "hours_notes": notes}
        return render(request, "setup.html", user=user, slug=current_business(request, user, required=False), values=values,
                      questions={q[0]: q for q in onboard.QUESTIONS}, days=store.DAYS, languages=COMMON_LANGUAGES,
                      default_hours={d: hours.get(d) for d in store.DAYS} if hours else default_hours(), errors=errors, status_code=400)

    slug = free_folder_name(answers["name"])
    folder = packs.CLIENTS_DIR / slug
    folder.mkdir()
    for file_name, text in onboard.build_pack(answers).items():
        (folder / file_name).write_text(text, encoding="utf-8")
    store.add_business(slug, user["id"], hours=hours)
    session(request)["biz"] = slug
    found = packs.problems(slug)
    if found:
        flash(request, "Your assistant was created, but some answers need a second look: " + " ".join(found), "warn")
    else:
        flash(request, f"{answers['name']} is set up. Next: add your price list or other documents, so the assistant knows more.")
    raise Redirect("/app/documents")


# Documents

@router.get("/app/documents")
def documents_page(request: Request):
    user = require_user(request)
    slug = current_business(request, user)
    draft = packs.CLIENTS_DIR / slug / "faq-import.md"
    cards = packs.read_faq(draft) if draft.is_file() else []
    return render(request, "documents.html", user=user, slug=slug, draft=cards, types=", ".join(sorted(UPLOAD_TYPES)))


@router.post("/app/documents")
def import_documents(request: Request, files: list[UploadFile] = File(default=[]), urls: str = Form("")):
    """Read the uploaded files and web addresses, and ask the AI model for new FAQ questions. Nothing is added yet."""
    user = require_user(request)
    slug = current_business(request, user)
    folder = packs.CLIENTS_DIR / slug
    temp = Path(tempfile.mkdtemp())
    try:
        sources = []
        for upload in files:
            if not upload.filename:
                continue
            name = re.sub(r"[^\w.\- ]", "_", Path(upload.filename).name)[:100]
            if Path(name).suffix.lower() not in UPLOAD_TYPES:
                return documents_error(request, user, slug, f"{name}: I can read {', '.join(sorted(UPLOAD_TYPES))} files. For Excel, save as CSV first.")
            data = upload.file.read(MAX_UPLOAD + 1)
            if len(data) > MAX_UPLOAD:
                return documents_error(request, user, slug, f"{name} is bigger than 10 MB. Split it or save a smaller version.")
            (temp / name).write_bytes(data)
            sources.append(str(temp / name))
        sources += [u.strip() for u in re.split(r"[\s,]+", urls) if u.strip()]
        if not sources:
            return documents_error(request, user, slug, "Choose a file or paste a web address first.")
        settings = packs.read_yaml(folder / "client.yaml")
        _, existing = read_faq_file(slug)
        documents = docimport.read_sources(sources)
        reply = docimport.ask_model(settings, [c["question"] for c in existing], documents)
    except (docimport.DocError, packs.PackError) as error:
        return documents_error(request, user, slug, str(error))
    except Exception as error:   # The AI library has many error types: no internet, wrong key, no credit, unknown model
        return documents_error(request, user, slug, f"The AI model could not be reached ({type(error).__name__}). Check your internet, the API key and LLM_MODEL in engine\\.env.")
    finally:
        shutil.rmtree(temp, ignore_errors=True)

    cards = docimport.new_cards(reply, [c["question"] for c in existing])
    if not cards:
        return documents_error(request, user, slug, "Your documents had no new questions: your assistant already knows everything in them.", "ok")
    (folder / "faq-import.md").write_text("# Draft FAQ questions from the website\n" + docimport.cards_text(cards), encoding="utf-8")
    flash(request, f"Found {len(cards)} new question{'s' if len(cards) != 1 else ''}. Tick the ones that are right, then press Add.")
    raise Redirect("/app/documents#review")


def documents_error(request, user, slug, message, kind="error"):
    """Go back to the documents page with a message. Returned, not raised, so the error handler above can't catch it."""
    flash(request, message, kind)
    return RedirectResponse("/app/documents", status_code=303)


@router.post("/app/documents/add")
async def add_documents(request: Request):
    user = require_user(request)
    slug = current_business(request, user)
    form = await request.form()
    draft = packs.CLIENTS_DIR / slug / "faq-import.md"
    if not draft.is_file():
        raise Redirect("/app/documents")
    chosen = {int(i) for i in form.getlist("pick") if i.isdigit()}
    new = []
    for i, card in enumerate(packs.read_faq(draft)):
        if i in chosen:
            new.append(((form.get(f"q{i}") or card["question"]).strip(), (form.get(f"a{i}") or card["answer"]).strip()))
    top, cards = read_faq_file(slug)
    found = write_faq_file(slug, top, [(c["question"], c["answer"]) for c in cards] + new) if new else []
    if found:
        flash(request, "Nothing was added: " + " ".join(found), "error")
        raise Redirect("/app/documents#review")
    draft.unlink()
    store.mark_done(slug, "docs_done")
    flash(request, f"Added {len(new)} question{'s' if len(new) != 1 else ''} to your assistant." if new else "Nothing was added.")
    raise Redirect("/app/try" if new else "/app/documents")


@router.post("/app/documents/skip")
def skip_documents(request: Request):
    user = require_user(request)
    slug = current_business(request, user)
    draft = packs.CLIENTS_DIR / slug / "faq-import.md"
    draft.unlink(missing_ok=True)
    store.mark_done(slug, "docs_done")
    raise Redirect("/app/try")


# Try your assistant

@router.get("/app/try")
def try_page(request: Request):
    user = require_user(request)
    slug = current_business(request, user)
    _, cards = read_faq_file(slug)
    suggestions = [c["question"] for c in cards[:4]] + ["Can I get a discount?"]
    return render(request, "try.html", user=user, slug=slug, suggestions=suggestions)


# Knowledge

@router.get("/app/knowledge")
def knowledge_page(request: Request):
    user = require_user(request)
    slug = current_business(request, user)
    _, cards = read_faq_file(slug)
    return render(request, "knowledge.html", user=user, slug=slug, cards=cards)


@router.post("/app/knowledge")
async def save_knowledge(request: Request):
    """Save one edited, added or deleted question."""
    user = require_user(request)
    slug = current_business(request, user)
    form = await request.form()
    top, cards = read_faq_file(slug)
    pairs = [(c["question"], c["answer"]) for c in cards]
    action, index = form.get("action"), form.get("index", "")
    question, answer = (form.get("question") or "").strip(), (form.get("answer") or "").strip()
    if action == "add":
        if not question or not answer:
            flash(request, "Write both a question and an answer.", "error")
            raise Redirect("/app/knowledge#add")
        pairs.append((question, answer))
        message = "Question added."
    elif action in ("save", "delete") and index.isdigit() and int(index) < len(pairs):
        if action == "delete":
            pairs.pop(int(index))
            message = "Question deleted."
        else:
            pairs[int(index)] = (question, answer)
            message = "Saved."
    else:
        raise Redirect("/app/knowledge")
    found = write_faq_file(slug, top, pairs)
    flash(request, "Not saved: " + " ".join(found) if found else message + " Your assistant uses it from the next message.", "error" if found else "ok")
    raise Redirect("/app/knowledge")


# Opening hours

@router.get("/app/hours")
def hours_page(request: Request):
    user = require_user(request)
    slug = current_business(request, user)
    saved = business_info(slug)["hours"]
    return render(request, "hours.html", user=user, slug=slug, days=store.DAYS, current={d: saved.get(d) for d in store.DAYS} if saved else default_hours(),
                  has_hours=bool(saved), timezone=store.business(slug)["timezone"])


@router.post("/app/hours")
async def save_hours(request: Request):
    user = require_user(request)
    slug = current_business(request, user)
    form = await request.form()
    hours, errors = opening_hours.from_form(form)
    if errors:
        flash(request, " ".join(errors), "error")
        raise Redirect("/app/hours")
    store.set_hours(slug, hours)
    flash(request, "Opening hours saved. Messages outside these hours now count as after hours. "
                   "To change what the assistant tells customers, edit the opening hours question on the Knowledge page.")
    raise Redirect("/app/hours")


# Activity

@router.get("/app/activity")
def activity_page(request: Request):
    user = require_user(request)
    slug = current_business(request, user)
    stats = store.activity(slug)
    peak = max([n for _, n in stats["per_day"]] + [1])
    return render(request, "activity.html", user=user, slug=slug, stats=stats, peak=peak, has_hours=bool(business_info(slug)["hours"]))


# Admin: every business, for you and your co-founder

@router.get("/admin")
def admin_page(request: Request):
    user = require_admin(request)
    slug = current_business(request, user, required=False)
    owners = {b["slug"]: b for b in store.all_businesses()}
    from web.connectors import ALL
    rows = []
    for name in packs.names():
        rows.append({"info": business_info(name), "owner": owners.get(name), "problems": packs.problems(name),
                     "stats": store.activity(name), "connectors": [(c, c.status(name)) for c in ALL if c.available and c.status(name) != "off"]})
    return render(request, "admin.html", user=user, slug=slug, rows=rows, users=store.all_users())


@router.post("/admin/open/{name}")
def admin_open(request: Request, name: str):
    """Work on any business. A client pack made with bot.ps1 (no owner yet) is linked to your account first."""
    user = require_admin(request)
    if name not in packs.names():
        raise Redirect("/admin")
    if not store.business(name):
        store.add_business(name, user["id"])
        store.mark_done(name, "docs_done")
    session(request)["biz"] = name
    raise Redirect("/app")

