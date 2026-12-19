# Build log: Zim FAQ Bot

Built 18 to 19 December 2026 by Hudson and Claude Code.

Sections 1 to 12 describe the first version, which only knew Mufaro Motors. Section 13 covers the split into an engine and client packs, which moved some files (for example `data/faq.md` is now `clients/mufaro-motors/faq.md`).

## 1. Summary

**Goal:** a bot that answers "Mari yei tuk-tuk?" or "How much is a tuk-tuk?" correctly, in the language of the question.

**Result:** it works in a Streamlit chat screen and on a WhatsApp test number. The last three runs of the bot tests scored 15/15, and the webhook tests scored 12/12.

**Five lessons that matter most**

1. **Shona search failed, but not for the obvious reason.** The LLM understood Shona well enough. The small local *search* model did not.
2. **Passing tests did not mean correct Shona.** One reply passed while seeming to say the shop opens on Sunday. Someone has to read the replies.
3. **Mixing in English beat better translation.** Harare customers are bilingual, so "new and run on petrol" is better than an invented Shona word. This was Hudson's idea.
4. **Exact package versions matter on this laptop.** Newer versions were blocked by Windows or broke other packages.
5. **Meta's dashboard can look finished when it isn't.** The app also had to be linked to the WhatsApp account, and nothing on screen said so.

## 2. How it works

```text
Customer message (Streamlit or WhatsApp)
  -> LLM call 1: detect the language, write English search queries
  -> ChromaDB: find the 5 closest FAQ answers per query
  -> LLM call 2: answer from those only, in the customer's language
  -> Reply
```

| File | Job |
|---|---|
| `data/faq.md` | The 16 questions and answers (fictional business) |
| `src/ingest.py` | Cuts the FAQ at `##` headings and stores it in ChromaDB |
| `src/ask.py` | Both prompts, the search and the answer |
| `src/app.py` | Streamlit chat screen |
| `src/webhook.py` | Receives WhatsApp messages and sends replies |
| `tests/test_bot.py` | 15 tests with the real model (costs a little per run) |
| `tests/test_webhook.py` | 12 tests with fake messages (free) |
| `docs/whatsapp-plan.md` | Meta setup, click by click |

## 3. What we did, in order

### Phase 1: the FAQ
- Read the existing `pdf-chatbot` code for reuse. That repo was never changed.
- Wrote 16 questions with sample prices, and checked the instalment maths.
- Left out a phone number on purpose, so "What is the owner's phone number?" works as a trap test.

### Phase 2: the bot
- Tested Shona search before writing the bot, because it was the riskiest part. It failed.
- Added the step that turns each question into English search queries.
- Tried 10 real questions and found wrong answers, then improved that step with worked examples. The right FAQ answer was then found 50 out of 50 times (10 questions, 5 runs each).
- Built the chat screen and checked it in a browser.

### Phase 3: the tests
- Switched from `gpt-4o-mini` to `gpt-4o`.
- Wrote 11 tests, then grew them to 15 with Hudson's Shona phrasings.
- Ran the suite several times in a row, because the model words its replies differently each time.
- Added the English fallback rule. Known Shona errors went from 2 in 50 replies to 0 in 50.

### Phase 4: WhatsApp
- Checked Meta's current docs and wrote the plan.
- Built the webhook and tested it with fake messages, then with the real bot and a stand-in for Meta.
- Opened a cloudflared tunnel, connected Meta, fixed the missing link, and got a real reply on WhatsApp.

## 4. Challenges and fixes

| Problem | Cause | Fix |
|---|---|---|
| ChromaDB would not load | Smart App Control blocked `grpcio` 1.86.1 | Used 1.85.4, which the PDF bot already runs. No security setting was changed |
| FAQ would not load into ChromaDB | `tokenizers` 1.0.0 doesn't work with ChromaDB 1.5.9 | Installed the exact versions from `pdf-chatbot` |
| "Munovhura nguva dzipi?" did not find the opening hours | `all-MiniLM-L6-v2` is mainly an English model | The LLM writes English search queries first |
| "Munounza kuBulawayo here?" got a wrong "no" | Translated as "do you have a branch?" instead of "do you deliver?" | Added worked examples to the search prompt |
| A question about price and EcoCash got half an answer | One search query for two topics | One query per topic |
| A Shona question got an English reply | The model had to guess the language while answering | The language is detected first and passed on |
| Shona replies had invented words and wrong facts (two guarantors, years instead of months) | `gpt-4o-mini` is weak in Shona | Switched to `gpt-4o` |
| `gpt-4o` still made errors ("nepombi" for petrol, "3 days" for 3 months) | It translated terms it doesn't know well | Facts stay in English, Shona holds the sentence together |
| "We don't sell motorbikes" when the FAQ doesn't say so | The model guessed | New rule: do not guess yes or no |
| Crash when several questions came at once | The code reopened the database for every message | Open it once and share it |
| Prices could display wrongly in Streamlit | Text between two `$` signs is shown as a maths formula | Escape the `$` signs |
| New tunnel address seemed dead | The laptop remembered an early "not found" lookup | Waited and tried again |
| WhatsApp messages never reached the bot | The app was not linked to the WhatsApp account | One API call to `subscribed_apps` |

**How we found the WhatsApp problem.** This is ordinary support troubleshooting, one hop at a time:

1. Was the webhook running and reachable? Yes.
2. Was the callback URL saved and **messages** subscribed? Yes.
3. Did Meta ever call us with a message? No. The tunnel's counter showed only our own checks and Meta's one-time check.
4. So the fault was inside Meta's setup. The list of linked apps did not include ours.

## 5. Decisions and why

| Decision | Why | Downside |
|---|---|---|
| Cut the FAQ at headings, not every 400 characters | Each question stays with its answer | Very long answers would need another approach |
| Two LLM calls per message | Shona search needs it | Slower, and costs more |
| `gpt-4o` as default | Clearly better Shona | Costs more per message |
| Exact versions in `requirements.txt` | Newer ones failed on this laptop | Updates must be done on purpose |
| cloudflared, not ngrok | Already installed, no account needed | The address changes at each restart |
| Check Meta's signature on every message | Strangers who find the address can't use the bot or spend OpenAI credit | None worth noting |
| Answer Meta first, write the reply after | Meta resends messages that don't get a quick 200 | A message is lost if the webhook stops halfway |

## 6. What we got wrong or could have done better

- **Tests passed wrong replies.** The first checks only looked for the right numbers, so a wrong sentence around them slipped through.
- **Some tests failed correct replies.** One asked about something the question never mentioned. Another used the LLM to detect the language and it guessed wrong, so it became a plain word check.
- **The webhook logs too little.** It doesn't record that Meta called, so we had to use the tunnel's counter. A line such as "received 1 message" (without the text or number) would have saved time.
- **Package versions should have been copied from the start.** Using the PDF bot's full version list first would have avoided two errors.
- **The FAQ may be too small to need search.** It is only about 700 words, so the whole FAQ could go into every prompt. That would remove the first LLM call and any chance of a missed answer. It wasn't tried, and it stops being practical as the FAQ grows.

## 7. Known limits

- **No human handover.** The bot offers a salesperson and the FAQ says to type "agent", but nobody is notified.
- **No memory.** "And the cargo one?" won't work.
- **Runs only while the laptop, webhook and tunnel are on.**
- **The Meta token expires within hours.** A new one means editing `.env` and restarting the webhook.
- **Some Shona is still odd** on questions without an example, such as late payments, warranty and test drives.
- **Duplicate protection resets** when the webhook restarts.
- **No backup.** The project is in git, but only on this laptop.
- **Not confirmed on real WhatsApp:** when this log was written, the webhook log showed one reply. The English, motorbike and voice note checks were not in it yet.

## 8. Improvements

**Before any real customer**
1. Handover to a person, for example a WhatsApp alert to the salesperson. Meta's policy also requires a clear way to reach a person.
2. Short conversation memory.
3. A permanent server and a long-lived "system user" token.
4. A check of privacy duties. Customer messages go to OpenAI and Meta, so find out what Zimbabwe's data protection law and the client require.
5. A limit on messages per person, to control cost.

**Useful next**
- Push the project to a private GitHub repo as a backup.
- Log each message received, without its content.
- Measure the cost per message. We never did, and you need it to set a price.
- Try the whole FAQ in the prompt and compare accuracy, speed and cost.
- Add Shona examples approved by Hudson for the weak questions.
- List the questions the bot couldn't answer, so the FAQ improves over time.

## 9. Opportunities

These are ideas, not proven demand.

- **Local-language quality could be the selling point.** The hard part was not the chatbot. It was getting Shona right, which takes a Shona speaker. That is harder to copy than the code.
- **The same code can serve other businesses.** A new FAQ, business name and test questions cover most of the change: schools, clinics, hardware shops, car dealers.
- **The model can be swapped.** `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY_VAR` point the bot at another provider that offers the same type of API. Only OpenAI has been tested.
- **Unanswered questions are useful to the owner.** A weekly "what customers asked that we couldn't answer" report could be a paid extra.
- **Good portfolio material.** It shows API integration, webhooks, signature checks, testing and step-by-step troubleshooting, which fits the automation and integration career goal.

**Cheapest next step:** show the demo on a phone to two or three Harare business owners, and ask what they would pay and what is missing.

## 10. Costs and rules to remember

Checked on 19 December 2026. Check again before relying on them.

- Meta gives each business number [1,000 free service messages a month](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing), then charges.
- The bot can reply freely for 24 hours after the customer's last message. After that, only templates approved by Meta can be sent.
- [News reports](https://techcrunch.com/2025/10/18/whatssapp-changes-its-terms-to-bar-general-purpose-chatbots-from-its-platform) say Meta bans general-purpose chatbots but not customer service bots. Meta's own terms page would not load, so this is not confirmed at the source.
- Automated replies need [a clear way to reach a person](https://whatsappbusiness.com/policy/).

## 11. How to do it again

> These are the steps for the first version. Use `.\bot.ps1` now: see [USER-GUIDE.md](USER-GUIDE.md).

### Set up from scratch

From the `zim-faq-bot` folder, with an OpenAI key in the environment variable `OpenAI_Learn`:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python src\ingest.py
.\.venv\Scripts\python tests\test_bot.py
.\.venv\Scripts\python -m streamlit run src\app.py
```

### Start WhatsApp again after a restart

1. In `.env`, replace `WHATSAPP_TOKEN` with a new token from **API Setup**.
2. Start the webhook:

   ```powershell
   .\.venv\Scripts\python -m uvicorn webhook:app --app-dir src --port 8000
   ```

3. In a second window, start the tunnel:

   ```powershell
   cloudflared tunnel --url http://localhost:8000
   ```

4. In Meta's **Configuration** page, paste the new address followed by `/webhook`, type the verify token and save.
5. Check that **messages** is still subscribed. The app should still be linked to the WhatsApp account.

For a new Meta app, follow `whatsapp-plan.md` from Step 1, including the link in Step 5.

### Make a bot for another business

See section 13. This no longer needs code changes.

## 12. Words worth knowing

| Word | Simple meaning |
|---|---|
| RAG | Look up the right page first, then answer from it. An open-book exam |
| Embedding | Text turned into numbers, so a computer can compare meaning |
| Webhook | Meta rings your doorbell when a message arrives, so you don't keep checking |
| Tunnel | A temporary public address that leads to your laptop |
| HMAC signature | A wax seal: it shows who sent the message and that nobody changed it |
| Prompt injection | A customer message that tries to give the bot new orders |
| Regression test | A check you rerun after each change, to see that old things still work |

## 13. Engine and client packs

**Goal:** switch the bot to another business by choosing a folder, not by editing code.

### Phase 1: plan
Listed everything specific to Mufaro Motors. Most of it was in the two prompts in `ask.py`.

### Phase 2: the split
- Everything about Mufaro Motors moved to `clients/mufaro-motors/`: `client.yaml`, `faq.md` and `tests.yaml`.
- `ACTIVE_CLIENT` in `.env` picks the business. Each client has its own search index.
- `src/client.py` loads the pack and `src/prompts.py` builds the prompts from it.
- The index rebuilds itself when the FAQ changes, so it can't go stale.

**Did Mufaro change?** No. The prompts and FAQ text sent to the model for 13 sample messages (26 requests) are identical, character for character.

| | Before | After |
|---|---|---|
| Requests to the model | 26 | 26 identical |
| Bot tests, 3 runs | 15, 15, 15 of 15 | 15, 14, 15 of 15 |
| Bot tests, 3 more runs after fixing the check | | 15, 15, 15 of 15 |
| Webhook tests | 12 of 12 | 12 of 12 |

The one failure was the test's word list: a correct reply used "Dzese dziri", which the list didn't know. Those words were added.

**Strict mode:** the first LLM call marks each message as "personal" or "general". For personal ones, the code sends the client's fixed handover text and the model never writes an answer. The same text is sent when the FAQ has no answer. The marking is done by a model, so it can still be wrong sometimes.

**Problem found:** a `?` inside square brackets breaks a YAML file. Client packs therefore use one item per line for questions.

**Decision:** Mufaro has no `currency` setting. Its FAQ already says USD, and adding the setting would have changed the prompt.

### Phase 3: simple commands
- `bot.ps1` is the only command needed: `list`, `new`, `use`, `check`, `test`, `chat` and `whatsapp`. The logic is in `src/manage.py`.
- `clients/_template/` is the starting point for a new client. `src/packs.py` finds mistakes in a pack and explains them in plain English.
- `use` refuses a pack with mistakes and keeps the old client active. It changes only the `ACTIVE_CLIENT` line in `.env`.
- `whatsapp` checks the Meta token first, starts the webhook and the tunnel, and prints the new address if Meta has a different one.
- The webhook now prints "Message received", which was missing when we searched for the lost messages in Phase 4 of the first version.
- The chat screen now opens only on this laptop. Before, others on the same Wi-Fi could reach it.

**Tested:** every command, 13 typical editing mistakes, both PowerShell 7 and Windows PowerShell 5.1, and starting and stopping the chat and WhatsApp. Mufaro's requests to the model are still identical to the first version.

**Found while testing:** the Meta token had expired, as expected. The `whatsapp` command noticed and said how to replace it.

**Not tested:** pressing Ctrl+C by hand (it was simulated), and a real WhatsApp message through the new command, which needs a new token.

### Phase 4: second client, Most Relocation
A fictional consultancy in Kraków, in English and Polish, with strict mode on. It was created with `.\bot.ps1 new` and filled in by editing its three files.

**Did it need code changes?** Only one. Switching and the new languages needed none, but strict mode had a gap: once the bot refused in its own words and offered to "connect you", which it can't do. Now every refusal in strict mode sends the fixed handover text.

| Check | Result |
|---|---|
| Most Relocation's 8 tests, first try (3 runs) | 6, 7, 7 of 8 |
| After the fixes (3 runs, then 2 more while switching) | 8 of 8 each time |
| 12 other questions about a person's own case, 3 times each | 36 of 36 handed over |
| 12 other general questions, 3 times each | 33 of 36 answered |
| Mufaro's 15 tests, twice while switching | 15 of 15 each time |
| Mufaro's requests to the model | Still identical to the first version |

- **Being safe costs some answers.** Strict mode first handed over harmless questions such as "What should I bring to the first meeting?". Adding examples to the pack fixed that, without code. It still hands over "Do you guarantee I will get a permit?", although the FAQ answers it. We left that, because handing over is the safe choice.
- **The two groups of 12 questions are a small sample,** and one wording was used to improve the examples. Strict mode lowers the risk of wrong advice. It does not remove it.
- **Shona and German questions got a Polish reply.** A note in the pack now tells the bot to use English for languages it doesn't support. The first wording still failed for one German sentence, so the note now names example languages. Checked with German, French, Shona, Spanish and Ukrainian.
- **Both clients tested against each other's questions.** Each answered only about its own business.

### Phase 5: guides
- Wrote `QUICKSTART.md`, `USER-GUIDE.md` and `CLIENT-PACK-REFERENCE.md`, and pointed the README to them.
- **Checked against the code:** every field is in the reference with the right required/optional label, the YAML examples are valid, and all links and commands exist.
- **Followed the "Add a new client" steps** with a practice client, "Mutare Hardware". It worked without code changes and passed 4 of 4 tests. It was then deleted.
- **Tried the rollback commands** on a throwaway copy of the project.
- **Found while writing:** `personal: "no"` in quotes would have counted as yes. `check` now reports it.
- Each phase is committed and has a git tag, so it's possible to go back: `v1-mufaro-only`, `phase-2`, `phase-3`, `phase-4` and `phase-5`.

### What is still open
1. A real WhatsApp message through `bot.ps1 whatsapp`, and one as Most Relocation. Both need a new Meta token.
2. A fluent speaker's check of the Shona and Polish replies.
3. The handover to a person, conversation memory and a permanent server (section 8).
4. Ndebele is not supported. A Ndebele message could get a Shona reply (not tested).

The proposed next phases are in [brief-part-2.md](brief-part-2.md).
