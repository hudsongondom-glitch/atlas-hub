# User guide

**Contents**
1. [The idea](#1-the-idea)
2. [Day to day](#2-day-to-day)
3. [Add a new client](#3-add-a-new-client)
4. [Update an FAQ or a price](#4-update-an-faq-or-a-price)
5. [WhatsApp: one client at a time](#5-whatsapp-one-client-at-a-time)
6. [Where secrets live](#6-where-secrets-live)
7. [Save your work and go back](#7-save-your-work-and-go-back)
8. [Troubleshooting](#8-troubleshooting)

Run every command in PowerShell, inside the `zim-faq-bot` folder.

## 1. The idea

Think of a game console. The **engine** is the console: it knows how to search, answer, chat and use WhatsApp, and it is the same for everyone. A **client pack** is the game you put in: one folder with everything about one business. Change the pack, and the same console plays a different game.

```text
   clients/mufaro-motors    \
                             >--  ENGINE  -->  chat screen or WhatsApp
   clients/most-relocation  /
                 (only the active pack is plugged in)
```

Each pack has three files:

| File | What it holds |
|---|---|
| `faq.md` | What the bot knows: questions and answers |
| `client.yaml` | How it behaves: name, languages, tone, handover wording |
| `tests.yaml` | Questions that check it answers correctly |

## 2. Day to day

**Start the chat screen**

```powershell
.\bot.ps1 chat
```

Your browser opens http://localhost:8501. Only your laptop can open it. Press **Ctrl+C** in PowerShell to stop.

**Switch clients**

1. Stop the chat or WhatsApp with **Ctrl+C**. A running bot keeps its old client.
2. Switch:

   ```powershell
   .\bot.ps1 use most-relocation
   ```

3. Start the chat or WhatsApp again.

**Start WhatsApp**

```powershell
.\bot.ps1 whatsapp
```

1. If it says your token has expired, see [Token expired](#token-expired).
2. It gives Meta the new tunnel address by itself and says `Meta now sends messages to the new address`. If Meta refuses, it prints the address and the steps to paste it in by hand.
3. Leave the window open. You'll see `Message received` and `Reply sent` as people write.
4. Press **Ctrl+C** to stop.

## 3. Add a new client

From "I just met a business owner" to "it answers on WhatsApp".

### Step 1: collect the information

Take this checklist to the meeting.

**The business**
- [ ] Business name, and what it does in one sentence
- [ ] Address, opening hours and public holidays
- [ ] Which languages do customers write in? Do they mix them?

**What customers ask**
- [ ] The 10 to 15 questions they get most often. Ask to see recent WhatsApp chats, with names and numbers hidden
- [ ] Prices, and how often they change
- [ ] Ways to pay, deposits and payment plans
- [ ] Delivery, warranty, returns and cancellations

**Limits**
- [ ] What must the bot **never** answer? For example legal, medical or money advice, or discounts
- [ ] Who takes over when the bot can't answer? How does the customer reach them, and at what hours?

**Agreement**
- [ ] Who checks that the answers are correct, and who tells you when something changes?
- [ ] May customer messages be processed by outside AI and messaging companies (OpenAI and Meta)? Check the local privacy rules before using real customers
- [ ] How will you both know it works? For example "answers 8 out of 10 questions without help"

### Step 2: create the pack

Pick one of these. Both write `client.yaml`, `faq.md` and `tests.yaml` for you, so you never edit YAML by hand.

**A. Answer the questions on screen** (best when you have the answers in front of you). Use a short name without spaces:

```powershell
.\bot.ps1 new mutare-hardware
```

It asks about 15 plain questions, such as opening hours, prices and who takes over. Press Enter to skip an optional one. Nothing is created until the last answer, so Ctrl+C is always safe.

**B. Send the business the intake form** (best when someone else collects the answers, for example in Harare). Send them [intake-form.txt](intake-form.txt), let them write the answers under each `[heading]`, then:

```powershell
.\bot.ps1 new mutare-hardware -From C:\path\to\their-form.txt
```

Want to see it work first? Try the made-up shop in [examples/harare-hardware-form.txt](examples/harare-hardware-form.txt).

Prefer the old way, filling in the template by hand? Add `-Blank`.

### Step 2b (optional): add facts from their documents

Got a price list, menu, flyer or website from the business? Let the AI turn it into FAQ questions:

```powershell
.\bot.ps1 import mutare-hardware C:\Downloads\price-list.pdf https://mutarehardware.co.zw
```

- It reads PDF, Word (.docx), .txt, .md, .csv and .html files, and web pages. For Excel, save as CSV first. Scans and photos have no text to read, so type the important parts into a .txt file.
- It shows the new questions and asks before adding them to `faq.md`. Press Enter to keep them in `faq-import.md` instead, to edit first.
- It skips questions `faq.md` already has, so you can run it again when prices change.
- It uses the AI model from `.env` once, which costs a little. **Check every price and number it writes**: the AI can make mistakes.
- Updated an older copy of the bot? Run `.\.venv\Scripts\python -m pip install -r requirements.txt` once, to add the PDF reader.

### Step 3: read what it made

Open the folder and read `faq.md` once. Correct anything that sounds wrong and add questions the shop gets often.

```powershell
explorer clients\mutare-hardware
```

- **More than one language?** `tests.yaml` only has English questions. Add 2 or 3 in each other language. In strict mode, also write the handover message in each language in `client.yaml` (`check` tells you which).
- Every setting is explained in [CLIENT-PACK-REFERENCE.md](CLIENT-PACK-REFERENCE.md). Your original answers are kept in `intake.txt`.

### Step 4: check it

```powershell
.\bot.ps1 check mutare-hardware
```

Fix what it lists, and repeat until it says the client is ready.

### Step 5: switch to it and test it

```powershell
.\bot.ps1 use mutare-hardware
```

```powershell
.\bot.ps1 test
```

Run the tests **three times**, because replies vary a little. Then read the replies yourself. A test can pass while the sentence is wrong.

### Step 6: have a person check the language

Ask a fluent speaker to read the replies that are not in English. If the bot invents words, do what worked for Shona: use `language_notes` to keep difficult words in English.

### Step 7: let the owner try it

Use `.\bot.ps1 chat` and let the owner type. Write down every question it can't answer, then add those to the FAQ.

### Step 8: put it on WhatsApp

```powershell
.\bot.ps1 whatsapp
```

Your Meta test number now answers as this client. It only works with phones you have added in Meta's **API Setup** page, so add the owner's phone there first, with their permission.

### Step 9: save your work

See [section 7](#7-save-your-work-and-go-back).

## 4. Update an FAQ or a price

1. Open `clients\<name>\faq.md`, change the text and save.
2. If a price changed, look for the old price in `tests.yaml` too.
3. Run these:

   ```powershell
   .\bot.ps1 check
   ```

   ```powershell
   .\bot.ps1 test
   ```

4. If the chat or WhatsApp is running, stop it with **Ctrl+C** and start it again. The search index updates itself.

`check` and `test` use the active client. Run `.\bot.ps1 list` if you're not sure which one that is.

## 5. WhatsApp: one client at a time

You have **one** test number, so it can only be one business at a time: whichever client is active when you start WhatsApp. It's like one phone with one SIM card. That is fine for demos.

| | Now (demo) | A real client |
|---|---|---|
| Number | Meta's shared test number | Their own WhatsApp Business number |
| Who can write | Only phones you added | Anyone |
| Where it runs | Your laptop, while it's on | A server that is always on |
| Meta token | A permanent "system user" token (see [Get a token that never expires](#get-a-token-that-never-expires)) | A system user token in the client's own Meta business |
| Clients | One at a time | One running bot per client, each with its own number and secrets |
| Reaching a person | The bot only gives contact details or offers help | The handover must really work. Meta's policy requires it |

The real setup is **not built yet**. Ask Claude to plan it when you have a paying client.

## 6. Where secrets live

A secret is anything that lets someone else spend your money or act as you, such as a key, token or password.

| Secret | Where it lives |
|---|---|
| OpenAI key | A Windows environment variable called `OpenAI_Learn` |
| The four `WHATSAPP_` values | The file `.env` |

The exact path of the `.env` file:

```text
C:\Users\hudso\Documents\GitHub\05-Learning-Development\Sandbox\zim-faq-bot\.env
```

**What's the difference?** A Windows environment variable is like a key on your own key ring: every program you start can use it. `.env` is like a key kept in one drawer: only this project uses it. Git ignores `.env`, so it isn't saved in your project history.

- **Open `.env`:** `notepad .env`
- **Check that the OpenAI key is set, without showing it:** this should print `True`:

  ```powershell
  [bool]$env:OpenAI_Learn
  ```

- **Change the OpenAI key:** press the Windows key, search for **Edit environment variables for your account**, and edit `OpenAI_Learn`. Then open a new PowerShell window.

**Never put these in a client folder, a document or a chat:**
- Keys, tokens, app secrets or passwords
- Real customers' names, phone numbers or messages
- Anything the owner told you in confidence

`.\bot.ps1 check` warns you if it spots an OpenAI key or a Meta token in a pack. It can't recognise every kind of secret.

## 7. Save your work and go back

Git keeps snapshots of the project on your laptop, like save points in a game. `.env` is not part of them.

**Save a snapshot** after a change that works:

```powershell
git add -A
```

```powershell
git commit -m "Update Mufaro prices"
```

**Undo edits you haven't saved as a snapshot,** for one client. This permanently deletes those edits:

```powershell
git restore clients/mufaro-motors
```

**Look at an older phase.** Save a snapshot of your current work first.

```powershell
git switch --detach phase-4
```

**Come back to the newest version:**

```powershell
git switch main
```

| Marker | What it is |
|---|---|
| `v1-mufaro-only` | The first version, before client packs |
| `phase-2` | Engine and client packs |
| `phase-3` | `bot.ps1` |
| `phase-4` | Second client |
| `phase-5` | These guides |

If you want to go back to an older phase for good, ask Claude to do it, so no work is lost.

## 8. Troubleshooting

Start with `.\bot.ps1 check`. It finds most problems in a client's files.

### No WhatsApp reply

Look at the window where `.\bot.ps1 whatsapp` is running, then send a new message.

| What you see | What it means | What to do |
|---|---|---|
| The window is closed | The bot is off | Run `.\bot.ps1 whatsapp` |
| Nothing new appears | Meta isn't reaching the bot | Do the four checks below |
| `Message received`, then `Meta refused the reply: HTTP 401` | The token has expired | See [Token expired](#token-expired) |
| `Message received`, then `Meta refused the reply` with another number | Meta blocked the reply | Check that your phone is added in **API Setup** |
| `The bot failed` | The AI part had a problem | Check your internet and your OpenAI credit, then run `.\bot.ps1 test` |
| `Reply sent` | Meta accepted it | Check the phone's internet, and that you're in the right chat |

If nothing new appears, check these in order:
1. Did the window say `Meta now sends messages to the new address`? If not, see [Tunnel address changed](#tunnel-address-changed).
2. Is **messages** still subscribed on Meta's **Configuration** page?
3. Did you write to the test number, from a phone you added?
4. Is this a new Meta app? Then it must be linked to the WhatsApp account. See Step 5 in [whatsapp-plan.md](whatsapp-plan.md).

### Token expired

The test token from **API Setup** stops working after a few hours to a day. The fix is to switch once to a token that never expires.

### Get a token that never expires

A **system user** is a robot account in your Meta business. Its token doesn't log out, so you set it once. It's free.

1. Open [Meta Business Settings](https://business.facebook.com/settings) and pick the business that owns your app.
2. Go to **Users > System users** and click **Add**. Give it a name such as `atlas-bot` and the **Admin** role.
3. Select it, click **Assign assets**, and give it **full control** of:
   - your app (under **Apps**)
   - your WhatsApp account (under **WhatsApp accounts**)
4. Click **Generate token**. Pick your app, set **Token expiration** to **Never**, and tick these two permissions:
   - `whatsapp_business_messaging` (send replies)
   - `whatsapp_business_management` (manage the account)
5. Copy the token straight away. Meta shows it only once.
6. Run `notepad .env`, replace the text after `WHATSAPP_TOKEN=`, and save.
7. Stop WhatsApp with **Ctrl+C** and start it again.

Treat this token like a password: it never expires, so anyone who has it can send messages as your business. Keep it only in `.env`. If it ever leaks, open the system user and click **Revoke tokens**, then make a new one.

If you can't make a system user yet, the short fix still works: in **API Setup**, click **Generate access token** and paste it into `.env` as above.

### Tunnel address changed

The free tunnel gets a new address **every time** you start WhatsApp. `.\bot.ps1 whatsapp` normally gives it to Meta by itself, using the app secret and verify token in `.env`. Only if it says `Meta did not accept the new address` do you need to do it by hand:

1. Copy the address printed by `.\bot.ps1 whatsapp`.
2. In Meta, open **Use cases > Customize > Configuration**.
3. Paste it as the **Callback URL**, type your verify token and save.

Tip: leave WhatsApp running while you test, so the address stays the same.

### The wrong client is answering

1. Run `.\bot.ps1 list` and look for the `*`.
2. Switch with `.\bot.ps1 use <name>`.
3. Stop the chat or WhatsApp with **Ctrl+C** and start it again. A running bot keeps its old client.

### Tests are failing

1. Run `.\bot.ps1 test` again. Replies vary, so one failure may be chance.
2. Read the reply above the `FAILED` line.
   - **The reply is wrong:** make the answer in `faq.md` clearer.
   - **The reply is right:** the test is too strict. Change it in `tests.yaml`.
   - **The bot didn't find the answer:** add a search example in `client.yaml`.
   - **Strict mode hands over a harmless question:** add a similar question as a search example with `personal: false`.
3. Don't loosen a test just to make it pass. First decide whether a customer would be happy with the reply.

### `bot.ps1` won't run

- **"not recognized"**: you're in the wrong folder. Use the `cd` line in [QUICKSTART.md](QUICKSTART.md), and type the `.\` at the start.
- **"running scripts is disabled"**: Windows is blocking scripts. Ask Claude before changing any security setting.
