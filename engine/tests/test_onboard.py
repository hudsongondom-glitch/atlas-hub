"""Tests for creating a client from the interview or the intake form. Free to run: no AI model and no internet."""
import builtins
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import manage
import onboard
import packs

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "docs" / "examples" / "harare-hardware-form.txt"

# Work in a throwaway clients folder, so the real client packs are never touched
temp = Path(tempfile.mkdtemp())
shutil.copytree(packs.CLIENTS_DIR / packs.TEMPLATE, temp / packs.TEMPLATE)
packs.CLIENTS_DIR = manage.CLIENTS_DIR = temp


def create(slug, *args):
    """Run '.\\bot.ps1 new <slug> ...' and return (problems in the new pack, what went wrong or None)."""
    try:
        manage.cmd_new([slug, *args])
    except SystemExit as error:
        return packs.problems(slug) if (temp / slug).exists() else None, str(error)
    return packs.problems(slug), None


def form_error(text):
    try:
        onboard.read_form(text)
    except onboard.FormError as error:
        return str(error)


# The sample form makes a pack with no mistakes
sample_problems, sample_stop = create("harare-hardware", "--from", str(SAMPLE))
faq = (temp / "harare-hardware" / "faq.md").read_text(encoding="utf-8")
tests = (temp / "harare-hardware" / "tests.yaml").read_text(encoding="utf-8")

# The interview, with typed answers instead of a person at the keyboard
typed = iter(["Shop: #1 Tools", "a tool shop in Mbare", "tool shop", "", "Mon-Sat 7am to 6pm", "", "A hammer is $8.", "", "",
              "our manager", "Call 0712 345 678", "", "no", "", "Do you repair tools?", "Yes, from USD 5.", ""])
builtins.input = lambda prompt="": next(typed)
interview_problems, interview_stop = create("tool-shop")
interview_settings = packs.read_yaml(temp / "tool-shop" / "client.yaml")

# A form with only the name filled in
half_form = temp / "half.txt"
half_form.write_text("[Business name]\nHalf Done Shop\n", encoding="utf-8")
half_problems, half_stop = create("half-done", "--from", str(half_form))

# Strict mode with two languages: check says exactly what is missing
strict_answers = {**onboard.read_form(SAMPLE.read_text(encoding="utf-8")), "strict": "yes", "languages": "English, Shona"}
(temp / "strict-shop").mkdir()
for name, text in onboard.build_pack(strict_answers).items():
    (temp / "strict-shop" / name).write_text(text, encoding="utf-8")

TESTS = [
    ("The blank form in docs/ matches the questions in the code", (REPO / "docs" / "intake-form.txt").read_text(encoding="utf-8") == onboard.blank_form(), True),
    ("The sample form makes a pack with no mistakes", (sample_problems, sample_stop), ([], None)),
    ("The FAQ has the standard questions and the extra Q: and A: ones", all(q in faq for q in ("## What are your opening hours?", "## Do you sell solar panels?", "## How do I speak to a real person?")), True),
    ("The price test uses the price, not the '50' in '50 kg'", ('"What are your prices?"' in tests, "50" in re.search(r'prices\?", "must": \[(.*?)\]', tests).group(1)), (True, False)),
    ("The interview makes a pack with no mistakes", (interview_problems, interview_stop), ([], None)),
    ("Text with : and # stays as the business name", interview_settings["name"], "Shop: #1 Tools"),
    ("Skipped answers use English and leave the empty FAQ questions out", (interview_settings["languages"], "## Where are you located?" in (temp / "tool-shop" / "faq.md").read_text(encoding="utf-8")), (["English"], False)),
    ("Strict mode says which handover message is missing", packs.problems("strict-shop"), ["client.yaml: strict mode needs a handover message in Shona. Add it under handover > message."]),
    ("A client that already exists is never overwritten", create("harare-hardware", "--from", str(SAMPLE))[1].startswith("A client called 'harare-hardware' already exists"), True),
    ("A misspelled heading is reported, not silently lost", "[Busines name]" in (form_error("[Busines name]\nX") or ""), True),
    ("Missing needed answers are listed", onboard.missing({"name": "X"}), ["What does it do, and where?", "What type of business is it?", "Who takes over when the bot can't answer?", "How does a customer reach that person?"]),
    ("A form with missing answers creates nothing", (half_problems, half_stop.startswith("The form still needs these answers"), (temp / "half-done").exists()), (None, True, False)),
    ("-Blank still copies the template", (create("by-hand", "--blank")[1], (temp / "by-hand" / "faq.md").read_text(encoding="utf-8").count("FILL IN") > 0), (None, True)),
    ("Numbers match '8am' but not '18'", [bool(re.search(onboard.number_pattern("8"), text)) for text in ("8am", "8:00", "18:00")], [True, True, False]),
]

shutil.rmtree(temp)
passed = 0
for name, actual, expected in TESTS:
    ok = actual == expected
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'} | {name}")
    if not ok:
        print(f"       expected {expected} but got {actual}")
print(f"\n{passed}/{len(TESTS)} passed")
sys.exit(0 if passed == len(TESTS) else 1)
