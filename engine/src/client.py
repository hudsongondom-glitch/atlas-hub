"""Loads client packs: the folders in clients/. CLIENT is the active one, named by ACTIVE_CLIENT in .env."""
import os

from dotenv import load_dotenv

import packs
from packs import CLIENTS_DIR, ROOT, get   # noqa: F401  (the other files import these from here)


def load(slug):
    """Read one client's settings. Stops with a plain message if something is wrong."""
    if slug not in packs.names():
        raise SystemExit(f"Client '{slug}' was not found. To choose one, run:  .\\bot.ps1 use <name>   Available: {', '.join(packs.names())}")
    try:
        settings = packs.read_yaml(CLIENTS_DIR / slug / "client.yaml")
        found = packs.settings_problems(settings)
    except packs.PackError as error:
        found = [str(error)]
    if found:
        raise SystemExit(f"The client pack '{slug}' has mistakes:\n  - " + "\n  - ".join(found))
    return {**settings, "slug": slug, "folder": CLIENTS_DIR / slug}


def active_slug():
    """The folder name in ACTIVE_CLIENT, or an empty string if it isn't set."""
    return os.getenv("ACTIVE_CLIENT", "").strip()


load_dotenv(ROOT / ".env")
_active = None


def __getattr__(name):
    """CLIENT is read only when a file first uses it. The website serves many clients and may have no ACTIVE_CLIENT at all."""
    global _active
    if name == "CLIENT":
        if _active is None:
            _active = load(active_slug())
        return _active
    raise AttributeError(f"module 'client' has no attribute '{name}'")
