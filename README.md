# Zim FAQ Bot

A proof-of-concept chatbot for **Mufaro Motors**, a fictional tuk-tuk and small-truck dealer in Harare. It answers customer questions from a one-page FAQ, in English or Shona. All prices and terms are samples.

## How it works

Everything about the business is in its folder in `clients/`: settings (`client.yaml`), knowledge (`faq.md`) and tests (`tests.yaml`). `ACTIVE_CLIENT` in `.env` picks the folder. The code in `src/` is the same for every business.

1. `src/ingest.py` cuts the client's `faq.md` at each `##` heading and stores the questions in ChromaDB.
2. `src/ask.py` has the LLM detect the language and write an English search query for each topic, finds the 5 closest FAQ answers per query, then replies in the customer's language. The translation step is there because the local search model barely understands Shona.
3. `src/app.py` is the Streamlit chat screen.

## Run it (Windows PowerShell)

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
| `.\bot.ps1 new <name>` | Creates a client from the template |
| `.\bot.ps1 use <name>` | Switches to a client |
| `.\bot.ps1 check` | Looks for mistakes in the client's files |
| `.\bot.ps1 test` | Runs the client's tests and prints a pass/fail table |
| `.\bot.ps1 chat` | Opens the chat screen |
| `.\bot.ps1 whatsapp` | Starts WhatsApp and prints the address Meta needs |

The test checks cover key facts only, so a speaker should read the replies that are not in English.

## Use another model

The default is `gpt-4o`. In early trials `gpt-4o-mini` invented Shona words and got some facts wrong in Shona.

Copy `.env.example` to `.env` and change the values. Any provider with an OpenAI-compatible Chat Completions API should work.

## Known limits

- Shona replies deliberately mix in English: facts such as dates, documents and vehicle terms stay in English, because the model makes mistakes when it translates them.
- Each message is answered on its own: the bot does not remember earlier messages.
- It can offer a salesperson, but nothing hands the chat over to one yet.

## WhatsApp

`src/webhook.py` receives WhatsApp messages and sends the bot's replies. Setup steps are in `docs/whatsapp-plan.md`.

Start it with `.\bot.ps1 whatsapp`. One test number serves one client at a time: whichever is active.

The webhook's own tests use fake messages and need no Meta account:

```powershell
.\.venv\Scripts\python tests\test_webhook.py
```

## Next step

The bot answers on a WhatsApp test number, but only while the laptop, webhook and tunnel are running. Before real customers: a human handover, conversation memory, a long-lived access token and a permanent server.

The full story, with problems, fixes and ideas, is in `docs/build-log.md`.
