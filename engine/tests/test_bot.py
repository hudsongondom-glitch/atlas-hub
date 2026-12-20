"""Runs the active client's tests from clients/<client>/tests.yaml. They call the real model, so each run costs a little.

The checks only look for key facts. They cannot judge whether a language is written well: a speaker must read those replies.
"""
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))   # Lets this file import from src/
sys.stdout.reconfigure(encoding="utf-8")

from ask import ANSWER_MODEL, answer
from client import CLIENT


def check(test, language_words):
    """Return the bot's reply and a list of problems. An empty list means the test passed."""
    reply = answer(test["question"])
    text = reply.replace("\u2019", "'")   # Curly apostrophes would hide "don't" from the checks
    problems = [f"missing: {p}" for p in test.get("must", []) if not re.search(p, text, re.IGNORECASE)]
    problems += [f"should not say: {p}" for p in test.get("must_not", []) if re.search(p, text, re.IGNORECASE)]
    if test.get("handover") and reply not in CLIENT["handover"]["message"].values():
        problems.append("should have sent the fixed handover message")
    words = language_words.get(test["group"])
    if words and not re.search(words, text, re.IGNORECASE):
        problems.append(f"no common {test['group']} words in the reply")
    return reply, problems


if __name__ == "__main__":
    pack = yaml.safe_load((CLIENT["folder"] / "tests.yaml").read_text(encoding="utf-8"))
    results = [(test, *check(test, pack.get("language_words") or {})) for test in pack["tests"]]

    print(f"Client: {CLIENT['name']} | Model: {ANSWER_MODEL}\n\n{'RESULT':<7}| {'GROUP':<14}| QUESTION\n{'-' * 78}")
    for test, _, problems in results:
        print(f"{'FAIL' if problems else 'PASS':<7}| {test['group']:<14}| {test['question']}")
    passed = sum(not problems for _, _, problems in results)
    print(f"\n{passed}/{len(results)} passed")

    print("\nREPLIES (please read the ones that are not in English)")
    for test, reply, problems in results:
        print(f"\n[{test['group']}] {test['question']}\n  {reply}")
        for problem in problems:
            print(f"  FAILED: {problem}")

    sys.exit(0 if passed == len(results) else 1)
