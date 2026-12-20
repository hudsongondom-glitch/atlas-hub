# Phase 4 plan: WhatsApp test number

> **Use this for the first-time Meta setup (Steps 1, 2 and 5).** To start the webhook and tunnel, run `.\bot.ps1 whatsapp` instead of the separate commands below. For daily use, see [USER-GUIDE.md](USER-GUIDE.md).

Checked against Meta's docs on 2026-12-19. Step 3 is built and tested with fake messages. Connected on 2026-12-19: a real WhatsApp message got a reply.

**Done means:** you send "Imarii tuk-tuk?" from your own WhatsApp to the test number and get the right answer back.

## How it works

Your phone -> WhatsApp -> Meta -> tunnel -> webhook on your laptop -> `answer()` in `ask.py` -> Meta -> your phone

- A **webhook** is a web address that Meta calls each time a message arrives.
- A **tunnel** gives your laptop a temporary public HTTPS address, so Meta can reach it.
- The bot only replies while your laptop, the webhook and the tunnel are all running.

## Step 1 (you): create the Meta app

1. Register as a developer: <https://developers.facebook.com/async/registration/>
2. Open <https://developers.facebook.com/apps> and click **Create App**.
3. Enter an app name and email. Choose the use case **Connect with customers through WhatsApp**, then **Next**.
4. Select or create a business portfolio, click **Next**, then **Create app**.
5. On the **Quickstart** page, click **Start using the API**. This opens **API Setup**.
6. If asked, connect or create a WhatsApp Business account. Meta creates the test number for you.
7. Add your own phone as the **To** number and confirm it if asked.
8. Click **Generate access token**, then **Send message**.

**Checkpoint:** the test message arrives on your phone. Stop here if it doesn't.

## Step 2 (you): store four values

Put them in `zim-faq-bot\.env`, which git ignores. Never paste them into the chat.

| Name | Where it comes from |
|---|---|
| `WHATSAPP_TOKEN` | The access token from **API Setup** |
| `WHATSAPP_PHONE_NUMBER_ID` | **API Setup**. This is the ID, not the phone number |
| `WHATSAPP_APP_SECRET` | The app's basic settings page, **App secret** |
| `WHATSAPP_VERIFY_TOKEN` | Any long random text you make up |

The token from API Setup expires within hours. If replies stop with a 401 error, generate a new one. A longer-lived "system user" token can wait until the demo works.

## Step 3 (Claude): build the webhook (done)

One new file, `src/webhook.py`, using FastAPI (a small Python library for web endpoints):

- **GET `/webhook`:** checks the verify token and returns Meta's challenge value.
- **POST `/webhook`:**
  - Checks Meta's signature (`X-Hub-Signature-256`, made with the app secret), so strangers who find the address can't use the bot.
  - Answers Meta with 200 straight away, then works on the reply in the background. Meta resends messages that don't get a 200.
  - Ignores message IDs it has already handled, so nobody gets the same reply twice.
  - Ignores delivery and read updates. For voice notes and pictures, asks the customer to type instead.
  - Calls `answer()` and sends the reply through the Cloud API.

Also: add `fastapi` to `requirements.txt`, add the four names without values to `.env.example`, and test everything with fake Meta messages before connecting the real one.

## Step 4 (both): open the tunnel

| | cloudflared (recommended for the first try) | ngrok |
|---|---|---|
| Setup | Already installed on this laptop | Install, plus a free account |
| Address | Changes at each restart (`bot.ps1 whatsapp` updates Meta for you) | Stays the same |

```powershell
cloudflared tunnel --url http://localhost:8000
```

Only run the tunnel while testing. If the changing address gets annoying, switch to ngrok.

## Step 5 (you): connect Meta to the webhook

Start the webhook and the tunnel first, because Meta checks the address when you save it.

From the `zim-faq-bot` folder:

```powershell
.\.venv\Scripts\python -m uvicorn webhook:app --app-dir src --port 8000
```

1. In the App Dashboard, go to **Use cases > Customize > Configuration** (in some apps: **WhatsApp > Configuration**).
2. **Callback URL:** the tunnel address followed by `/webhook`.
3. **Verify token:** the same text as `WHATSAPP_VERIFY_TOKEN`.
4. Save, then subscribe to the **messages** field.
5. Link the app to the WhatsApp account. The dashboard did not do this for us, and no messages arrived until it was done. It is one API call, with the access token as a Bearer token and the account ID from **API Setup**:

   `POST https://graph.facebook.com/v27.0/<WhatsApp account ID>/subscribed_apps`

   A GET to the same address lists the linked apps.

## Step 6 (both): test from your phone

1. "Imarii tuk-tuk?" gets the prices, in Shona.
2. "How much is a tuk-tuk?" gets the prices, in English.
3. "Do you sell motorbikes?" gets the salesperson reply.
4. A voice note gets the "please type" reply.

## If messages don't arrive

This is the most likely problem. Check in this order:

1. Is the webhook running, and does the tunnel address in Meta match the current one?
2. Is the **messages** field subscribed?
3. Is the app in Dev mode? Meta says some webhooks are not sent in Dev mode, but not which ones.
4. Is the app linked to the WhatsApp account (Step 5, point 5)? This was the cause on our first try.

## Costs and rules

- **Replies:** since 1 October 2026, Meta gives each business number 1,000 free service messages a month, then charges. Testing should stay far below that. Meta's page doesn't mention test numbers specifically.
- **24-hour window:** the bot can reply freely for 24 hours after the customer's last message. After that, only templates approved by Meta can be sent.
- **AI bots:** news reports say Meta banned general-purpose chatbots such as ChatGPT from this API in January 2026, but not customer service bots like this one. Meta's own terms page would not load, so read it before using this with a real business.
- **Reaching a human:** Meta's policy says automated replies need a clear way to reach a person (a human in the chat, phone, email, web support, a store visit or a form). Our FAQ promises an "agent" reply that doesn't exist yet. Fine for a demo, but must be built before real customers.

## Not confirmed

- The limit of 5 recipient phones: your brief and a web search both say 5, but I did not see it on the Meta pages I checked.
- Whether business verification is needed for the test number: Meta's setup steps don't ask for it.

## Not in this phase

A real phone number, a permanent server, conversation memory and the human handover.

## Sources

- [Get started](https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started)
- [Create a webhook endpoint](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint)
- [Webhooks overview and troubleshooting](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview)
- [Access tokens](https://developers.facebook.com/documentation/business-messaging/whatsapp/access-tokens)
- [Sending messages](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/send-messages)
- [Pricing](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing)
- [WhatsApp Business Messaging Policy](https://whatsappbusiness.com/policy/)
- [TechCrunch on the chatbot ban](https://techcrunch.com/2025/10/18/whatssapp-changes-its-terms-to-bar-general-purpose-chatbots-from-its-platform)
- [Make.com forum post on missing messages](https://community.make.com/t/whatsapp-business-cloud-watch-events-not-receiving-incoming-messages-waiting-for-data/114459)
- [ngrok free plan limits](https://ngrok.com/docs/pricing-limits/free-plan-limits/)
