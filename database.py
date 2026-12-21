"""PostgreSQL vaicājumi. Katra darbība ir viena transakcija."""

import logging
import os
from contextlib import contextmanager
from hashlib import sha256
from secrets import token_urlsafe

import psycopg
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from psycopg.rows import dict_row

import matching
import validation


@contextmanager
def connection():
    with _report_database_errors(), psycopg.connect(
            os.environ["DATABASE_URL"], row_factory=dict_row, prepare_threshold=None, connect_timeout=10) as db:
        db.execute("SET LOCAL search_path TO planmingle")
        yield db


# Dalībnieču sarakstā neatklājam paroles jaucējvērtību.
def users():
    with connection() as db:
        return db.execute("SELECT id,nickname,avatar FROM users ORDER BY id").fetchall()


hasher = PasswordHasher()
# Arī nezināmam vārdam izpildām tikpat dārgu pārbaudi.
dummy_hash = hasher.hash(token_urlsafe())


def authenticate(nickname, password):
    if not password or len(password) > 128:
        return None
    try:
        name = validation.nickname(nickname)
        with connection() as db:
            row = db.execute("""
                SELECT id,pin_hash FROM users
                WHERE lower(nickname COLLATE "und-x-icu") = lower(%s::text COLLATE "und-x-icu")
            """, (name,)).fetchone()
        # Esošo profilu PIN turpina darboties kā parole.
        hasher.verify(row["pin_hash"] if row else dummy_hash, password)
        return row["id"] if row else None
    except (ValueError, VerificationError):
        return None


def update_profile(uid, nickname, avatar):
    name, icon = validation.profile(nickname, avatar)
    try:
        with connection() as db:
            changed = db.execute("UPDATE users SET nickname=%s, avatar=%s WHERE id=%s", (name, icon, uid))
            if not changed.rowcount:
                raise PermissionError("Profils vairs nav pieejams.")
    except psycopg.errors.UniqueViolation:
        raise ValueError("Šis vārds jau ir aizņemts. Izvēlies citu.") from None


# Saglabājam tikai nejaušā uzaicinājuma koda jaucējvērtību.
def create_invite(uid):
    token = token_urlsafe(32)
    with connection() as db:
        _lock_user(db, uid)
        db.execute("""
            INSERT INTO invitations (inviter_id,token_hash,expires_at)
            VALUES (%s,%s,now() + interval '24 hours')
            ON CONFLICT (inviter_id) DO UPDATE
            SET token_hash=excluded.token_hash, expires_at=excluded.expires_at
        """, (uid, sha256(token.encode()).digest()))
    return token


def register(token, nickname, avatar, password):
    name, icon = validation.profile(nickname, avatar)
    if not password or not 6 <= len(password) <= 128 or password.isspace():
        raise ValueError("Ievadi paroli ar 6 līdz 128 rakstzīmēm. Ar atstarpēm vien nepietiek.")
    try:
        with connection() as db:
            # Dzēšana un profila izveide notiek kopā. Kļūdas gadījumā saite paliek derīga.
            invitation = db.execute("""
                DELETE FROM invitations WHERE token_hash=%s AND expires_at > now()
                RETURNING inviter_id
            """, (sha256((token or "").encode()).digest(),)).fetchone()
            if not invitation:
                raise ValueError("Uzaicinājums vairs nav derīgs. Palūdz jaunu saiti.")
            row = db.execute("""
                INSERT INTO users (nickname,avatar,pin_hash) VALUES (%s,%s,%s) RETURNING id
            """, (name, icon, hasher.hash(password))).fetchone()
            return row["id"]
    except psycopg.errors.UniqueViolation:
        raise ValueError("Šis vārds jau ir aizņemts. Izvēlies citu.") from None


# Meklēšana aprobežojas ar pašas lietotājas ierakstiem.
def ideas(user_id, q="", category=""):
    with connection() as db:
        return db.execute("""
            SELECT id,user_id,title,city,category,url,price,note,
                CASE WHEN starts_with(image_url,'data:image/jpeg;base64,') THEN '/photos/ideas/' || id
                     ELSE image_url END AS image_url
            FROM ideas WHERE user_id=%s AND (%s='' OR category=%s)
            AND strpos(lower(title || ' ' || city || ' ' || note),lower(%s)) > 0
            ORDER BY id DESC
        """, (user_id, category, category, q.strip())).fetchall()


# Bez ID pievienojam ideju, ar ID pārbaudām arī īpašnieci.
def save_idea(user_id, idea_id, data):
    params = dict(validation.idea(data), user_id=user_id, id=idea_id)
    with connection() as db:
        _lock_user(db, user_id)
        if idea_id is None:
            row = db.execute("""
                INSERT INTO ideas(user_id,title,city,category,url,image_url,price,note)
                VALUES (%(user_id)s,%(title)s,%(city)s,%(category)s,%(url)s,
                        coalesce(%(image_url)s,''),%(price)s,%(note)s) RETURNING id
            """, params).fetchone()
        else:
            row = db.execute("""
                UPDATE ideas SET title=%(title)s,city=%(city)s,category=%(category)s,url=%(url)s,
                    image_url=coalesce(%(image_url)s,image_url),price=%(price)s,note=%(note)s
                WHERE id=%(id)s AND user_id=%(user_id)s RETURNING id
            """, params).fetchone()
        if not row:
            raise PermissionError("Vari labot tikai savas idejas.")
        return row["id"]


# Dzēšanas tiesības pārbaudām tajā pašā SQL komandā.
def delete_idea(user_id, idea_id):
    with connection() as db:
        if not db.execute("DELETE FROM ideas WHERE user_id=%s AND id=%s",
                          (user_id, idea_id)).rowcount:
            raise PermissionError("Vari dzēst tikai savas idejas.")


# Dalībnieču kopā organizatori iekļaujam tieši vienreiz.
def create_event(user_id, data):
    params = dict(validation.event(data), created_by=user_id)
    members = {validation.positive_id(v) for v in data.get("participant_ids", [])}
    members.add(user_id)
    with connection() as db:
        # Līdz pasākuma saglabāšanai dalībnieču profilus nedrīkst izdzēst.
        selected = db.execute("SELECT id FROM users WHERE id=ANY(%s) ORDER BY id FOR KEY SHARE",
                              (list(members),)).fetchall()
        if len(selected) != len(members):
            raise ValueError("Pārbaudi dalībnieču izvēli.")
        eid = db.execute("""
            INSERT INTO events(created_by,title,city,category,description,start_date,end_date,duration,budget)
            VALUES (%(created_by)s,%(title)s,%(city)s,%(category)s,%(description)s,%(start_date)s,
                    %(end_date)s,%(duration)s,%(budget)s) RETURNING id
        """, params).fetchone()["id"]
        added = db.execute("""
            INSERT INTO event_participants(event_id,user_id)
            SELECT %s,id FROM users WHERE id=ANY(%s)
        """, (eid, list(members))).rowcount
        if added != len(members):
            raise ValueError("Pārbaudi dalībnieču izvēli.")
        # Kopējam uzreiz, lai personīgie labojumi nemainītu pasākuma vēsturi.
        categories = ["activity", "food"] if params["category"] == "both" else [params["category"]]
        copies = db.execute("""
            INSERT INTO event_ideas(event_id,source_id,user_id,title,city,category,url,image_url,price)
            SELECT %s,id,user_id,title,city,category,url,image_url,price FROM ideas
            WHERE user_id=ANY(%s) AND lower(city)=lower(%s) AND category=ANY(%s)
            ORDER BY id RETURNING category
        """, (eid, list(members), params["city"], categories)).fetchall()
        for category in categories:
            if not any(row["category"] == category for row in copies):
                what = "aktivitāti" if category == "activity" else "ēdināšanas vietu"
                raise ValueError(f"Vispirms pievieno {what} izvēlētajā pilsētā sadaļā “Manas idejas”.")
        return eid


# Kopīgs pasākumu un atbilžu skaita vaicājums sarakstam un detaļām.
EVENTS = """
    SELECT e.*, e.created_by=p.user_id AS is_organizer, p.submitted_at IS NOT NULL AS submitted,
        coalesce(e.start_at + coalesce(e.duration * interval '1 hour', interval '1 day')
                 <= now() AT TIME ZONE 'Europe/Riga',false) AS past,
        (SELECT count(*) FROM event_participants WHERE event_id=e.id) AS participant_count,
        (SELECT count(*) FROM event_ideas WHERE event_id=e.id) AS idea_count,
        (SELECT count(*) FROM votes WHERE event_id=e.id AND user_id=p.user_id) AS voted_count,
        (SELECT count(*) FROM votes WHERE event_id=e.id) AS vote_count
    FROM events e JOIN event_participants p ON p.event_id=e.id WHERE p.user_id=%s
"""


# Balsojums ir pilnīgs, kad katra nobalsojusi par katru ideju.
def summary(row):
    row["complete"] = row["vote_count"] == row["participant_count"] * row["idea_count"]
    if row["start_at"]:
        row["start_at"] = matching.slot_key(row["start_at"], row["duration"])
    return row


# Pasākumus meklējam pēc nosaukuma vai pilsētas.
def events(user_id, q=""):
    with connection() as db:
        rows = db.execute(EVENTS + """
            AND strpos(lower(e.title || ' ' || e.city),lower(%s)) > 0 ORDER BY e.id DESC
        """, (user_id, q.strip())).fetchall()
        return [summary(row) for row in rows]


# Vienas lapas vaicājumiem jārāda viens datu stāvoklis.
def event(user_id, event_id):
    with connection() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        return detail(db, user_id, event_id)


def demo_event(event):
    # MCP pieprasījumā visa transakcija drīkst tikai lasīt demonstrācijas datus.
    key = str(event).strip()
    with connection() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        if key.isascii() and key.isdigit():
            rows = db.execute("SELECT id,created_by FROM events WHERE id::text=%s", (key,)).fetchall()
        else:
            rows = db.execute("SELECT id,created_by FROM events WHERE lower(title)=lower(%s) LIMIT 2",
                              (key,)).fetchall()
        if not rows:
            raise LookupError("Pasākums nav atrasts.")
        if len(rows) > 1:
            raise LookupError("Vairāki pasākumi ar šo nosaukumu. Norādi pasākuma ID.")
        return detail(db, rows[0]["created_by"], rows[0]["id"], public=True)


# Apkopojam dalībnieces, laiku, idejas un pieejamos rezultātus.
def detail(db, user_id, event_id, public=False):
    row = db.execute(EVENTS + " AND e.id=%s", (user_id, event_id)).fetchone()
    if not row:
        raise LookupError("Pasākums nav atrasts.")
    summary(row)
    participants = db.execute("""
        SELECT u.id,u.nickname,u.avatar,p.submitted_at IS NOT NULL AS submitted,
            (SELECT count(*) FROM votes WHERE event_id=p.event_id AND user_id=p.user_id) AS voted_count
        FROM event_participants p JOIN users u ON p.user_id=u.id WHERE p.event_id=%s ORDER BY u.id
    """, (event_id,)).fetchall()
    cells = db.execute("SELECT user_id,slot FROM availability WHERE event_id=%s ORDER BY slot",
                       (event_id,)).fetchall()
    # Tikai iesniegta tukša izvēle nozīmē “netieku nevienā laikā”.
    marked = {cell["user_id"] for cell in cells}
    for p in participants:
        p["unavailable"] = p["submitted"] and p["id"] not in marked
    # Publiskajā MCP pieprasījumā nepievienojam nevienas dalībnieces personisko balsi.
    voter = None if public else user_id
    choices = db.execute("""
        SELECT i.id,i.title,i.city,i.category,i.url,i.price,u.nickname AS author,
            CASE WHEN %s THEN ''
                 WHEN starts_with(i.image_url,'data:image/jpeg;base64,') THEN '/photos/events/' || i.id
                 ELSE i.image_url END AS image_url,
            v.liked,(SELECT count(*) FROM votes WHERE idea_id=i.id AND liked) AS likes
        FROM event_ideas i JOIN users u ON i.user_id=u.id
        LEFT JOIN votes v ON v.idea_id=i.id AND v.user_id=%s WHERE i.event_id=%s ORDER BY i.id
    """, (public, voter, event_id)).fetchall()
    row["participants"] = participants
    row["slots"] = [matching.slot_key(c["slot"], row["duration"]) for c in cells if c["user_id"] == user_id]
    row.update(matching.schedule(row, participants, cells))
    # Balsu summas saglabājam tikai pabeigtajā topā.
    row["results"] = matching.ranking(choices, len(participants)) if row["complete"] else []
    for choice in choices:
        choice.pop("likes")
    row["ideas"] = choices
    row.update(matching.costs(choices, row["activity_id"], row["food_id"]))
    return row


def lock_event(db, user_id, event_id):
    # Vienu pasākumu vienlaikus maina tikai viena transakcija.
    row = db.execute("""
        SELECT e.*,p.submitted_at FROM events e
        JOIN event_participants p ON e.id=p.event_id
        WHERE e.id=%s AND p.user_id=%s FOR UPDATE OF e
    """, (event_id, user_id)).fetchone()
    if not row:
        raise PermissionError("Tev nav piekļuves šim pasākumam.")
    if row["status"] != "open":
        raise ValueError("Pasākums jau apstiprināts.")
    return row


def save_availability(user_id, event_id, slots):
    with connection() as db:
        row = lock_event(db, user_id, event_id)
        # Aizstājam visu izvēli. Tukšs saraksts ir iesniegta atbilde “netieku”.
        times = {validation.slot(s, row) for s in slots}
        db.execute("DELETE FROM availability WHERE event_id=%s AND user_id=%s", (event_id, user_id))
        db.execute("INSERT INTO availability SELECT %s,%s,unnest(%s::timestamp[])",
                   (event_id, user_id, list(times)))
        db.execute("UPDATE event_participants SET submitted_at=now() WHERE event_id=%s AND user_id=%s",
                   (event_id, user_id))


def vote(user_id, event_id, idea_id, liked):
    with connection() as db:
        row = lock_event(db, user_id, event_id)
        if not row["submitted_at"]:
            raise ValueError("Vispirms iesniedz pieejamību.")
        if not isinstance(liked, bool):
            raise ValueError("Izvēlies “Gribu” vai “Negribu”.")
        # Atkārtots klikšķis maina iepriekšējo balsi, jaunu rindu nepievieno.
        changed = db.execute("""
            INSERT INTO votes(event_id,user_id,idea_id,liked)
            SELECT event_id,%s,id,%s FROM event_ideas WHERE id=%s AND event_id=%s
            ON CONFLICT(event_id,user_id,idea_id) DO UPDATE SET liked=excluded.liked
        """, (user_id, liked, idea_id, event_id))
        if not changed.rowcount:
            raise ValueError("Šī ideja nepieder pasākumam.")


# Gala plānu un balsošanas slēgšanu saglabājam vienlaikus.
def confirm(user_id, event_id, data):
    with connection() as db:
        row = lock_event(db, user_id, event_id)
        if row["created_by"] != user_id:
            raise PermissionError("Apstiprināt var tikai organizatore.")
        current = detail(db, user_id, event_id)
        if not current["complete"]:
            raise ValueError("Sagaidi visas balsis.")
        start = validation.slot(data.get("start_at"), row, row["duration"])
        # Organizatore var izvēlēties arī ideju, kas nav pirmajā vietā.
        selected = {}
        for category in ("activity", "food"):
            selected[category] = None
            if row["category"] in (category, "both"):
                choice = validation.positive_id(data.get(category + "_id"))
                if not any(i["id"] == choice and i["category"] == category for i in current["ideas"]):
                    raise ValueError("Pārbaudi gala plāna ideju kategorijas.")
                selected[category] = choice
        db.execute("""
            UPDATE events SET status='confirmed',start_at=%s,activity_id=%s,food_id=%s WHERE id=%s
        """, (start, selected["activity"], selected["food"], event_id))


def photo(user_id, collection, idea_id):
    # Personīgais attēls ir īpašniecei, pasākuma kopija — visām tā dalībniecēm.
    if collection == "ideas":
        query = "SELECT image_url FROM ideas WHERE id=%s AND user_id=%s"
    elif collection == "events":
        query = """
            SELECT i.image_url FROM event_ideas i
            JOIN event_participants p ON p.event_id=i.event_id
            WHERE i.id=%s AND p.user_id=%s
        """
    else:
        raise LookupError("Attēls nav atrasts.")
    with connection() as db:
        row = db.execute(query, (idea_id, user_id)).fetchone()
        if not row:
            raise LookupError("Attēls nav atrasts.")
        return row["image_url"]


def _error_category(error):
    # Kļūdas tekstu izmantojam tikai atpazīšanai. Žurnālā drīkst nonākt tikai kategorija.
    message = str(error).lower()
    patterns = {
        "format": ("invalid dsn", "invalid uri", "invalid connection option", "missing \"=\"",
                   "invalid percent", "invalid integer value", "invalid sslmode", "invalid uri query"),
        "dns": ("could not translate host", "failed to resolve host", "name or service not known",
                "getaddrinfo", "name resolution"),
        "timeout": ("timeout", "timed out"),
        "pooler": ("tenant or user not found", "max clients", "maxclients", "pool size",
                   "too many clients", "circuit breaker"),
        "authentication": ("authentication failed", "no password supplied", "invalid password",
                           "password authentication", "sasl authentication"),
        "permission": ("permission denied", "insufficient privilege", "no pg_hba.conf entry"),
        "ssl": ("ssl error", "ssl connection", "certificate verify", "certificate verification",
                "ssl required", "tls error", "does not support ssl"),
    }
    for category, phrases in patterns.items():
        if any(phrase in message for phrase in phrases):
            return category
    return "connection" if isinstance(error, psycopg.OperationalError) else "database"


@contextmanager
def _report_database_errors():
    # Pēc transakcijas atsaukšanas saglabājam esošo lapas un MCP kļūdu apstrādi.
    try:
        yield
    except psycopg.Error as error:
        logging.getLogger(__name__).error("PlanMingle DB: %s", _error_category(error))
        raise


def user_exists(uid):
    with connection() as db:
        return db.execute("SELECT 1 FROM users WHERE id=%s", (uid,)).fetchone() is not None


def _lock_user(db, uid):
    # Sesijas pārbaudes brīdī profils vēl varēja būt pieejams.
    if not db.execute("SELECT id FROM users WHERE id=%s FOR KEY SHARE", (uid,)).fetchone():
        raise PermissionError("Profils vairs nav pieejams.")


def delete_profile(uid, password):
    with connection() as db:
        row = db.execute("SELECT pin_hash FROM users WHERE id=%s", (uid,)).fetchone()
        if not row:
            raise PermissionError("Profils vairs nav pieejams.")
        if not password or len(password) > 128:
            raise ValueError("Pārbaudi pašreizējo paroli.")
        try:
            hasher.verify(row["pin_hash"], password)
        except VerificationError:
            raise ValueError("Pārbaudi pašreizējo paroli.") from None

        # Divi vienlaicīgi pieprasījumi nedrīkst izdzēst abus pēdējos profilus.
        profiles = db.execute("SELECT id FROM users ORDER BY id FOR UPDATE").fetchall()
        if not any(profile["id"] == uid for profile in profiles):
            raise PermissionError("Profils vairs nav pieejams.")
        if len(profiles) == 1:
            raise ValueError("Pēdējo grupas profilu nevar izdzēst.")
        linked = db.execute("""
            SELECT 1 FROM events WHERE created_by=%s
            UNION ALL SELECT 1 FROM event_participants WHERE user_id=%s LIMIT 1
        """, (uid, uid)).fetchone()
        if linked:
            raise ValueError("Profilu nevar izdzēst, jo tas ir saistīts ar pasākumu.")
        # Abas darbības ir vienā transakcijā. Uzaicinājumu noņem ON DELETE CASCADE.
        db.execute("DELETE FROM ideas WHERE user_id=%s", (uid,))
        db.execute("DELETE FROM users WHERE id=%s", (uid,))
