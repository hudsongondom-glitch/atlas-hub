"""Changes single lines in engine/.env. Every other line, comments and secrets included, stays exactly as it is."""
import re

from dotenv import dotenv_values

from packs import ROOT

ENV_FILE = ROOT / ".env"


def read():
    return {k: (v or "").strip() for k, v in dotenv_values(ENV_FILE).items()} if ENV_FILE.exists() else {}


def update(values):
    """Set NAME=value for each item. A name that isn't in the file yet is added at the end."""
    data = ENV_FILE.read_bytes() if ENV_FILE.exists() else b""
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    for name, value in values.items():
        if not re.fullmatch(r"[A-Z_][A-Z0-9_]*", name) or re.search(r"[\r\n]", value):
            raise ValueError(f"Can't write {name} to .env")
        line = f"{name}={value}".encode()
        data, count = re.subn(rb"(?m)^[ \t]*" + name.encode() + rb"[ \t]*=[^\r\n]*", lambda _: line, data, count=1)
        if not count:
            data = data + (b"" if not data or data.endswith(newline) else newline) + line + newline
    ENV_FILE.write_bytes(data)
