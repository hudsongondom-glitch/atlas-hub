"""Turns a business's own documents (price lists, menus, flyers, web pages) into FAQ questions for faq.md.

Reading the files is free. Writing the questions uses the AI model from .env once per import, which costs a little.
Nothing is added to faq.md until a person has read the new questions and said yes.
"""
import html.parser
import os
import re
import zipfile
from pathlib import Path

import httpx
from dotenv import dotenv_values

import packs
from packs import ROOT

TEXT_FILES = {".txt", ".md", ".csv"}
MAX_CHARS = 60_000   # About 15,000 words. Larger piles are better imported in parts, so the model doesn't skip things

FAQ_RULES = """You write the FAQ for {name}, {description}. A WhatsApp assistant answers customers only from this FAQ.

Turn the business documents below into questions and answers.

Rules:
- Use only facts that are written in the documents. Never guess, round or add anything, such as prices, times, phone numbers or promises.
- Write in clear, simple English, even if the documents are in another language.
- Write each question the way a customer would ask it on WhatsApp.
- Answers are 1 to 4 short sentences. Write the currency next to every price.
- Group related facts into one question, for example all opening hours in one answer.
- Skip a question that is already in the existing FAQ, unless the documents add new facts to it.
- Skip private information about staff or customers.

Format, exactly like this, with nothing before or after:
## The question?

The answer.

Existing FAQ questions:
{existing}"""


class DocError(Exception):
    """A document that can't be read. The message says what to do."""


class _TextOnly(html.parser.HTMLParser):
    """Keep the visible words of a web page, without scripts, styles and menus."""
    SKIP = {"script", "style", "noscript", "nav", "footer", "svg", "head"}

    def __init__(self):
        super().__init__()
        self.parts, self.skipping = [], 0

    def handle_starttag(self, tag, attrs):
        self.skipping += tag in self.SKIP
        if tag in ("p", "br", "li", "tr", "h1", "h2", "h3", "h4", "div"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        self.skipping -= tag in self.SKIP and self.skipping > 0

    def handle_data(self, data):
        if not self.skipping:
            self.parts.append(data)


def html_text(page):
    parser = _TextOnly()
    parser.feed(page)
    return tidy("".join(parser.parts))


def tidy(text):
    """Remove the empty space that PDFs and web pages are full of."""
    lines = [re.sub(r"[ \t\xa0]+", " ", line).strip() for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def docx_text(path):
    """Read a Word file without extra programs: it is a zip with the text in word/document.xml."""
    try:
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml").decode("utf-8")
    except (zipfile.BadZipFile, KeyError):
        raise DocError(f"{path.name} is not a Word file that can be read. Save it again as .docx or .pdf.") from None
    xml = re.sub(r"</w:p>|<w:br/>|<w:tab/>", "\n", xml)
    return tidy(html.unescape(re.sub(r"<[^>]+>", "", xml)))


def pdf_text(path):
    from pypdf import PdfReader   # Only needed for PDFs, so the rest works even before pypdf is installed
    try:
        reader = PdfReader(path)
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as error:   # pypdf raises many kinds of errors for damaged or locked files
        raise DocError(f"{path.name} could not be read as a PDF ({error}). If it opens normally, print it to a new PDF and try again.") from None
    if len(text.strip()) < 20:
        raise DocError(f"{path.name} has no text to read: it is probably a scan or photo. Type the important parts into a .txt file instead.")
    return tidy(text)


def read_source(source):
    """Return (label, text) for one file path or web address."""
    if re.match(r"https?://", source):
        try:
            response = httpx.get(source, follow_redirects=True, timeout=20, headers={"User-Agent": "Mozilla/5.0 (FAQ import)"})
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise DocError(f"Could not open {source} ({error}). Check the address in your browser, or save the page as a PDF and import that.") from None
        return source, html_text(response.text)

    path = Path(source)
    if not path.is_file():
        raise DocError(f"There is no file at {source}. Check the path. Tip: drag the file into PowerShell to paste its full path.")
    suffix = path.suffix.lower()
    if suffix in TEXT_FILES:
        return path.name, tidy(packs.read_text(path))
    if suffix in (".html", ".htm"):
        return path.name, html_text(packs.read_text(path))
    if suffix == ".docx":
        return path.name, docx_text(path)
    if suffix == ".pdf":
        return path.name, pdf_text(path)
    raise DocError(f"{path.name}: I can read .pdf, .docx, .txt, .md, .csv and .html files, and web addresses. "
                       "For Excel, choose File > Save As > CSV. For photos, type the text into a .txt file.")


def read_sources(sources):
    """All documents as one text, each starting with its name. Stops on the first one that can't be read."""
    parts = []
    for source in sources:
        label, text = read_source(source)
        if not text:
            raise DocError(f"{label} has no text in it.")
        parts.append(f"=== {label} ===\n{text}")
    text = "\n\n".join(parts)
    if len(text) > MAX_CHARS:
        raise DocError(f"These documents are too long to import in one go ({len(text):,} characters; the limit is {MAX_CHARS:,}). "
                           "Import them a few at a time.")
    return text


def new_cards(reply, existing_questions):
    """The model's '## question' cards, without empty ones and without questions faq.md already has."""
    known = {q.strip().lower().rstrip("?") for q in existing_questions}
    cards, seen = [], set()
    for section in ("\n" + reply.strip()).split("\n## ")[1:]:
        question, _, answer = section.partition("\n")
        question, answer = question.strip(), answer.strip()
        key = question.lower().rstrip("?")
        if question and answer and key not in known and key not in seen:
            seen.add(key)
            cards.append((question, answer))
    return cards


def cards_text(cards):
    return "".join(f"\n## {question}\n\n{answer}\n" for question, answer in cards)


def ask_model(settings, existing_questions, documents):
    """One request to the model from .env. Returns its reply text."""
    from openai import OpenAI   # Imported here so the free parts and tests run without it
    env = {**dotenv_values(ROOT / ".env"), **os.environ}
    key_var = env.get("LLM_API_KEY_VAR") or "OpenAI_Learn"
    if not env.get(key_var):
        raise DocError(f"No API key found. Set the environment variable '{key_var}' (see docs/USER-GUIDE.md).")
    model = packs.get(settings, "model.answer") or env.get("LLM_MODEL") or "gpt-4o"
    client = OpenAI(base_url=env.get("LLM_BASE_URL") or "https://api.openai.com/v1", api_key=env[key_var])
    rules = FAQ_RULES.format(name=settings["name"], description=settings["description"],
                             existing="\n".join(f"- {q}" for q in existing_questions) or "(none yet)")
    response = client.chat.completions.create(model=model, messages=[{"role": "system", "content": rules}, {"role": "user", "content": documents}])
    return response.choices[0].message.content or ""
