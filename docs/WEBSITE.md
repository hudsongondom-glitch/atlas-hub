# The demo website

A small website that runs on your laptop, so you can go through Atlas Hub the way a shop owner would: read what it is, create an account, set up the business, try the assistant, connect channels and see what it did. Nothing is public: only your own computer can open it.

## Start it

In PowerShell, in the `engine` folder:

```powershell
.\bot.ps1 site
```

Your browser opens at **http://localhost:8080**. Press **Ctrl+C** in PowerShell to stop it.

- **The first account you create is the admin** (you). It can see every business, including the ones made with `bot.ps1`, on the **Admin** page.
- It is free to run. Only these use the AI model and cost a little, like `bot.ps1 chat` and `import` already do: a chat reply (home page demo, Try page, demo phone, website bubble) and reading documents.
- Accounts, connector status and activity counts are kept in `engine\db\site.sqlite3` (git ignores the `db` folder). Delete that file to start again with no accounts.

## What is on it

| Page | What it is for |
|---|---|
| Home, How it works, Help | What a business owner reads before signing up. The home page has a live demo with Mufaro Motors. |
| Sign up, Sign in | Name, email and password. Nothing is emailed. |
| Set up your business | A 6-step wizard with the same questions as `bot.ps1 new`. Opening hours are picked per day. You can also upload a filled-in intake form, and check the answers before anything is created. |
| Add documents | Upload a price list, menu, Word file or web address. You get the new questions with tick boxes, and only ticked ones are added. Same as `bot.ps1 import`. |
| Try your assistant | Chat with the business's own assistant before any customer does. |
| Knowledge | Every question and answer in `faq.md`: search, edit, delete or add. |
| Connectors | One card per channel, each with a status: Off, Testing or Live. |
| Activity | Messages answered, after hours, passed to staff, per day and per channel, and an estimate of staff time saved. |
| Opening hours | Used to decide which messages came in after hours. |
| Admin | Every business, owner, problems, channels and numbers. |

The wizard writes the same `client.yaml`, `faq.md` and `tests.yaml` as `bot.ps1 new`, into `clients\<name>`. So `bot.ps1 check`, `test`, `chat` and `whatsapp` all work on businesses made on the website, and the other way round.

## The connectors

| Connector | Status | What it needs |
|---|---|---|
| WhatsApp (demo phone) | Testing | Nothing. A pretend WhatsApp chat on the screen, to show an owner what customers will see. |
| WhatsApp (real test number) | Live | The 4 Meta settings from [whatsapp-plan.md](whatsapp-plan.md). The page writes them to `engine\.env` only, tests them with Meta (free), and switches the test number to this business. Then run `.\bot.ps1 whatsapp` as before. |
| Website chat bubble | Live | Nothing. Gives a one-line `<script>` for the business's own website, and a sample page to see it. Works only while your laptop runs the site. |
| Facebook Messenger, Instagram, SMS | Coming soon | Shown so owners see what is planned. |

**Add a connector:** make a new file in `engine\src\web\connectors\` with a class like `webchat.py`, and add it to `ALL` in `__init__.py`. The Connectors page, the status lights and the setup page come from its `name`, `summary`, `fields`, `save`, `test`, `turn_on` and `turn_off`.

## Privacy

- Activity is counted only. Customers' phone numbers and what they wrote are never stored.
- Passwords are stored scrambled with bcrypt. Sign-in uses a signed cookie that only this site can make.
- WhatsApp tokens and secrets are only in `engine\.env`, never in the database, the repository or on any page.

## Test it like a customer

Do this once yourself, then with your brother or a real shop owner. Write down every moment someone hesitates or asks a question: that is what to fix next.

1. Open the home page. Can you say in one sentence what Atlas Hub does? Try the Mufaro demo in English and Shona.
2. Sign up. Time it from here.
3. Go through the wizard for a real business you know. Was any question unclear? Did the check page show everything right?
4. Upload a real price list (PDF or Word). Are the suggested questions correct? Untick one and correct another.
5. On Try your assistant: ask a price, the Sunday hours, a discount (it should pass you to a person) and something rude.
6. Fix one answer on Knowledge and ask again. Does it use the new answer?
7. Switch on the demo phone and hand it to someone: does it feel like WhatsApp?
8. Switch on the website bubble and open the sample page.
9. Stop the clock. How long did it take? (The home page promises about 5 minutes for the questions.)
10. Set opening hours, then look at Activity and the Admin page.

## Limits of this demo

- It runs only on your laptop. Putting it online needs a server and a domain, which cost money: that is a separate decision.
- Meta's free test number serves one business at a time, and only while `.\bot.ps1 whatsapp` runs.
- "Passed to a person" is a guess for businesses without strict mode: it looks for the handover person's role in the reply.
- There is no password reset and no email. To reset, delete the account's row or the whole `site.sqlite3`.
