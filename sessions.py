"""Pieteikušos lietotāju sesijas glabā PostgreSQL, anonīmās sesijas paliek atmiņā."""
import re
from dataclasses import dataclass
from hashlib import sha256
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

import database

# Pārlūks saņem tikai nejaušu atslēgu. Profila ID paliek serverī.
LIFETIME = 8 * 3600
MAX_PER_USER = 10
sessions = {}
attempts = {}
lock = Lock()


@dataclass
class Session:
    user_id: int | None
    csrf: str
    expires: float | None = None


def _user_session(key, uid):
    # No tās pašas sīkdatnes visi procesi iegūst vienādu formas marķieri.
    # Prefikss to nošķir no datubāzē saglabātās jaucējvērtības.
    return Session(uid, sha256(b"csrf:" + key.encode()).hexdigest())


def _user_key(key):
    return re.fullmatch(r"u\.[A-Za-z0-9_-]{43}", key or "")


def current(key):
    if _user_key(key):
        with database.connection() as db:
            row = db.execute("""
                SELECT user_id FROM user_sessions WHERE token_hash=%s AND expires_at > now()
            """, (sha256(key.encode()).digest(),)).fetchone()
        return _user_session(key, row["user_id"]) if row else None
    with lock:
        session = sessions.get(key)
        if session and session.expires > monotonic():
            return session
        sessions.pop(key, None)


def _start_login(key, old_key, uid):
    with database.connection() as db:
        # Vienam profilam vienlaicīgas pieteikšanās apstrādājam pēc kārtas.
        if not db.execute("SELECT id FROM users WHERE id=%s FOR UPDATE", (uid,)).fetchone():
            raise PermissionError("Profils vairs nav pieejams.")
        db.execute("DELETE FROM user_sessions WHERE expires_at <= now() OR token_hash=%s",
                   (sha256((old_key or "").encode()).digest(),))
        # Paturam jaunākās sesijas un atstājam vietu vienai jaunai.
        db.execute("""
            DELETE FROM user_sessions WHERE token_hash IN (
                SELECT token_hash FROM user_sessions WHERE user_id=%s
                ORDER BY expires_at DESC, token_hash OFFSET %s
            )
        """, (uid, MAX_PER_USER - 1))
        db.execute("""
            INSERT INTO user_sessions (token_hash, user_id, expires_at)
            VALUES (%s, %s, clock_timestamp() + %s * interval '1 second')
        """, (sha256(key.encode()).digest(), uid, LIFETIME))


def replace(response, old_key, user_id, secure):
    if user_id is not None:
        key = "u." + token_urlsafe(32)
        _start_login(key, old_key, user_id)
        session = _user_session(key, user_id)
    else:
        key = token_urlsafe(32)
        session = Session(None, token_urlsafe(), monotonic() + LIFETIME)
    with lock:
        sessions.pop(old_key, None)
        if user_id is None:
            if len(sessions) >= 5000:
                sessions.pop(next(iter(sessions)))
            sessions[key] = session
    response.set_cookie("pm", key, httponly=True, secure=secure,
                        samesite="lax", max_age=LIFETIME)
    return session


def logout(key):
    if _user_key(key):
        with database.connection() as db:
            db.execute("DELETE FROM user_sessions WHERE token_hash=%s", (sha256(key.encode()).digest(),))
        return
    with lock:
        sessions.pop(key, None)


def allowed(ip, uid):
    # Skaitām arī paralēlus mēģinājumus piecu minūšu logā.
    with lock:
        cutoff = monotonic() - 300
        for key in list(attempts):
            recent = [t for t in attempts[key] if t > cutoff]
            if recent:
                attempts[key] = recent
            else:
                del attempts[key]
        if len(attempts.get(ip, [])) >= 20 or len(attempts.get(uid, [])) >= 6:
            return False
        for key in (ip, uid):
            attempts.setdefault(key, []).append(monotonic())
        return True


def success(ip, uid):
    # Veiksmīga pieteikšanās nav neveiksmīgs mēģinājums.
    with lock:
        attempts.pop(uid, None)
        if attempts.get(ip):
            attempts[ip].pop()
