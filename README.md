# Zim FAQ Bot

A chatbot that answers customer questions from a business's FAQ, in a chat screen or on WhatsApp. One engine serves any business: everything specific to a business is in its own folder, a "client pack".

Two fictional sample clients are included:
- **Mufaro Motors**, a tuk-tuk and small-truck dealer in Harare (English and Shona)
- **Most Relocation**, a relocation consultancy in Kraków (English and Polish, strict mode)

## Guides

- [Quickstart](docs/QUICKSTART.md): the 5 commands used most
- [Demo website](docs/WEBSITE.md): sign up, set up a business, try it and connect channels in the browser
- [User guide](docs/USER-GUIDE.md): daily use, adding a client, secrets and troubleshooting
- [Client pack reference](docs/CLIENT-PACK-REFERENCE.md): every setting explained
- [WhatsApp setup](docs/whatsapp-plan.md): connecting a Meta test number
- [Build log](docs/build-log.md): how it was built, what went wrong and what comes next
- [Brief, Part 2](docs/brief-part-2.md): where things stand and the proposed next phases

## How it works

Everything about the business is in its folder in `clients/`: settings (`client.yaml`), knowledge (`faq.md`) and tests (`tests.yaml`). `ACTIVE_CLIENT` in `.env` picks the folder. The code in `engine/` is the same for every business.

1. `engine/src/ingest.py` cuts the client's `faq.md` at each `##` heading and stores the questions in ChromaDB.
2. `engine/src/ask.py` has the LLM detect the language and write an English search query for each topic, finds the 5 closest FAQ answers per query, then replies in the customer's language. The translation step is there because the local search model barely understands Shona.
3. `engine/src/app.py` is the Streamlit chat screen.

## Run it (Windows PowerShell)

Run every command from the `engine/` folder (`cd engine`). Client packs live in `clients/` at the top of the repo.

First time only. Skip the last line if you already have a `.env`, because it would overwrite your settings:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

It needs an OpenAI key in the environment variable `OpenAI_Learn`. After that, one script does everything:

| Command | What it does |
|---|---|
| `.\bot.ps1 list` | Shows all clients and which one is active |
| `.\bot.ps1 new <name>` | Creates a client from a few questions, or from a filled-in intake form with `-From` |
| `.\bot.ps1 import <name> <files>` | Turns a business's price list, menu or web page into FAQ questions |
| `.\bot.ps1 use <name>` | Switches to a client |
| `.\bot.ps1 check` | Looks for mistakes in the client's files |
| `.\bot.ps1 test` | Runs the client's tests and prints a pass/fail table |
| `.\bot.ps1 chat` | Opens the chat screen |
| `.\bot.ps1 whatsapp` | Starts WhatsApp and gives Meta the new address by itself |
| `.\bot.ps1 site` | Opens the demo website at http://localhost:8080 (see [WEBSITE.md](docs/WEBSITE.md)) |

The test checks cover key facts only, so a speaker should read the replies that are not in English.

## Use another model

The default is `gpt-4o`. In early trials `gpt-4o-mini` invented Shona words and got some facts wrong in Shona.

Copy `.env.example` to `.env` and change the values. Any provider with an OpenAI-compatible Chat Completions API should work.

## Known limits

- Mufaro's Shona replies deliberately mix in English: facts such as dates, documents and vehicle terms stay in English, because the model makes mistakes when it translates them.
- Each message is answered on its own: the bot does not remember earlier messages.
- It can offer a person, but nothing hands the chat over to one yet.

## WhatsApp

`engine/src/webhook.py` receives WhatsApp messages and sends the bot's replies. Setup steps are in `docs/whatsapp-plan.md`.

Start it with `.\bot.ps1 whatsapp`. One test number serves one client at a time: whichever is active.

These tests use fakes instead of Meta and the AI model, so they are free and need no accounts:

```powershell
.\.venv\Scripts\python tests\test_webhook.py
.\.venv\Scripts\python tests\test_meta_address.py
.\.venv\Scripts\python tests\test_onboard.py
.\.venv\Scripts\python tests\test_import.py
```

## Next step

The bot answers on a WhatsApp test number, but only while the laptop, webhook and tunnel are running. Before real customers: a human handover, conversation memory, a long-lived access token and a permanent server.
