"""The commands behind bot.ps1. Every error says what went wrong and what to do next."""
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import httpx
from dotenv import dotenv_values

import docimport
import onboard
import packs
from packs import CLIENTS_DIR, ROOT, TEMPLATE

ENV_FILE = ROOT / ".env"
GRAPH_URL = "https://graph.facebook.com/v27.0"
CHAT_PORT, WEBHOOK_PORT, SITE_PORT = 8501, 8000, 8080
CHILD_ENV = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}


def stop(message):
    raise SystemExit(message)


def folder_name(text):
    """Turn 'Most Relocation' into 'most-relocation'."""
    plain = unicodedata.normalize("NFKD", text.lower().replace("ł", "l")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def pick(words):
    """Find the client the user named, or stop with the list of names."""
    slug = folder_name(" ".join(words))
    if not slug:
        stop(f"Which client? Add its name at the end. Available: {', '.join(packs.names())}")
    if slug not in packs.names():
        stop(f"There is no client called '{slug}'. Available: {', '.join(packs.names())}\nTo create it, run:  .\\bot.ps1 new {slug}")
    return slug


def active():
    """The active client's name, or stop with what to do."""
    slug = (os.getenv("ACTIVE_CLIENT") or dotenv_values(ENV_FILE).get("ACTIVE_CLIENT") or "").strip()
    if slug not in packs.names():
        stop(f"No client is active{f' (there is no folder called {slug!r})' if slug else ''}. Choose one with:  .\\bot.ps1 use <name>\nAvailable: {', '.join(packs.names())}")
    return slug


def show_problems(slug, found):
    count = f"{len(found)} thing{'s' if len(found) != 1 else ''} to fix"
    return f"'{slug}' has {count} in ..\\clients\\{slug}:\n" + "\n".join(f"  {n}. {p}" for n, p in enumerate(found, start=1)) + f"\n\nFix the files, then run:  .\\bot.ps1 check {slug}"


def ready(words):
    """The active client, only if its pack has no mistakes."""
    slug = active()
    if words and folder_name(" ".join(words)) != slug:
        stop(f"This command always uses the active client, which is {slug}. To switch first, run:  .\\bot.ps1 use {folder_name(' '.join(words))}")
    found = packs.problems(slug)
    if found:
        stop(show_problems(slug, found))
    return slug


def port_busy(port):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def cmd_list(words):
    try:
        current = active()
    except SystemExit:
        current = None
    print("Clients (* = active)\n")
    for slug in packs.names():
        found = packs.problems(slug)
        print(f"  {'*' if slug == current else ' '} {slug:<24}{'ready' if not found else f'{len(found)} to fix: run .\\bot.ps1 check {slug}'}")
    if not current:
        print("\nNo client is active. Choose one with:  .\\bot.ps1 use <name>")


def cmd_new(words):
    """Create a client from a short interview, from a filled-in form (--from), or as a blank copy of the template (--blank)."""
    form = None
    if "--from" in words:
        at = words.index("--from")
        if at + 1 >= len(words):
            stop("Which form? For example:  .\\bot.ps1 new mutare-hardware -From ..\\docs\\examples\\harare-hardware-form.txt")
        form, words = Path(words[at + 1]), words[:at] + words[at + 2:]
    blank = "--blank" in words
    words = [w for w in words if w != "--blank"]

    slug = folder_name(" ".join(words))
    if not slug:
        stop("What is the new client called? For example:  .\\bot.ps1 new mutare-hardware")
    folder = CLIENTS_DIR / slug
    if folder.exists():
        stop(f"A client called '{slug}' already exists, so nothing was changed. Choose another name, or edit the files in ..\\clients\\{slug}.")

    if blank:
        shutil.copytree(CLIENTS_DIR / TEMPLATE, folder)
        print(f"Created ..\\clients\\{slug}. Now replace every FILL IN, in this order:\n"
              "  1. faq.md        the questions and answers\n"
              "  2. client.yaml   name, languages, tone and handover wording\n"
              "  3. tests.yaml    questions to test the bot with\n\n"
              f"Then run:\n  .\\bot.ps1 check {slug}\n  .\\bot.ps1 use {slug}")
        return

    if form:
        if not form.is_file():
            stop(f"There is no form at {form}. Check the path. A blank form is in ..\\docs\\intake-form.txt")
        try:
            answers = onboard.read_form(packs.read_text(form))
        except (onboard.FormError, packs.PackError) as error:
            stop(f"{error}\nNothing was created.")
        gaps = onboard.missing(answers)
        if gaps:
            stop("The form still needs these answers: " + "; ".join(f"[{g}]" for g in gaps) + "\nNothing was created.")
    else:
        answers = interview()

    folder.mkdir()
    for file_name, text in onboard.build_pack(answers).items():
        (folder / file_name).write_text(text, encoding="utf-8")
    print(f"\nCreated ..\\clients\\{slug} with client.yaml, faq.md, tests.yaml and your answers in intake.txt.")
    found = packs.problems(slug)
    if found:
        stop(show_problems(slug, found))
    print(f"No mistakes found. Next:\n"
          f"  1. Read ..\\clients\\{slug}\\faq.md once and correct anything that sounds wrong.\n"
          f"  2. Have a price list, menu or website? Add its facts with:  .\\bot.ps1 import {slug} <files or web address>\n"
          f"  3. .\\bot.ps1 use {slug}\n"
          f"  4. .\\bot.ps1 chat     (ask it a few questions yourself)\n"
          f"  5. .\\bot.ps1 test     (uses the real AI model, costs a few cents)")


def interview():
    """Ask the intake questions one by one. Press Enter to skip an optional one, Ctrl+C to stop without creating anything."""
    print("Answer each question and press Enter. Press Enter on its own to skip one that is optional.\n"
          "Press Ctrl+C to stop: nothing is created until the last question.\n")
    answers = {}
    try:
        for key, heading, help_text, example in onboard.QUESTIONS:
            print(f"{heading}" + (" (needed)" if key in onboard.REQUIRED else ""))
            if help_text:
                print(f"  {help_text}")
            if key == "extra":
                answers[key] = ask_pairs()
                continue
            print(f"  For example: {example}")
            answer = input("> ").strip()
            while key in onboard.REQUIRED and not answer:
                answer = input("  This one is needed. > ").strip()
            answers[key] = answer
            print()
    except (KeyboardInterrupt, EOFError):
        stop("\nStopped. Nothing was created.")
    return answers


def ask_pairs():
    """Ask for extra questions and answers until the user presses Enter on an empty question."""
    lines = []
    while True:
        question = input("  Question (or Enter to finish) > ").strip()
        if not question:
            return "\n".join(lines)
        answer = ""
        while not answer:
            answer = input("  Answer > ").strip()
        lines += [f"Q: {question}", f"A: {answer}"]


def cmd_use(words):
    slug = pick(words)
    found = packs.problems(slug)
    if found:
        stop(show_problems(slug, found) + "\nThe active client was not changed.")
    if not ENV_FILE.is_file():
        stop("The settings file .env is missing. Create it with:  Copy-Item .env.example .env")

    env = {**CHILD_ENV, "ACTIVE_CLIENT": slug}   # Build the index first, so a failure leaves the old client active
    if subprocess.run([sys.executable, str(ROOT / "src" / "ingest.py")], env=env).returncode:
        stop("The search index could not be built (details above). The active client was not changed.")
    changed = dotenv_values(ENV_FILE).get("ACTIVE_CLIENT") != slug
    set_active(slug)
    print(f"Active client: {slug}")
    if changed and (port_busy(CHAT_PORT) or port_busy(WEBHOOK_PORT)):
        print("\nThe chat or WhatsApp is still running with the old client. Press Ctrl+C in its window and start it again.")


def set_active(slug):
    """Change only the ACTIVE_CLIENT line in .env. Every other line, secrets included, stays exactly as it is."""
    data = ENV_FILE.read_bytes()
    line = f"ACTIVE_CLIENT={slug}".encode()
    new, count = re.subn(rb"(?m)^[ \t]*ACTIVE_CLIENT[ \t]*=[^\r\n]*", line, data)
    if not count:
        new = line + (b"\r\n" if b"\r\n" in data else b"\n") + data
    ENV_FILE.write_bytes(new)


def cmd_import(words):
    """Turn a business's documents into new FAQ questions, show them, and add them to faq.md only after a yes."""
    if len(words) < 2:
        stop("Which client, and which documents? For example:\n  .\\bot.ps1 import mutare-hardware C:\\Downloads\\price-list.pdf https://mutarehardware.co.zw")
    slug, sources = pick(words[:1]), words[1:]
    folder = CLIENTS_DIR / slug
    try:
        settings = packs.read_yaml(folder / "client.yaml")
        existing = [card["question"] for card in packs.read_faq(folder / "faq.md")] if (folder / "faq.md").is_file() else []
        documents = docimport.read_sources(sources)
    except (packs.PackError, docimport.DocError) as error:
        stop(f"{error}\nNothing was changed.")
    missing_basics = [path for path in ("name", "description") if not isinstance(settings.get(path), str) or "FILL IN" in settings[path]]
    if missing_basics:
        stop(f"Fill in {' and '.join(missing_basics)} in ..\\clients\\{slug}\\client.yaml first: the AI needs to know what the business is.")

    print(f"Read {len(sources)} document{'s' if len(sources) != 1 else ''}: {len(documents):,} characters.\n"
          "Writing FAQ questions with the AI model. This costs a little and can take a minute...\n")
    try:
        reply = docimport.ask_model(settings, existing, documents)
    except docimport.DocError as error:
        stop(str(error))
    except Exception as error:   # The OpenAI library has many error types: no internet, wrong key, no credit, unknown model
        stop(f"The AI model could not be reached ({type(error).__name__}: {error}).\nCheck your internet, the API key and LLM_MODEL in .env. Nothing was changed.")

    cards = docimport.new_cards(reply, existing)
    if not cards:
        stop("The documents had no new questions for faq.md. Nothing was changed.")
    draft = folder / "faq-import.md"
    draft.write_text(f"# Draft FAQ questions from: {', '.join(sources)}\n{docimport.cards_text(cards)}", encoding="utf-8")
    print(docimport.cards_text(cards))
    print(f"{len(cards)} new question{'s' if len(cards) != 1 else ''}. Check every price, time and number against the documents: the AI can make mistakes.")
    if input("Add them to faq.md now? Type yes to add, or press Enter to keep them only in faq-import.md > ").strip().lower() not in ("yes", "y"):
        print(f"\nNothing was added. The questions are in ..\\clients\\{slug}\\faq-import.md: edit them, copy the ones you want into faq.md, then delete that file.")
        return
    faq = folder / "faq.md"
    old = packs.read_text(faq) if faq.is_file() else f"# {settings['name']}: Frequently Asked Questions\n"
    faq.write_text(old.rstrip("\n") + "\n" + docimport.cards_text(cards), encoding="utf-8")
    draft.unlink()
    print(f"\nAdded {len(cards)} question{'s' if len(cards) != 1 else ''} to ..\\clients\\{slug}\\faq.md.")
    found = packs.problems(slug)
    if found:
        stop(show_problems(slug, found))
    print(f"No mistakes found. To use them, run:  .\\bot.ps1 use {slug}   then  .\\bot.ps1 chat")


def cmd_check(words):
    slug = pick(words) if words else active()
    found = packs.problems(slug)
    if found:
        stop(show_problems(slug, found))
    print(f"'{slug}' is ready: no mistakes found in client.yaml, faq.md or tests.yaml.")


def cmd_test(words):
    slug = ready(words)
    print(f"Testing {slug} with the real AI model. This costs a little and can take a minute...\n")
    code = subprocess.run([sys.executable, str(ROOT / "tests" / "test_bot.py")], env=CHILD_ENV).returncode
    if code:
        stop("\nNot everything passed. Read each FAILED line above. If the reply is wrong, improve faq.md. If the reply is right, loosen the test in tests.yaml.\n"
             "Replies vary a little, so run the tests again before changing anything.")


def cmd_chat(words):
    slug = ready(words)
    if port_busy(CHAT_PORT):
        stop(f"A chat is already running at http://localhost:{CHAT_PORT}, maybe with another client. Press Ctrl+C in its window, then try again.")
    print(f"Opening the chat for {slug} at http://localhost:{CHAT_PORT}. Press Ctrl+C here to stop it.\n")
    run_until_stopped([subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(ROOT / "src" / "app.py"), "--server.port", str(CHAT_PORT), "--server.address", "localhost",
                                         "--server.showEmailPrompt", "false", "--browser.gatherUsageStats", "false"], env=CHILD_ENV)])


def cmd_whatsapp(words):
    slug = ready(words)
    settings = {k: (v or "").strip() for k, v in dotenv_values(ENV_FILE).items()}
    missing = [k for k in ("WHATSAPP_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_APP_SECRET", "WHATSAPP_VERIFY_TOKEN") if not settings.get(k)]
    if missing:
        stop(f"These are missing from {ENV_FILE}: {', '.join(missing)}\nStep 2 in docs\\whatsapp-plan.md says where to find each one.")
    tunnel_program = shutil.which("cloudflared")
    if not tunnel_program:
        stop("The tunnel program cloudflared is not installed. Install it with:  winget install Cloudflare.cloudflared\nThen open a new PowerShell window and try again.")
    if port_busy(WEBHOOK_PORT):
        stop("WhatsApp is already running in another window, maybe with another client. Press Ctrl+C there, then try again.")
    app_id, old_address = check_meta(settings)

    log_file = ROOT / "db" / "tunnel.log"
    processes = []
    try:
        print(f"Starting WhatsApp for {slug}...")
        processes.append(subprocess.Popen([sys.executable, "-m", "uvicorn", "webhook:app", "--app-dir", str(ROOT / "src"), "--port", str(WEBHOOK_PORT),
                                           "--no-access-log", "--log-level", "warning"], env=CHILD_ENV))
        wait_for(lambda: port_busy(WEBHOOK_PORT), processes, 60, "The webhook did not start. The reason should be in the lines above.")
        with log_file.open("wb") as log:
            processes.append(subprocess.Popen([tunnel_program, "tunnel", "--url", f"http://localhost:{WEBHOOK_PORT}"], stdout=log, stderr=log))
        address = wait_for(lambda: tunnel_address(log_file), processes, 60, f"The tunnel did not open. Check your internet connection and try again. Details: {log_file}")
        address += "/webhook"
        if address == old_address:
            print("\nWhatsApp is running, and Meta already has the right address.")
        elif app_id and update_meta_address(settings, app_id, address):
            print(f"\nWhatsApp is running. Meta now sends messages to the new address:\n  {address}")
        else:
            show_address(address)
        print("\nKeep this window open. Press Ctrl+C to stop.\n")
        run_until_stopped(processes)
    finally:
        end(processes)


def app_token(app_id, settings):
    """An app access token is the app ID and app secret joined by '|'. It lets the app change its own webhook settings."""
    return f"{app_id}|{settings['WHATSAPP_APP_SECRET']}"


def check_meta(settings):
    """Stop if the token has expired. Returns the app ID and the address Meta uses now (None for either if Meta doesn't say)."""
    def read(path, token, **params):
        return httpx.get(f"{GRAPH_URL}/{path}", params=params, headers={"Authorization": f"Bearer {token}"}, timeout=20)
    try:
        app = read("app", settings["WHATSAPP_TOKEN"])
        if app.status_code in (400, 401):
            stop("Meta no longer accepts your access token. It has probably expired, which is normal after a few hours to a day.\n"
                 f"1. In Meta's App Dashboard, open API Setup and click Generate access token.\n2. Replace the WHATSAPP_TOKEN value in {ENV_FILE} and save.\n3. Run:  .\\bot.ps1 whatsapp")
        app_id = app.json().get("id")
        hooks = read(f"{app_id}/subscriptions", app_token(app_id, settings)).json().get("data", [])
    except (httpx.HTTPError, ValueError):
        print("Could not check your settings with Meta, so continuing without that check.")
        return None, None
    return app_id, next((h.get("callback_url") for h in hooks if h.get("object") == "whatsapp_business_account"), None)


def update_meta_address(settings, app_id, address, tries=6, wait=5):
    """Tell Meta the new tunnel address, so nobody has to paste it into the App Dashboard.
    Meta checks the address straight away by calling our webhook with the verify token. A brand-new
    tunnel address can take a few seconds to be reachable from the internet, so we try a few times."""
    print("Telling Meta the new address...")
    for attempt in range(tries):
        try:
            response = httpx.post(f"{GRAPH_URL}/{app_id}/subscriptions",
                                  headers={"Authorization": f"Bearer {app_token(app_id, settings)}"},
                                  data={"object": "whatsapp_business_account", "callback_url": address,
                                        "verify_token": settings["WHATSAPP_VERIFY_TOKEN"], "fields": "messages"},
                                  timeout=30)
            if response.is_success and response.json().get("success"):
                return True
            problem = f"HTTP {response.status_code}, {error_message(response)}"
        except (httpx.HTTPError, ValueError) as error:
            problem = type(error).__name__
        if attempt < tries - 1:
            time.sleep(wait)
    print(f"Meta did not accept the new address ({problem}).")
    return False


def error_message(response):
    """Meta's own short explanation of an error, without anything secret."""
    try:
        return response.json()["error"]["message"]
    except (ValueError, KeyError, TypeError):
        return "no details"


def tunnel_address(log_file):
    """The public address, once the tunnel is really connected."""
    text = log_file.read_text(encoding="utf-8", errors="ignore")
    found = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", text)
    return found[0] if found and "Registered tunnel connection" in text else None


def show_address(address):
    print("\nWhatsApp is running, but you need to give Meta the new address yourself:\n\n"
          f"  {address}\n\n"
          "  1. In Meta's App Dashboard, open Use cases > Customize > Configuration.\n"
          "  2. Paste the address as the Callback URL.\n"
          "  3. Type the verify token (WHATSAPP_VERIFY_TOKEN in your .env), then save.\n"
          "  4. Check that 'messages' is still subscribed.")


def wait_for(ready_check, processes, seconds, problem):
    """Wait until ready_check returns something, or stop if a program ends or time runs out."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        if any(p.poll() is not None for p in processes):
            break
        result = ready_check()
        if result:
            return result
        time.sleep(0.5)
    stop(problem)


def run_until_stopped(processes):
    """Wait until Ctrl+C is pressed or one of the programs ends."""
    try:
        while all(p.poll() is None for p in processes):
            time.sleep(0.5)
        if any(p.returncode for p in processes if p.poll() is not None):
            stop("It stopped unexpectedly. Read the lines above, then try the same command again.")
    except KeyboardInterrupt:
        pass
    finally:
        end(processes)
    print("\nStopped.")


def end(processes):
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        process.wait(timeout=10)


def cmd_site(words):
    """Start the demo website on this computer only. Nobody else on the network or the internet can open it."""
    if port_busy(SITE_PORT):
        stop(f"Something is already running at http://localhost:{SITE_PORT}, maybe the site in another window. Press Ctrl+C there, then try again.")
    print(f"The Atlas Hub website is starting at http://localhost:{SITE_PORT}\n"
          "Open that address in your browser. The first account you create becomes the admin.\n"
          "Press Ctrl+C here to stop it.\n")
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "web.app:app", "--app-dir", str(ROOT / "src"), "--host", "127.0.0.1",
                                "--port", str(SITE_PORT), "--no-access-log", "--log-level", "warning"], env=CHILD_ENV)
    try:
        wait_for(lambda: port_busy(SITE_PORT), [process], 60, "The website did not start. The reason should be in the lines above.")
        if "--no-browser" not in words:
            import webbrowser
            webbrowser.open(f"http://localhost:{SITE_PORT}")
    except SystemExit:
        end([process])
        raise
    run_until_stopped([process])


COMMANDS = {"list": cmd_list, "new": cmd_new, "import": cmd_import, "use": cmd_use, "check": cmd_check, "test": cmd_test, "chat": cmd_chat, "whatsapp": cmd_whatsapp, "site": cmd_site}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        COMMANDS[sys.argv[1]](sys.argv[2:])
    except KeyboardInterrupt:
        print("\nStopped.")
