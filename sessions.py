"""Viena servera procesa sesijas un pieteikšanās mēģinājumu ierobežošana."""
from dataclasses import dataclass, field
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

# Pārlūks saņem tikai nejaušu atslēgu. Profila ID paliek serverī.
LIFETIME = 8 * 3600
sessions = {}
attempts = {}
lock = Lock()


@dataclass
class Session:
    user_id: int | None
    csrf: str = field(default_factory=token_urlsafe)
    expires: float = field(default_factory=lambda: monotonic() + LIFETIME)


def current(key):
    # Pēc termiņa beigām jāpiesakās no jauna.
    with lock:
        session = sessions.get(key)
        if session and session.expires > monotonic():
            return session
        sessions.pop(key, None)


def replace(response, old_key, user_id, secure):
    # Pēc pieteikšanās mainām atslēgu, lai vecā vairs nederētu.
    key = token_urlsafe()
    with lock:
        sessions.pop(old_key, None)
        if len(sessions) >= 5000:
            sessions.pop(next(iter(sessions)))
        session = Session(user_id)
        sessions[key] = session
    response.set_cookie("pm", key, httponly=True, secure=secure,
                        samesite="lax", max_age=LIFETIME)
    return session


def logout(key):
    with lock:
        sessions.pop(key, None)


def revoke_user(uid):
    # Pēc profila dzēšanas aizveram arī sesijas citos logos un ierīcēs.
    with lock:
        for key in list(sessions):
            if sessions[key].user_id == uid:
                del sessions[key]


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
