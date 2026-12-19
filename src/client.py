"""Loads the active client pack: the folder in clients/ named by ACTIVE_CLIENT in .env."""
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
CLIENTS_DIR = ROOT / "clients"
REQUIRED = ["name", "description", "languages", "tone", "strict_mode", "handover.person", "handover.message",
            "search.business_type", "search.called", "chat.title", "whatsapp.text_only", "whatsapp.error"]


def load(slug):
    """Read one client's settings. Stops with a plain message if something essential is missing."""
    folder = CLIENTS_DIR / slug
    if not slug or not (folder / "client.yaml").is_file():
        names = ", ".join(p.parent.name for p in sorted(CLIENTS_DIR.glob("*/client.yaml")) if p.parent.name != "_template")
        raise SystemExit(f"Client '{slug}' was not found. Set ACTIVE_CLIENT in .env to one of: {names}")
    try:
        settings = yaml.safe_load((folder / "client.yaml").read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as error:
        raise SystemExit(f"clients/{slug}/client.yaml has a formatting mistake: {error}")
    missing = [field for field in REQUIRED if get(settings, field) in (None, "", [], {})]
    if missing:
        raise SystemExit(f"clients/{slug}/client.yaml is missing: {', '.join(missing)}. Add these fields and try again.")
    return {**settings, "slug": slug, "folder": folder}


def get(settings, path, default=None):
    """Read a nested setting by its dotted name, for example get(settings, 'handover.person')."""
    for key in path.split("."):
        if not isinstance(settings, dict) or settings.get(key) is None:
            return default
        settings = settings[key]
    return settings


load_dotenv(ROOT / ".env")
CLIENT = load(os.getenv("ACTIVE_CLIENT", "").strip())
