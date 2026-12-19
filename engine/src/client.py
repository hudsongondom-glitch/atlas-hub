"""Loads the active client pack: the folder in clients/ named by ACTIVE_CLIENT in .env."""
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


load_dotenv(ROOT / ".env")
CLIENT = load(os.getenv("ACTIVE_CLIENT", "").strip())
