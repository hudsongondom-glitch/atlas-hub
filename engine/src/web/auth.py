"""Sign-in for the website.

Passwords are stored scrambled with bcrypt, so even someone who opens the database can't read them.
After sign-in the browser keeps a signed cookie: a small note saying "this is user 3" plus a signature
that only this website can make, so nobody can change the note to become another user.
"""
import re
import secrets

import bcrypt
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from packs import ROOT

COOKIE = "atlas_session"
MAX_AGE = 14 * 24 * 3600   # Stay signed in for two weeks
SECRET_FILE = ROOT / "db" / "site-secret.txt"
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def secret_key():
    """A random key made the first time the site runs, kept in engine/db/ (which git ignores)."""
    SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not SECRET_FILE.exists():
        SECRET_FILE.write_text(secrets.token_urlsafe(48), encoding="utf-8")
    return SECRET_FILE.read_text(encoding="utf-8").strip()


_signer = None


def signer():
    global _signer
    if _signer is None:
        _signer = URLSafeTimedSerializer(secret_key(), salt="atlas-session")
    return _signer


def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def password_ok(password, stored_hash):
    try:
        return bcrypt.checkpw(password.encode(), stored_hash.encode())
    except ValueError:
        return False


def make_cookie(session):
    return signer().dumps(session)


def read_cookie(value):
    """The session in the cookie, or an empty one if it is missing, changed by someone or too old."""
    if not value:
        return {}
    try:
        return signer().loads(value, max_age=MAX_AGE)
    except (BadSignature, SignatureExpired):
        return {}


def signup_problems(name, email, password):
    """Plain-language problems with a sign-up form. An empty list means it is fine."""
    found = []
    if not name.strip():
        found.append("Please write your name.")
    if not EMAIL.match(email.strip()):
        found.append("That email address doesn't look right. It should look like name@example.com.")
    if len(password) < 8:
        found.append("Choose a password with at least 8 characters.")
    elif len(password.encode()) > 72:
        found.append("That password is too long. Use 72 characters or fewer.")
    return found
