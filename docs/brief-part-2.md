# Brief, Part 2: from working demo to first client

Written 19 December 2026. Paste this whole file into Claude Code to carry on.

Part 1 was two briefs: the original proof of concept, and "Make the bot reusable for any business". Both are built. **Everything under "Next phases" is a proposal. Hudson decides what gets built, and in what order.**

## Goal
Find out whether a Zimbabwean business would pay for this bot, then close only the gaps that stand in the way of a first real client.

**Done means:** two or three business owners have seen the demo on a phone, I know what they would pay and what is missing, and there is a clear yes or no on building further.

## Where things stand

| Part | Status |
|---|---|
| Engine and client packs | Done |
| `bot.ps1` commands and guides | Done |
| Mufaro Motors (English, Shona) | Done, 15 of 15 tests |
| Most Relocation (English, Polish, strict mode) | Done, 8 of 8 tests |
| WhatsApp, first version | Worked with a real message |
| WhatsApp through `bot.ps1`, as Mufaro | Running, and Meta is reaching the bot. Hudson still has to confirm the replies |
| WhatsApp through `bot.ps1`, as Most Relocation | Not tried yet |
| Ndebele | **Not supported** |
| Handover to a person, memory, always-on server | Not built |

Every phase is committed and tagged, from `v1-mufaro-only` to `phase-5`. The project is only on the laptop, so there is no backup.

## Decisions so far
Don't reopen these without a reason.

- The model is `gpt-4o`. `gpt-4o-mini` made too many mistakes in Shona.
- Shona replies keep facts in English, because customers are bilingual and the AI invents words.
- FAQs are written in English. The bot translates its replies.
- Strict mode sends fixed text for anything about a person's own case.
- The WhatsApp test number serves one client at a time.
- Nothing goes to GitHub for now.

## Next phases (proposed)

### Phase 6: finish the WhatsApp test (about 15 min, Hudson)
1. As Mufaro: one English question, one Shona question, "Do you sell motorbikes?" and a voice note.
2. Switch to Most Relocation: "How much is a first consultation?", and one visa question that must be handed over.
3. Tell Claude the results, so the build log can be updated.

### Phase 7: Ndebele
**The problem:** Mufaro only knows English, Shona and a mix of the two. A Ndebele message gets the wrong label, so the customer could get a reply in Shona. This has not been tested.

- **7a, safety step (small):** reply in English to Ndebele and any other unsupported language. Most Relocation already does something similar with a note in its pack. Test it with real Ndebele messages.
- **7b, full support (only with a fluent speaker):**
  1. Add Ndebele and a Ndebele-English mix to the Mufaro pack.
  2. Check whether the engine can handle two mixed languages. It was built around one per client.
  3. Add search examples, language notes and the fixed WhatsApp messages.
  4. Add at least 4 Ndebele tests, **marked for review by a Ndebele speaker**.
  5. Keep facts in English, as with Shona.

**Open question:** who can check the Ndebele?

### Phase 8: cost per message
Measure what one question costs with OpenAI, then add Meta's charges. Give a monthly estimate for 500, 2,000 and 10,000 messages. This is needed before quoting anyone a price.

### Phase 9: show it to business owners (Hudson)
1. Show the demo on a phone to two or three owners.
2. Use the checklist in `USER-GUIDE.md`, section 3.
3. Ask what they would pay, what is missing, and which languages their customers write in.

**Stop here and decide.** Build Phase 10 only if someone is seriously interested.

### Phase 10: ready for a real client
In this order, one at a time:
1. **Handover to a person.** Someone gets notified when the bot can't answer. Meta's policy requires a clear way to reach a person.
2. **Memory,** so "and the cargo one?" works.
3. **Always on:** a server, a long-lived Meta token and the client's own WhatsApp number.
4. **Privacy:** what the local law requires, and the client's agreement that messages go to OpenAI and Meta.
5. **A limit on messages per person,** to control cost.

## Before the next build session
- [ ] Phase 6 results
- [ ] The Shona replies checked by Hudson
- [ ] The Polish handover message checked by a fluent speaker
- [ ] A new Meta token, because it expires within about a day
- [ ] Decide on a backup, for example a private GitHub repo

## Rules
- Plan first, then build phase by phase. Stop after each phase with a short summary and how to try it.
- Commit and tag each phase, so it can be rolled back.
- Mufaro Motors must not change by accident. Run its tests before and after every engine change.
- Keep it minimal: no database server, no Docker, no web admin panel.
- Don't change the `pdf-chatbot` repo.
- Secrets stay in `.env`, never in client folders, docs or chat.
- No real customer or company data.
- Add the work to `docs/build-log.md`.
- If something blocks you for more than 10 minutes, stop and tell me.

## Read first
- `docs/USER-GUIDE.md`: how to use the bot
- `docs/CLIENT-PACK-REFERENCE.md`: every setting
- `docs/build-log.md`: what happened and why
