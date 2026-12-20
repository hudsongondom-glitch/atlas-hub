"""Reads client packs and explains their mistakes in plain English. Works even when the active client is broken."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent          # the engine/ folder: code, .env and db/
CLIENTS_DIR = ROOT.parent / "clients"                  # client packs sit next to engine/, at the top of the repo
TEMPLATE = "_template"

# Every allowed field: (required?, kind). CLIENT-PACK-REFERENCE.md explains each one
FIELDS = {
    "name": (True, "text"), "description": (True, "text"), "languages": (True, "list"), "tone": (True, "text"),
    "currency": (False, "text"), "strict_mode": (True, "true/false"), "language_notes": (False, "text"),
    "handover.person": (True, "text"), "handover.message": (True, "group"),
    "search.business_type": (True, "text"), "search.called": (True, "text"), "search.notes": (False, "text"), "search.examples": (False, "list"),
    "chat.title": (True, "text"), "chat.caption": (False, "text"), "chat.input_hint": (False, "text"),
    "whatsapp.text_only": (True, "text"), "whatsapp.error": (True, "text"),
    "model.answer": (False, "text"), "model.search": (False, "text"),
}
GROUPS = {path.split(".")[0] for path in FIELDS if "." in path}
KINDS = {"text": str, "list": list, "true/false": bool, "group": dict}
SECRET = re.compile(r"\bsk-[\w-]{20,}|\bEAA\w{30,}")   # The shape of OpenAI keys and Meta tokens


class PackError(Exception):
    """A file that can't be read at all. The message says what to do."""


def names():
    """All client folder names, without the template."""
    return sorted(p.name for p in CLIENTS_DIR.iterdir() if p.is_dir() and p.name != TEMPLATE)


def get(settings, path, default=None):
    """Read a nested setting by its dotted name, for example get(settings, 'handover.person')."""
    for key in path.split("."):
        if not isinstance(settings, dict) or settings.get(key) is None:
            return default
        settings = settings[key]
    return settings


def read_text(path):
    if not path.is_file():
        raise PackError(f"The file {path.name} is missing. Copy it from clients/{TEMPLATE}/ and fill it in.")
    try:
        return path.read_text(encoding="utf-8-sig")   # -sig also accepts files saved by older versions of Notepad
    except UnicodeDecodeError:
        raise PackError(f"{path.name} is saved in an old text format. Open it in Notepad, choose Save As, and set Encoding to UTF-8.") from None


def read_yaml(path):
    text = read_text(path)
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        where = f" near line {mark.line + 1}" if mark else ""
        raise PackError(f"{path.name} has a formatting mistake{where}. Check that line and the one above it: the spaces at the start must line up "
                        "with the lines around it (never use Tab), and text containing : or # or ? or [ ] needs \"double quotes\" around it.") from None
    if not isinstance(data, dict):
        raise PackError(f"{path.name} is empty or is not a list of settings. Copy it from clients/{TEMPLATE}/ and fill it in.")
    return data


def read_faq(path):
    """Cut the FAQ at each '## ' heading, so every question stays with its answer."""
    chunks = []
    for section in ("\n" + read_text(path)).split("\n## ")[1:]:   # [1:] skips the title and notice before the first question
        question, _, text = section.partition("\n")              # First line = the question, the rest = the answer
        chunks.append({"question": question.strip(), "answer": text.strip(), "text": f"{question.strip()}\n{text.strip()}"})
    return chunks


def settings_problems(settings):
    """Mistakes in client.yaml, as plain sentences."""
    found = []
    for path, (required, kind) in FIELDS.items():
        value = get(settings, path)
        if value in (None, "", [], {}):
            if required:
                found.append(f"client.yaml: '{path}' is missing or empty. Add it (see clients/{TEMPLATE}/client.yaml for an example).")
        elif not isinstance(value, KINDS[kind]):
            hint = {"text": 'Put "double quotes" around the value.', "list": "Put each item on its own line, starting with a dash (-).",
                    "true/false": "Write true or false, without quotes.", "group": "Put one line per language under it, such as  English: your text"}[kind]
            found.append(f"client.yaml: '{path}' has the wrong format. {hint}")

    for key, value in settings.items():
        inner = [f"{key}.{k}" for k in value] if key in GROUPS and isinstance(value, dict) else [key]
        found += [f"client.yaml: '{path}' is not a known setting, so it would be ignored. Check the spelling." for path in inner if path not in FIELDS and path not in GROUPS]
    if found:
        return found   # The checks below need the basics to be right

    languages = settings["languages"]
    if not all(isinstance(name, str) for name in languages):
        return ["client.yaml: every language must be a word. Put \"double quotes\" around them."]
    for language, message in settings["handover"]["message"].items():
        if language not in languages:
            found.append(f"client.yaml: there is a handover message for '{language}', which is not in your languages list. Make the spelling match.")
        if not isinstance(message, str):
            found.append(f"client.yaml: the handover message for '{language}' must be text. Put \"double quotes\" around it.")
    if settings["strict_mode"]:
        found += [f"client.yaml: strict mode needs a handover message in {name}. Add it under handover > message." for name in languages if name not in settings["handover"]["message"]]
    for number, example in enumerate(get(settings, "search.examples", []), start=1):
        if not (isinstance(example, dict) and isinstance(example.get("message"), str) and isinstance(example.get("queries"), list)
                and example["queries"] and all(isinstance(q, str) for q in example["queries"])):
            found.append(f"client.yaml: search example {number} needs a message, a language and at least one line under queries.")
        elif not isinstance(example.get("personal", False), bool):
            found.append(f"client.yaml: in search example {number}, 'personal' must be true or false, without quotes.")
        elif set(example) - {"message", "language", "queries", "personal"}:
            found.append(f"client.yaml: search example {number} has an unknown setting: {', '.join(map(str, set(example) - {'message', 'language', 'queries', 'personal'}))}. Check the spelling.")
        elif example.get("language") not in languages:
            found.append(f"client.yaml: search example {number} uses the language '{example.get('language')}', which is not in your languages list.")
    return found


def faq_problems(chunks):
    if not chunks:
        return ["faq.md has no questions. Start each question on its own line with two hashes and a space, like:  ## Where are you located?"]
    found = [f"faq.md: the question '{c['question']}' has no answer. Write it on the lines below the question." for c in chunks if not c["answer"]]
    seen = [c["question"].lower() for c in chunks]
    return found + [f"faq.md: the question '{q}' appears more than once. Keep one." for q in sorted({q for q in seen if seen.count(q) > 1})]


def tests_problems(pack, strict):
    tests = pack.get("tests")
    if not isinstance(tests, list) or not tests:
        return ["tests.yaml has no tests. Add at least one question under 'tests:'."]
    found = []
    for number, test in enumerate(tests, start=1):
        if not isinstance(test, dict) or not isinstance(test.get("question"), str) or not isinstance(test.get("group"), str):
            found.append(f"tests.yaml: test {number} needs a group and a question.")
            continue
        label = f"tests.yaml, '{test['question']}'"
        found += [f"{label}: '{key}' is not a known setting. Check the spelling." for key in test if key not in ("group", "question", "must", "must_not", "handover")]
        if not (test.get("must") or test.get("must_not") or test.get("handover")):
            found.append(f"{label}: nothing is checked. Add must, must_not or handover.")
        if test.get("handover") and not strict:
            found.append(f"{label}: 'handover: true' only works when strict_mode is true.")
        for key in ("must", "must_not"):
            items = test.get(key) or []
            if not isinstance(items, list):
                found.append(f"{label}: put each item under {key} on its own line, starting with a dash (-).")
                continue
            for item in items:
                if not isinstance(item, str):
                    found.append(f"{label}: put quotes around {item}, like '{item}'.")
                elif re.search(r"(?<!\\)\$\d", item):
                    found.append(f"{label}: '{item}' can never match because $ has a special meaning. Leave out the $ sign.")
                else:
                    try:
                        re.compile(item)
                    except re.error:
                        found.append(f"{label}: '{item}' can't be used as a search. Remove special characters such as ( ) [ ] * + ?")
    return found


def problems(slug):
    """Every mistake in one client pack. An empty list means it is ready to use."""
    folder = CLIENTS_DIR / slug
    found, settings = [], None
    try:
        settings = read_yaml(folder / "client.yaml")
        found += settings_problems(settings)
    except PackError as error:
        found.append(str(error))
    for check in (lambda: faq_problems(read_faq(folder / "faq.md")),
                  lambda: tests_problems(read_yaml(folder / "tests.yaml"), bool(settings and settings.get("strict_mode")))):
        try:
            found += check()
        except PackError as error:
            found.append(str(error))
    for path in sorted(folder.glob("*.*")):
        try:
            lines = read_text(path).splitlines()
        except PackError:
            continue
        todo = [str(n) for n, line in enumerate(lines, start=1) if "FILL IN" in line and not line.lstrip().startswith("# Replace") and "every FILL IN" not in line]
        if todo:
            found.append(f"{path.name} still has FILL IN on line {', '.join(todo)}. Replace it with your own text.")
        if any(SECRET.search(line) for line in lines):
            found.append(f"{path.name} seems to contain a secret key or token. Delete it from this file now, and keep it only in .env.")
    return found
