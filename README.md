# Zim FAQ Bot

A proof-of-concept chatbot for **Mufaro Motors**, a fictional tuk-tuk and small-truck dealer in Harare. It answers customer questions from a one-page FAQ, in English or Shona. All prices and terms are samples.

## How it works

Everything about the business is in its folder in `clients/`: settings (`client.yaml`), knowledge (`faq.md`) and tests (`tests.yaml`). `ACTIVE_CLIENT` in `.env` picks the folder. The code in `src/` is the same for every business.

1. `src/ingest.py` cuts the client's `faq.md` at each `##` heading and stores the questions in ChromaDB.
2. `src/ask.py` has the LLM detect the language and write an English search query for each topic, finds the 5 closest FAQ answers per query, then replies in the customer's language. The translation step is there because the local search model barely understands Shona.
3. `src/app.py` is the Streamlit chat screen.

## Run it (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python -m streamlit run src\app.py
```

It needs an OpenAI key in the environment variable `OpenAI_Learn`. After changing the FAQ, restart the bot: the search index updates itself. Don't run the `Copy-Item` line if you already have a `.env`, because it would overwrite your settings.

## Test it

```powershell
.\.venv\Scripts\python tests\test_bot.py
```

Prints a pass/fail table, then every reply. The checks cover key facts only, so a Shona speaker should read the Shona replies.

## Use another model

The default is `gpt-4o`. In early trials `gpt-4o-mini` invented Shona words and got some facts wrong in Shona.

Copy `.env.example` to `.env` and change the values. Any provider with an OpenAI-compatible Chat Completions API should work.

## Known limits

- Shona replies deliberately mix in English: facts such as dates, documents and vehicle terms stay in English, because the model makes mistakes when it translates them.
- Each message is answered on its own: the bot does not remember earlier messages.
- It can offer a salesperson, but nothing hands the chat over to one yet.

## WhatsApp

`src/webhook.py` receives WhatsApp messages and sends the bot's replies. Setup steps are in `docs/whatsapp-plan.md`.

```powershell
.\.venv\Scripts\python -m uvicorn webhook:app --app-dir src --port 8000
.\.venv\Scripts\python tests\test_webhook.py
```

The first line starts it and needs the four `WHATSAPP_` settings in `.env`. The second tests it with fake messages and needs no Meta account.

## Next step

The bot answers on a WhatsApp test number, but only while the laptop, webhook and tunnel are running. Before real customers: a human handover, conversation memory, a long-lived access token and a permanent server.

The full story, with problems, fixes and ideas, is in `docs/build-log.md`.
