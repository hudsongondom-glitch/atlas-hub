"""Chat endpoints that the pages' JavaScript calls: the Try page, the demo phone, the home page demo and the website bubble.

Each one returns JSON. Every reply uses the AI model, which costs a little, so messages are kept short.
"""
from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse, Response

import packs
from web import store
from web.common import HERE, current_business, current_user

router = APIRouter()
MAX_MESSAGE = 1000          # Characters. A WhatsApp question is rarely longer
DEMO_BUSINESS = "mufaro-motors"
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "POST, OPTIONS", "Access-Control-Allow-Headers": "Content-Type"}


def reply_for(slug, message, channel):
    """Ask the business's assistant and count the message. Returns (JSON body, HTTP status)."""
    message = (message or "").strip()
    if not message:
        return {"error": "Type a message first."}, 400
    if len(message) > MAX_MESSAGE:
        return {"error": f"That message is too long. Keep it under {MAX_MESSAGE} characters."}, 400
    try:
        import ask   # Loaded on first use, so the site starts even without an API key
        bot = ask.bot_for(slug)
        reply = bot.answer(message)
    except SystemExit as error:   # The engine stops with a plain message, for example when the API key is missing
        return {"error": str(error)}, 503
    except Exception as error:
        print(f"The assistant failed for {slug}: {type(error).__name__}")
        return {"error": f"The assistant could not answer ({type(error).__name__}). Check your internet, the API key and LLM_MODEL in engine\\.env."}, 502
    handover = bot.is_handover(reply) or bot.client["handover"]["person"].split()[-1].lower() in reply.lower()
    try:
        store.record(slug, channel, handover)
    except Exception as error:   # Counting must never stop a reply
        print(f"Could not count a message: {type(error).__name__}")
    return {"reply": reply, "handover": handover}, 200


async def message_from(request):
    try:
        data = await request.json()
    except ValueError:
        return ""
    return data.get("message", "") if isinstance(data, dict) else ""


@router.post("/api/ask")
async def ask_own_assistant(request: Request):
    """The Try page and the demo phone. Only for the signed-in owner, and not counted as customer activity."""
    user = current_user(request)
    if not user:
        return JSONResponse({"error": "Please sign in again."}, status_code=401)
    slug = current_business(request, user, required=False)
    if not slug:
        return JSONResponse({"error": "Set up your business first."}, status_code=400)
    body, status = reply_for(slug, await message_from(request), "test")
    if status == 200:
        store.mark_done(slug, "tested")
    return JSONResponse(body, status_code=status)


@router.post("/api/demo")
async def home_demo(request: Request):
    """The live demo on the home page, with the made-up dealer Mufaro Motors."""
    if DEMO_BUSINESS not in packs.names():
        return JSONResponse({"error": "The demo business is not installed."}, status_code=404)
    body, status = reply_for(DEMO_BUSINESS, await message_from(request), "test")
    return JSONResponse(body, status_code=status)


# The website chat bubble. Other websites call these, so they allow requests from any address (CORS)

@router.get("/widget.js")
def widget_script():
    return FileResponse(HERE / "static" / "widget.js", media_type="application/javascript", headers={"Cache-Control": "no-cache"})


@router.options("/api/widget/{slug}")
def widget_preflight(slug: str):
    return Response(status_code=204, headers=CORS)


@router.get("/api/widget/{slug}")
def widget_info(slug: str):
    """The bubble's title and greeting. Only for businesses that switched the bubble on."""
    if slug not in packs.names() or store.connector(slug, "webchat")["status"] == "off":
        return JSONResponse({"error": "This chat is not switched on."}, status_code=404, headers=CORS)
    settings = packs.read_yaml(packs.CLIENTS_DIR / slug / "client.yaml")
    return JSONResponse({"title": packs.get(settings, "chat.title", settings.get("name", "")),
                         "caption": packs.get(settings, "chat.caption", ""),
                         "hint": packs.get(settings, "chat.input_hint", "Type your question...")}, headers=CORS)


@router.post("/api/widget/{slug}")
async def widget_ask(slug: str, request: Request):
    if slug not in packs.names() or store.connector(slug, "webchat")["status"] == "off":
        return JSONResponse({"error": "This chat is not switched on."}, status_code=404, headers=CORS)
    body, status = reply_for(slug, await message_from(request), "webchat")
    return JSONResponse(body, status_code=status, headers=CORS)
