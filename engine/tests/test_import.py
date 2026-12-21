"""Tests for turning a business's documents into FAQ questions. Free to run: the AI model is replaced by a fake."""
import builtins
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import docimport
import manage
import onboard
import packs

REPO = Path(__file__).resolve().parents[2]
temp = Path(tempfile.mkdtemp())
packs.CLIENTS_DIR = manage.CLIENTS_DIR = temp / "clients"
packs.CLIENTS_DIR.mkdir()

# A client made from the sample form, to import into
answers = onboard.read_form((REPO / "docs" / "examples" / "harare-hardware-form.txt").read_text(encoding="utf-8"))
(packs.CLIENTS_DIR / "shop").mkdir()
for name, text in onboard.build_pack(answers).items():
    (packs.CLIENTS_DIR / "shop" / name).write_text(text, encoding="utf-8")
FAQ = packs.CLIENTS_DIR / "shop" / "faq.md"
DRAFT = packs.CLIENTS_DIR / "shop" / "faq-import.md"
before = FAQ.read_text(encoding="utf-8")

# Documents in each format the import reads
docs = temp / "docs"
docs.mkdir()
(docs / "prices.txt").write_text("PRICE LIST\nWheelbarrow   USD 45\n\n\n\nBrick force   USD 3 per roll", encoding="utf-8")
(docs / "page.html").write_text("<html><head><title>x</title><script>var secret=1</script></head><body><nav>Menu</nav><p>We sell <b>gas</b> refills.</p></body></html>", encoding="utf-8")
with zipfile.ZipFile(docs / "flyer.docx", "w") as archive:
    archive.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>Open on Sundays &amp; holidays</w:t></w:r></w:p><w:p><w:r><w:t>9am to 12pm</w:t></w:r></w:p></w:body></w:document>")
(docs / "broken.docx").write_text("not a zip", encoding="utf-8")
(docs / "photo.jpg").write_bytes(b"\xff\xd8")


def minimal_pdf(text):
    """A one-page PDF with a line of text, built by hand so the test needs no PDF program."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
               b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return out + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)


(docs / "menu.pdf").write_bytes(minimal_pdf("Timber is cut to size for free"))
(docs / "scan.pdf").write_bytes(minimal_pdf(""))


def error_of(source):
    try:
        docimport.read_source(str(source))
    except docimport.DocError as error:
        return str(error)


# The fake model: one new question, one that faq.md already has, one duplicate and one empty
FAKE_REPLY = """## Do you sell wheelbarrows?

Yes. A wheelbarrow is USD 45.

## What are your opening hours?

Something else.

## Do you sell wheelbarrows?

Again.

## Empty question?
"""
sent = {}


def fake_model(settings, existing, documents):
    sent.update(existing=existing, documents=documents)
    return FAKE_REPLY


docimport.ask_model = fake_model


def run_import(typed_answer, *sources):
    builtins.input = lambda prompt="": typed_answer
    try:
        manage.cmd_import(["shop", *map(str, sources)])
    except SystemExit as error:
        return str(error)


said_no = run_import("", docs / "prices.txt", docs / "page.html")
after_no, draft_after_no = FAQ.read_text(encoding="utf-8"), DRAFT.is_file()
said_yes = run_import("yes", docs / "prices.txt")
after_yes = FAQ.read_text(encoding="utf-8")

TESTS = [
    ("A text file is read and its empty lines tidied", docimport.read_source(str(docs / "prices.txt"))[1], "PRICE LIST\nWheelbarrow USD 45\n\nBrick force USD 3 per roll"),
    ("A web page keeps its words but not scripts or menus", docimport.read_source(str(docs / "page.html"))[1], "We sell gas refills."),
    ("A Word file is read without extra programs", docimport.read_source(str(docs / "flyer.docx"))[1], "Open on Sundays & holidays\n9am to 12pm"),
    ("A PDF is read", docimport.read_source(str(docs / "menu.pdf"))[1], "Timber is cut to size for free"),
    ("A scanned PDF says to type the text instead", "probably a scan" in (error_of(docs / "scan.pdf") or ""), True),
    ("A broken Word file says what to do", "Save it again" in (error_of(docs / "broken.docx") or ""), True),
    ("A photo says which files work", "I can read .pdf" in (error_of(docs / "photo.jpg") or ""), True),
    ("A missing file says to check the path", "Check the path" in (error_of(docs / "nope.pdf") or ""), True),
    ("The model is told which questions faq.md already has", "What are your opening hours?" in sent["existing"], True),
    ("Each document is labelled for the model", all(f"=== {n} ===" in sent["documents"] for n in ("prices.txt",)), True),
    ("Only new, non-empty questions are kept", docimport.new_cards(FAKE_REPLY, ["What are your opening hours"]), [("Do you sell wheelbarrows?", "Yes. A wheelbarrow is USD 45.")]),
    ("Without a yes, faq.md is unchanged and the draft is kept", (said_no, after_no == before, draft_after_no), (None, True, True)),
    ("With a yes, the question is added and the draft removed", (said_yes, after_yes.count("## Do you sell wheelbarrows?"), DRAFT.exists()), (None, 1, False)),
    ("After the import the pack still has no mistakes", packs.problems("shop"), []),
    ("Importing the same again finds nothing new", "no new questions" in (run_import("yes", docs / "prices.txt") or ""), True),
    ("A missing document stops before the model is called", "Nothing was changed" in (run_import("yes", docs / "nope.pdf") or ""), True),
]

shutil.rmtree(temp)
passed = 0
for name, actual, expected in TESTS:
    ok = actual == expected
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'} | {name}")
    if not ok:
        print(f"       expected {expected!r} but got {actual!r}")
print(f"\n{passed}/{len(TESTS)} passed")
sys.exit(0 if passed == len(TESTS) else 1)
