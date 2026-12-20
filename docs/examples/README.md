# Try onboarding end to end

These files are for a **made-up** shop, Harare Hardware. Nothing in them is real. Use them to check that onboarding works before you try it with a real business. Run everything in PowerShell, in the `engine` folder.

## 1. Create the client from the intake form (free)

```powershell
.\bot.ps1 new harare-hardware -From ..\docs\examples\harare-hardware-form.txt
```

You should see `No mistakes found`. Open `..\clients\harare-hardware` and look at `faq.md`, `client.yaml` and `tests.yaml`: none of them was typed by hand.

## 2. Try the on-screen interview (free)

```powershell
.\bot.ps1 new test-shop
```

Answer a few questions, skip some with Enter, and check that it also ends with `No mistakes found`. Try Ctrl+C halfway once: nothing should be created.

## 3. Add facts from a price list (costs a little)

```powershell
.\bot.ps1 import harare-hardware ..\docs\examples\harare-hardware-price-list.txt
```

It prints new questions such as river sand, geysers and lay-by. Check the prices against the price list, then type `yes`.

## 4. Talk to it (costs a little)

```powershell
.\bot.ps1 use harare-hardware
.\bot.ps1 chat
```

Ask: "What time do you open on Saturday?", "How much is a geyser?" and "Can I get a discount on 100 bags?". The last one should offer a salesperson, because the FAQ has no answer.

```powershell
.\bot.ps1 test
```

## 5. Clean up

```powershell
.\bot.ps1 use mufaro-motors
Remove-Item -Recurse ..\clients\harare-hardware, ..\clients\test-shop
```
