# Client pack reference

Every field you can use in a client folder. After any change, run `.\bot.ps1 check`.

## Three rules for YAML files

1. **Spaces matter.** Fields inside a group start with two spaces. Never use the Tab key.
2. **Use double quotes** around text that contains `:` or `#`, for example `tone: "Friendly: but short"`.
3. **A `#` starts a note** that the bot ignores.

## client.yaml

### The basics

| Field | Required | What it does | Example |
|---|---|---|---|
| `name` | Yes | The business name | `Mufaro Motors` |
| `description` | Yes | What it is and where. The bot reads it as "You are the assistant for *name*, *description*" | `a tuk-tuk and small-truck dealer in Harare` |
| `languages` | Yes | Languages the bot may reply in. The first is used when the language is unclear | See below |
| `tone` | Yes | How replies should sound, and how long they are | `"Short, friendly WhatsApp-style reply: 1 to 3 sentences."` |
| `currency` | No | Tells the bot which currency the prices are in. Leave it out if the FAQ says so next to each price | `PLN` |
| `strict_mode` | Yes | `true`: never advise, and hand over anything about a person's own case. `false`: normal | `false` |
| `language_notes` | No | Extra language rules, such as words to keep in English | See below |

```yaml
languages:
  - English
  - Shona
  - Shona-English mix

language_notes: |
  - Keep days, times and document names in English.
  - If you are not sure of a Shona word, use the English word.
```

- If customers mix two languages, add a line that ends in ` mix`. The bot then mixes them too.
- The `|` after `language_notes:` means "several lines of text follow".

### handover: when the bot can't answer

| Field | Required | What it does | Example |
|---|---|---|---|
| `handover.person` | Yes | Who the bot offers to connect the customer to | `a salesperson` |
| `handover.message` | Yes | The fixed text, one line per language. Strict mode needs one for **every** language | See below |

```yaml
handover:
  person: a consultant
  message:
    English: "I can't answer that here, but a consultant can help you."
    Polish: "Nie mogę tutaj odpowiedzieć na to pytanie, ale pomoże Ci nasz konsultant."
```

- **Normal mode** offers the `person` in the bot's own words and does not send the `message`.
- **Strict mode** sends the `message` word for word. Include a way to reach a person that really works, because the bot can't transfer the chat yet.

### search: helps the bot find the right answer

| Field | Required | What it does | Example |
|---|---|---|---|
| `search.business_type` | Yes | The type of business, starting with "a" or "an" | `a vehicle dealer` |
| `search.called` | Yes | How customers refer to it, starting with "the" | `the dealer` |
| `search.notes` | No | One extra rule about recognising languages | `If the message is in any other language, write English.` |
| `search.examples` | No | Sample messages with the right English search. Very useful for languages other than English | See below |

```yaml
search:
  business_type: a vehicle dealer
  called: the dealer
  examples:
    - message: Munoendesa kuMutare here?
      language: Shona
      personal: false
      queries:
        - Do you deliver to Mutare?
```

Each example has:

| Field | Required | What it does |
|---|---|---|
| `message` | Yes | What a customer might write |
| `language` | Yes | One of your `languages`, spelled the same way |
| `queries` | Yes | The English search, one line per topic |
| `personal` | Only useful in strict mode | `true` if it is about the customer's own case, so it gets handed over. Left out, it counts as `false` |

Use examples that are similar to your test questions, but not copies of them. Otherwise the tests prove nothing.

### chat: the chat screen

| Field | Required | What it does | Example |
|---|---|---|---|
| `chat.title` | Yes | The heading | `Mufaro Motors assistant` |
| `chat.caption` | No | Small text under the heading | `All prices are samples.` |
| `chat.input_hint` | No | Grey text in the typing box | `Ask in English or Shona...` |

### whatsapp: fixed replies

| Field | Required | What it does | Example |
|---|---|---|---|
| `whatsapp.text_only` | Yes | Sent when someone sends a voice note or picture | `Sorry, I can only read text messages.` |
| `whatsapp.error` | Yes | Sent when something breaks | `Sorry, something went wrong. Please try again.` |

Write these in all your languages, because they aren't translated.

### model: which AI to use

| Field | Required | What it does | Example |
|---|---|---|---|
| `model.answer` | No | The model that writes replies | `gpt-4o` |
| `model.search` | No | The model that detects the language and writes the search | `gpt-4o` |

- Left out, the bot uses `LLM_MODEL` from `.env`.
- A cheaper model may be worse at some languages. `gpt-4o-mini` made mistakes in Shona. Run the tests before and after a change.

## faq.md

```text
# Mufaro Motors: Frequently Asked Questions

## Where are you located?

Our showroom is in Graniteside, Harare.
```

- Start each question with `## ` (two hashes and a space), and write the answer below it.
- Write in English. The bot translates its replies.
- Keep each answer complete, because the bot may read it without the others.
- The bot ignores anything above the first question.

## tests.yaml

```yaml
language_words:
  Shona: '\b(uye|kana|kubva)\b'

tests:
  - group: English
    question: Where is your showroom?
    must:
      - 'Graniteside'
    must_not:
      - 'Bulawayo'
```

| Field | Required | What it does |
|---|---|---|
| `tests` | Yes | The list of test questions |
| `group` | Yes | A label for the results table |
| `question` | Yes | What the customer asks |
| `must` | At least one of these three | Every item has to appear in the reply |
| `must_not` | At least one of these three | None of these may appear |
| `handover` | At least one of these three | `true`: the fixed handover message must be sent. Strict mode only |
| `language_words` | No | Common words in a language. Replies in the `group` with the same name must contain at least one |

- Put single quotes around each item.
- Write `'250'`, not `'$250'`, because `$` has a special meaning here.
- `'cat|dog'` means "cat or dog". A comma in a price may be missing in the reply, so `'3,?000'` matches both `3,000` and `3000`.
