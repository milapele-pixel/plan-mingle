"""Vienreizēja izdomātu datu ielāde tukšā shēmā."""

import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg
from argon2 import PasswordHasher
from dotenv import load_dotenv

# Visi profili un piedāvājumi ir izdomāti.
PROFILES = [("Līva", "🌸"), ("Elza", "🌿"), ("Marta", "🌻"), ("Anna", "🦋")]
IDEAS = [
    ("Keramikas darbnīca", "activity", 28), ("Rīta dārzs", "food", 12),
    ("Foto pastaiga", "activity", 0), ("Kakao māja", "food", 8),
    ("Galda spēļu vakars", "activity", 6), ("Pankūku stūrītis", "food", 11),
    ("Deju nodarbība", "activity", 15), ("Zaļā terase", "food", None),
    ("Akmeņu apgleznošana", "activity", 9), ("Pica pie upes", "food", 13),
    ("Saulriets pludmalē", "activity", 0), ("Jūras sāls", "food", 17),
    ("Velobrauciens", "activity", 8), ("Hercoga virtuve", "food", 16),
    ("Dārza ekskursija", "activity", 5), ("Maizes namiņš", "food", 9),
    ("Pastaiga gar ezeru", "activity", 0), ("Rudens garšas", "food", 23),
    ("Mākslas muzejs", "activity", None), ("Limonādes bārs", "food", 7),
]


# Abiem piemēriem kopējam Rīgas idejas, bet atšķiras atbilžu skaits.
def demo_event(db, title, day, complete):
    duration = 2 if complete else 3
    eid = db.execute("""
        INSERT INTO events (created_by,title,city,start_date,end_date,duration,budget,category)
        VALUES (1,%s,'Rīga',%s,%s,%s,30,'both') RETURNING id
    """, (title, day, day + timedelta(days=1), duration)).fetchone()[0]
    db.execute("INSERT INTO event_participants(event_id,user_id) SELECT %s,id FROM users", (eid,))
    ids = db.execute("""
        INSERT INTO event_ideas(event_id,source_id,user_id,title,city,category,url,image_url,price)
        SELECT %s,id,user_id,title,city,category,url,image_url,price
        FROM ideas WHERE city='Rīga' ORDER BY id RETURNING id
    """, (eid,)).fetchall()
    # Nepabeigtajā piemērā ceturtā dalībniece vēl nav atbildējusi.
    for uid in range(1, 5 if complete else 4):
        db.execute("UPDATE event_participants SET submitted_at=now() WHERE event_id=%s AND user_id=%s",
                   (eid, uid))
        for hour in (range(10, 12) if complete else range(17 + uid % 2, 21)):
            db.execute("INSERT INTO availability VALUES (%s,%s,%s)",
                       (eid, uid, datetime.combine(day, datetime.min.time()).replace(hour=hour)))
        for index, (idea_id,) in enumerate(ids):
            db.execute("INSERT INTO votes VALUES (%s,%s,%s,%s)",
                       (eid, uid, idea_id, uid <= 4 - index % 4))


# Sākuma datus ievietojam vienā transakcijā tukšā datubāzē.
def main():
    load_dotenv()
    hasher = PasswordHasher()
    today = datetime.now(ZoneInfo("Europe/Riga")).date()
    with psycopg.connect(os.getenv("ADMIN_DATABASE_URL") or os.environ["DATABASE_URL"]) as db:
        db.execute("SET LOCAL search_path TO planmingle")
        if db.execute("SELECT EXISTS (SELECT FROM users)").fetchone()[0]:
            raise SystemExit("Profili jau pastāv. Dati nav mainīti.")
        for uid, (name, avatar) in enumerate(PROFILES, 1):
            pin = os.getenv(f"DEMO_PIN_{uid}") or os.getenv("DEMO_PIN")
            if not pin:
                raise SystemExit("Trūkst demonstrācijas PIN vides mainīgā.")
            db.execute("INSERT INTO users (id,nickname,avatar,pin_hash) VALUES (%s,%s,%s,%s)",
                       (uid, name, avatar, hasher.hash(pin)))
        db.execute("SELECT setval(pg_get_serial_sequence('users','id'), 4)")
        # Sadalām idejas starp profiliem un pilsētām.
        for index, (title, category, price) in enumerate(IDEAS):
            city = "Rīga" if index < 10 else ["Jūrmala", "Jelgava", "Cēsis", "Liepāja", "Rīga"][index // 2 - 5]
            db.execute("INSERT INTO ideas(user_id,title,city,category,price) VALUES (%s,%s,%s,%s,%s)",
                       ((index // 2 + index % 2) % 4 + 1, title, city, category, price))
        demo_event(db, "Meiteņu vakars", today + timedelta(days=4), False)
        demo_event(db, "Sestdienas brančs", today + timedelta(days=12 - today.weekday()), True)


if __name__ == "__main__":
    main()
