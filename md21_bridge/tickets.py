"""One-time local SSO codes. Only the portal issues codes; apps consume them."""
from contextlib import contextmanager
import hashlib
import secrets
import sqlite3
import time
from pathlib import Path
from django.conf import settings

@contextmanager
def connection():
    db=sqlite3.connect(settings.MD21_TICKET_DATABASE, timeout=10)
    try:
        with db:
            yield db
    finally:
        db.close()

def issue(username, audience):
    token = secrets.token_urlsafe(32)
    with connection() as db:
        db.execute("CREATE TABLE IF NOT EXISTS tickets (digest TEXT PRIMARY KEY, username TEXT NOT NULL, audience TEXT NOT NULL, expires REAL NOT NULL)")
        db.execute("DELETE FROM tickets WHERE expires < ?", (time.time(),))
        db.execute("INSERT INTO tickets VALUES (?, ?, ?, ?)", (hashlib.sha256(token.encode()).hexdigest(), username, audience, time.time()+60))
    return token

def consume(token, audience):
    if not token or len(token)>128:
        return None
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute("SELECT username FROM tickets WHERE digest=? AND audience=? AND expires>?", (hashlib.sha256(token.encode()).hexdigest(), audience, time.time())).fetchone()
        if row:
            db.execute("DELETE FROM tickets WHERE digest=?", (hashlib.sha256(token.encode()).hexdigest(),))
            return row[0]
    return None
