# Quickstart

Open PowerShell and go to the bot's folder first:

```powershell
cd C:\Users\hudso\Documents\GitHub\05-Learning-Development\Sandbox\zim-faq-bot
```

## The 5 commands, in the order you'd use them

**1. See your clients.** The `*` shows which one is active.

```powershell
.\bot.ps1 list
```

**2. Switch to a client.**

```powershell
.\bot.ps1 use mufaro-motors
```

**3. Check its files for mistakes.** Do this after every edit.

```powershell
.\bot.ps1 check
```

**4. Talk to the bot.** It opens in your browser. Press **Ctrl+C** in PowerShell to stop it.

```powershell
.\bot.ps1 chat
```

**5. Run the tests.** Do this before you show the bot to anyone.

```powershell
.\bot.ps1 test
```

## Three more for later

| Command | What it does |
|---|---|
| `.\bot.ps1 new <name>` | Creates a new client by asking you a few questions (or `-From form.txt`) |
| `.\bot.ps1 import <name> <files>` | Turns a price list, menu or web page into FAQ questions (asks before adding) |
| `.\bot.ps1 whatsapp` | Starts WhatsApp for the active client |

Forgot a command? Run `.\bot.ps1` on its own.

Need more detail? See [USER-GUIDE.md](USER-GUIDE.md).

## Prefer the browser?

```powershell
.\bot.ps1 site
```

Opens the demo website at http://localhost:8080, where you can do all of the above by clicking. See [WEBSITE.md](WEBSITE.md).
