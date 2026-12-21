"""Pilns vietējais scenārijs atsevišķā, īslaicīgā testa shēmā."""
import os
import re
import unittest
from pathlib import Path
from secrets import token_hex
from contextlib import contextmanager
from datetime import date
from io import BytesIO
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import psycopg
from PIL import Image
from psycopg import sql
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

import database
import images
from app import app, calendar_url
from mcp_server import find_best_dates, get_event_status, get_voting_results


class CalendarTests(unittest.TestCase):
    def test_calendar_day(self):
        # Rīgā šajās dienās ir 23 un 25 stundas. Google saņem tikai datumus.
        for day, expected in (("2027-03-28", "20270328/20270329"),
                              ("2027-10-31", "20271031/20271101"),
                              ("2027-12-31", "20271231/20280101")):
            event = dict(status="confirmed", duration=None, title="Tests", city="Rīga",
                         description="", ideas=[], activity_id=None, food_id=None, start_at=day)
            self.assertEqual(parse_qs(urlparse(calendar_url(event)).query)["dates"], [expected])

    def test_riga_time(self):
        # Plkst. 12 Rīgā vasarā atbilst 09 UTC, ziemā 10 UTC.
        event = dict(status="confirmed", duration=1, title="Tests", city="Rīga",
                     description="", ideas=[], activity_id=None, food_id=None)
        for day, hour in (("2027-01-02", "10"), ("2027-07-02", "09")):
            link = calendar_url(dict(event, start_at=day + "T12:00"))
            self.assertIn("T" + hour + "0000Z", link)


@unittest.skipUnless(os.getenv("RUN_LOCAL_DB_TESTS") == "1", "Nepieciešama vietējā testa datubāze")
class FlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # MCP serveri visai testu grupai palaižam tikai vienreiz.
        cls.client = cls.enterClassContext(TestClient(app, follow_redirects=False))

    def setUp(self):
        self.client.cookies.clear()
        # Esošo scenāriju datumi paliek derīgi arī tad, kad testus palaiž vēlāk.
        self.today = self.enterContext(patch("validation.riga_today", return_value=date(2026, 12, 1)))
        # Testu atļaujam vienīgi lokālajai datubāzei.
        url = os.environ["DATABASE_URL"]
        self.assertIn(urlparse(url).hostname, ("127.0.0.1", "localhost"))
        admin = os.environ["ADMIN_DATABASE_URL"]
        self.assertIn(urlparse(admin).hostname, ("127.0.0.1", "localhost"))
        schema = "test_" + token_hex(8)
        # Testa profili un to nejaušās paroles nav saistītas ar esošajiem lietotājiem.
        self.passwords = {1: token_hex(12), 4: token_hex(12)}
        ddl = Path("schema.sql").read_text(encoding="utf-8").replace("CREATE ROLE planmingle_app NOLOGIN;", "")
        ddl = re.sub(r"\bplanmingle\b", schema, ddl)
        with psycopg.connect(admin) as db:
            db.execute(ddl)
            self.addCleanup(self.remove_schema, admin, schema)
            for uid, name in ((1, "Ieva"), (4, "Liene")):
                db.execute(sql.SQL("INSERT INTO {}.users (id,nickname,avatar,pin_hash) VALUES (%s,%s,%s,%s)")
                           .format(sql.Identifier(schema)),
                           (uid, name, str(uid), database.hasher.hash(self.passwords[uid])))
            db.execute(sql.SQL("ALTER TABLE {}.users ALTER COLUMN id RESTART WITH 5")
                       .format(sql.Identifier(schema)))

        @contextmanager
        def connection():
            # Arī tests lieto ierobežoto lomu un atsevišķu savienojumu katrai darbībai.
            with psycopg.connect(url, row_factory=dict_row) as db:
                db.execute(sql.SQL("SET LOCAL search_path TO {}").format(sql.Identifier(schema)))
                yield db

        self.enterContext(patch.object(database, "connection", connection))

    def remove_schema(self, admin, schema):
        self.assertRegex(schema, r"^test_[0-9a-f]{16}$")
        with psycopg.connect(admin) as db:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))

    def token(self, path):
        page = self.client.get(path)
        self.assertEqual(page.status_code, 200)
        return re.search(r'name="csrf" value="([^"]+)"', page.text)[1]

    def sign_in(self, uid):
        nickname = next(p["nickname"] for p in database.users() if p["id"] == uid)
        data = dict(csrf=self.token("/login"), nickname=nickname, password=self.passwords[uid])
        self.assertEqual(self.client.post("/login", data=data).status_code, 303)
        self.csrf = self.token("/profile")

    def send(self, path, status=303, **values):
        response = self.client.post(path, data=dict(values, csrf=self.csrf))
        self.assertEqual(response.status_code, status, path)
        return response

    def test_invite_and_logout(self):
        # Gan ar anonīmu sesiju, gan bez tās saglabājas uzaicinājuma adrese.
        for _ in range(2):
            self.assertEqual(self.client.get("/events/1").headers["location"], "/login?event=1")
            self.client.get("/login")
        self.sign_in(1)
        # Kalendāra zīmējumu pārlūks saņem kopā ar sākumlapu.
        home = self.client.get("/")
        self.assertIn('<svg class="plans', home.text)
        self.assertNotIn('/static/plans.svg', home.text)
        self.assertEqual(self.client.post("/logout").status_code, 403)
        self.send("/logout")
        self.assertEqual(self.client.get("/profile").status_code, 303)

    def test_profile(self):
        self.sign_in(1)
        other = database.users()[1]
        self.send("/profile", 400, nickname=other["nickname"].upper(), avatar="1")
        self.send("/profile", 400, nickname="Zīle", avatar="../x")
        self.send("/profile", nickname=" Zīle ", avatar="8", user_id=4)
        self.assertEqual(database.users(), [dict(id=1, nickname="Zīle", avatar="8"), other])
        self.assertIn("/static/avatars/8.svg", self.client.get("/profile").text)
        self.send("/logout")
        self.csrf = self.token("/login")
        self.send("/login", 400, nickname="Zīle", password=token_hex(12))
        result = self.send("/login", nickname="ZĪLE", password=self.passwords[1],
                           next_event="2")
        self.assertEqual(result.headers["location"], "/events/2")

    def test_join(self):
        self.sign_in(1)
        old = database.create_invite(1)
        self.send("/profile/invite", 200)
        token = database.create_invite(1)
        self.send("/logout")
        self.csrf = self.token("/join")
        account = dict(nickname="Liepa", avatar="6", password=token_hex(12))
        self.send("/join", 400, token=old, **account)
        self.send("/join", 400, token=token, **(account | dict(nickname=database.users()[0]["nickname"])))
        self.send("/join", token=token, **account)
        self.assertIn("Liepa", self.client.get("/profile").text)
        self.csrf = self.token("/profile")
        self.send("/logout")
        self.csrf = self.token("/join")
        self.send("/join", 400, token=token, **(account | dict(nickname="Ozols")))
        self.send("/login", **account)
        self.assertEqual(len(database.users()), 3)

    def test_join_password_limits(self):
        self.csrf = self.token("/join")
        page = self.client.get("/join").text
        self.assertIn('minlength="6"', page)
        self.assertIn('maxlength="128"', page)
        token = database.create_invite(1)
        account = dict(nickname="Liepa", avatar="6")
        # Kļūdaina ievade nedrīkst izlietot vienreizējo saiti.
        for password in ("", " " * 6, token_hex(3)[:5], token_hex(65)[:129]):
            response = self.send("/join", 400, token=token, password=password, **account)
            self.assertIn("6 līdz 128", response.text)
        self.assertEqual(len(database.users()), 2)

        # Abas robežas ir derīgas gan reģistrējoties, gan piesakoties vēlreiz.
        for size in (6, 128):
            if size == 128:
                token = database.create_invite(1)
                account["nickname"] = "Ozols"
            password = token_hex(size // 2)
            self.csrf = self.token("/join")
            self.send("/join", token=token, password=password, **account)
            self.csrf = self.token("/profile")
            self.send("/logout")
            self.csrf = self.token("/login")
            self.send("/login", password=password, **account)
            self.csrf = self.token("/profile")
            self.send("/logout")
        self.assertEqual(len(database.users()), 4)

    def test_all_day(self):
        self.sign_in(1)
        idea = dict(city="Testpils", category="activity", title="Pikniks")
        self.send("/ideas/save", **idea)
        day = "2027-03-28"
        plan = dict(**idea, participant_ids=["4"], start_date=day, end_date="2027-03-29")
        self.send("/events/new", 400, **plan)
        self.send("/events/new", 400, all_day="x", duration=3, **plan)
        # Neaktīvu ilguma izvēlni pārlūks neiesniedz.
        path = self.send("/events/new", all_day="1", **plan).headers["location"]
        eid = int(path.split("/")[-1])
        event = database.event(1, eid)
        self.assertIsNone(event["duration"])
        copy = event["ideas"][0]["id"]
        self.assertIn("Visa diena", self.client.get(path).text)
        for bad in ("2027-03-30", day + "T08:00"):
            self.send(path + "/availability", 400, slots=[bad])
        self.send(path + "/availability", slots=[day, day, "2027-03-29"])
        self.send(path + "/vote", idea_id=copy, liked="1")
        self.sign_in(4)
        self.send(path + "/availability")
        self.assertEqual(get_event_status(eid)["waiting"], [])
        self.assertEqual(find_best_dates(eid)["unavailable"], [event["participants"][1]["nickname"]])
        self.send(path + "/availability", slots=[day])
        self.assertEqual(get_event_status(eid)["unavailable"], [])
        self.send(path + "/vote", idea_id=copy, liked="1")
        self.sign_in(1)
        row = database.event(1, eid)
        self.assertEqual(row["heatmap"], {day: 2, "2027-03-29": 1})
        result = find_best_dates(eid)
        self.assertTrue(result["all_day"])
        self.assertEqual(len(result["intervals"]), 1)
        best = result["intervals"][0]
        self.assertEqual((best["start_at"], best["end_at"], best["count"]), (day, "2027-03-29", 2))
        self.send(path + "/confirm", 400, start_at=day + "T12:00", activity_id=copy)
        self.send(path + "/confirm", start_at=day, activity_id=copy)
        self.assertEqual(database.event(1, eid)["start_at"], day)
        self.assertIn("20270328%2F20270329", self.client.get(path).text)
        self.assertIn("Visa diena", self.client.get("/events").text)

    def test_availability_status(self):
        self.sign_in(1)
        idea = dict(city="Testpils", category="activity", title="Pikniks")
        self.send("/ideas/save", **idea)
        path = self.send("/events/new", **idea, duration=2, start_date="2027-01-02",
                         end_date="2027-01-02", participant_ids=["4"]).headers["location"]
        eid = int(path.split("/")[-1])
        self.send(path + "/availability", slots=["2027-01-02T10:00", "2027-01-02T11:00"])
        first, second = [p["nickname"] for p in database.event(1, eid)["participants"]]

        # Vēl neatbildējusī nav ne unavailable, ne konkrētā intervāla missing.
        for result in (get_event_status(eid), find_best_dates(eid)):
            self.assertEqual(result["waiting"], [second])
            self.assertEqual(result["unavailable"], [])
        self.assertEqual(find_best_dates(eid)["intervals"][0]["missing"], [])
        self.sign_in(4)
        self.send(path + "/availability")
        status = get_event_status(eid)
        dates = find_best_dates(eid)
        self.assertEqual(status["submitted"], [first, second])
        for result in (status, dates):
            self.assertEqual(result["waiting"], [])
            self.assertEqual(result["unavailable"], [second])
            self.assertIn(second, result["availability_message"])
        self.assertEqual(dates["intervals"][0]["missing"], [second])

        # Divi atšķirīgi divu stundu intervāli, katrā tiek viena dalībniece.
        self.send(path + "/availability", slots=["2027-01-02T14:00", "2027-01-02T15:00"])
        dates = find_best_dates(eid)
        self.assertEqual(dates["unavailable"], [])
        self.assertEqual(get_event_status(eid)["unavailable"], [])
        self.assertEqual([i["missing"] for i in dates["intervals"]], [[second], [first]])

    def test_month_exceptions(self):
        self.sign_in(1)
        idea = dict(city="Testpils", category="activity", title="Brokastis")
        self.send("/ideas/save", **idea)
        path = self.send("/events/new", **idea, duration=3, start_date="2026-12-01",
                         end_date="2026-12-31", participant_ids=["4"]).headers["location"]
        eid = int(path.split("/")[-1])
        # Pārbaudām gan pilnu mēnesi, gan izņēmumu saglabāšanu pēc labošanas.
        slots = [f"2026-12-{day:02}T{hour:02}:00" for day in range(1, 32) for hour in range(8, 23)]
        self.send(path + "/availability", slots=slots)
        self.assertEqual(len(database.event(1, eid)["slots"]), 465)
        exceptions = {"2026-12-05", "2026-12-15", "2026-12-24"}
        self.send(path + "/availability", slots=[s for s in slots if s[:10] not in exceptions])
        row = database.event(1, eid)
        self.assertEqual(len(row["slots"]), 420)
        self.assertEqual({d for d, n in row["day_counts"].items() if n == 0}, exceptions)
        self.assertEqual(len(find_best_dates(eid)["intervals"]), 28 * 13)
        self.assertIn("Decembris 2026", self.client.get(path).text)

    def test_photo(self):
        self.sign_in(1)
        page = self.client.get("/ideas?new=1")
        self.assertIn('enctype="multipart/form-data"', page.text)
        self.assertNotIn('name="image_url"', page.text)
        self.assertIn("blob:", page.headers["Content-Security-Policy"])
        idea = dict(city="Testpils", category="activity", title="Pikniks", url="https://example.invalid")

        def send_photo(color, **changes):
            buf = BytesIO()
            Image.new("RGB", (256, 200), color).save(buf, "PNG")
            return self.client.post("/ideas/save", data=dict(idea, csrf=self.csrf) | changes,
                                    files={"image": ("paraugs.png", buf.getvalue(), "image/png")})

        self.assertEqual(send_photo("red").status_code, 303)
        saved = database.ideas(1)[0]
        self.assertEqual(saved["url"], idea["url"])
        pid = saved["id"]
        path = saved["image_url"]
        self.assertEqual(path, f"/photos/ideas/{pid}")
        picture = self.client.get(path)
        self.assertEqual(picture.headers["content-type"], "image/jpeg")
        self.assertEqual(picture.headers["cache-control"], "no-store")
        self.assertNotIn(images.PREFIX, self.client.get("/ideas").text)
        self.assertIn(path, self.client.get(f"/ideas?edit_id={pid}").text)
        self.send("/ideas/save", idea_id=pid, **idea)
        self.assertEqual(self.client.get(path).content, picture.content)

        # Vienai kopijai dalībniece drīkst piekļūt, otrai nav uzaicināta.
        plan = dict(idea, duration=2, start_date="2027-01-02", end_date="2027-01-02")
        shared = database.create_event(1, dict(plan, participant_ids=[4]))
        private = database.create_event(1, plan)
        copy = database.event(1, shared)["ideas"][0]["image_url"]
        hidden = database.event(1, private)["ideas"][0]["image_url"]
        self.assertTrue(copy.startswith("/photos/events/"))
        self.assertEqual(database.demo_event(shared)["ideas"][0]["image_url"], "")
        self.assertEqual(send_photo("blue", idea_id=pid).status_code, 303)
        self.assertNotEqual(self.client.get(path).content, picture.content)
        self.assertEqual(self.client.get(copy).content, picture.content)
        self.sign_in(4)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.get(hidden).status_code, 404)
        self.assertEqual(self.client.get(copy).content, picture.content)
        self.assertEqual(send_photo("yellow", idea_id=pid).status_code, 403)
        self.sign_in(1)
        self.send("/ideas/save", idea_id=pid, remove_image="1", **idea)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.send(f"/ideas/{pid}/delete")
        self.assertEqual(self.client.get(copy).content, picture.content)
        self.send("/logout")
        self.assertEqual(self.client.get(copy).status_code, 303)

    def test_photo_validation(self):
        self.sign_in(1)
        idea = dict(city="Testpils", category="activity", title="Pikniks", csrf=self.csrf)
        post = self.client.post
        bad = ("paraugs.jpg", b"<svg></svg>", "image/jpeg")
        denied = post("/ideas/save", data=idea, files={"image": bad})
        self.assertEqual(denied.status_code, 400)
        self.assertIn("Izvēlies derīgu", denied.text)
        self.assertEqual(post("/ideas/save", data=idea, files={"csrf": bad}).status_code, 400)
        self.assertEqual(post("/ideas/save", data=idea, files=[("image", bad)] * 2).status_code, 400)
        self.assertEqual(post("/ideas/save", data=idea, files={"image": ("x", b"x" * (images.MAX_FILE + 65537))}).status_code, 413)
        self.assertEqual(post("/ideas/save", data=dict(idea, note="x" * 65537)).status_code, 413)
        self.assertEqual(post("/profile", data=idea, files={"image": bad}).status_code, 400)
        self.assertEqual(database.ideas(1), [])

        # Agrāk saglabātu ārējo saiti drīkst paturēt vai noņemt.
        old = "https://example.invalid/ieprieksejais.jpg"
        with database.connection() as db:
            pid = db.execute("""
                INSERT INTO ideas(user_id,title,city,category,image_url)
                VALUES (1,'Pikniks','Testpils','activity',%s) RETURNING id
            """, (old,)).fetchone()["id"]
        self.assertEqual(post("/ideas/save", data=dict(idea, idea_id=pid)).status_code, 303)
        self.assertEqual(database.ideas(1)[0]["image_url"], old)
        self.assertEqual(post("/ideas/save", data=dict(idea, idea_id=pid, remove_image="1")).status_code, 303)
        self.assertEqual(database.ideas(1)[0]["image_url"], "")

    def test_plan_and_vote(self):
        self.sign_in(1)
        # Noraidām divas ievades pat tad, ja pārlūka pārbaudes ir apietas.
        idea = dict(city="Testpils", category="activity", title="Pārgājiens")
        self.send("/ideas/save", 400, **idea, price="-1")
        self.send("/ideas/save", 400, **idea, url="javascript:void(0)")
        self.send("/ideas/save", **idea, price="0")
        original = database.ideas(1, "Testpils")[0]["id"]
        result = self.send("/events/new", **idea, duration=2, participant_ids=["4"],
                           start_date="2027-07-02", end_date="2027-07-04")
        path = result.headers["location"]
        eid = int(path.split("/")[-1])
        copy = database.event(1, eid)["ideas"][0]["id"]

        # Personīgās idejas dzēšana nedrīkst mainīt kopiju.
        self.send(f"/ideas/{original}/delete")
        # Formas saņem ISO vērtības, bet lapā parādās īsais datumu intervāls.
        for page in ("/", "/events", path):
            self.assertIn("02.07.27-04.07.27", self.client.get(page).text)
        self.send(path + "/vote", 400, idea_id=copy, liked="1")
        self.send(path + "/availability", slots=["2027-07-02T10:00", "2027-07-02T11:00"])
        for liked in ("0", "1", "1"):
            self.send(path + "/vote", idea_id=copy, liked=liked)
        self.assertEqual(get_event_status(eid)["votes"], 1)
        self.assertNotIn("results", get_voting_results(eid))

        # Tukša izvēle ir iesniegta atbilde. Uzaicinātā nedrīkst apstiprināt.
        self.sign_in(4)
        self.send(path + "/availability")
        self.assertEqual(get_event_status(eid)["waiting"], [])
        self.send(path + "/vote", idea_id=copy, liked="1")
        self.assertEqual(get_voting_results(eid)["results"][0]["percent"], 100)
        choice = dict(start_at="2027-07-02T10:00", activity_id=copy)
        self.send(path + "/confirm", 403, **choice)
        self.sign_in(1)
        self.send(path + "/confirm", **choice)
        self.assertIn("calendar.google.com", self.client.get(path).text)
        self.assertIn("02.07.27 · 10:00", self.client.get("/events").text)
        self.send(path + "/vote", 400, liked="0", idea_id=copy)
        self.assertEqual(database.event(1, eid)["status"], "confirmed")

    def test_new_event_dates(self):
        self.sign_in(1)
        idea = dict(city="Testpils", category="activity", title="Pikniks")
        self.send("/ideas/save", **idea)
        path = "/events/new"

        def check_dates(page, day):
            for name in ("start_date", "end_date"):
                self.assertRegex(page.text, f'<input(?=[^>]*name="{name}")(?=[^>]*min="{day}")')

        # Forma palikusi atvērta pāri gadumijai. POST jāpārbauda jaunais datums.
        self.today.return_value = date(2026, 12, 31)
        check_dates(self.client.get(path), "2026-12-31")
        self.today.return_value = date(2027, 1, 1)
        for mode in (dict(duration=3), dict(all_day="1")):
            response = self.send(path, 400, **idea, **mode, start_date="2026-12-31",
                                 end_date="2027-01-02", today="2026-12-31")
            check_dates(response, "2027-01-01")
            self.assertIn("Sākuma datums nedrīkst būt pagātnē", response.text)
        self.assertEqual(database.events(1), [])

        for mode in (dict(duration=3), dict(all_day="1")):
            for day in ("2027-01-01", "2027-01-02"):
                saved = self.send(path, **idea, **mode, start_date=day, end_date=day)
                eid = int(saved.headers["location"].split("/")[-1])
                row = database.event(1, eid)
                self.assertEqual(row["start_date"].isoformat(), day)
                self.assertEqual(row["duration"], mode.get("duration"))
        self.today.return_value = date(2027, 1, 3)
        self.assertEqual(len(database.events(1)), 4)
        self.assertEqual(self.client.get(saved.headers["location"]).status_code, 200)

    def test_delete_own_profile(self):
        import sessions

        self.sign_in(4)
        other = self.client.cookies.get("pm")
        self.client.cookies.clear()
        self.sign_in(1)
        earlier = self.client.cookies.get("pm")
        self.client.cookies.clear()
        self.sign_in(1)
        current = self.client.cookies.get("pm")
        idea = dict(city="Testpils", category="activity", title="Pikniks")
        database.save_idea(1, None, idea)
        database.save_idea(4, None, idea)
        token = database.create_invite(1)
        self.send("/profile", nickname="Zīle", avatar="2")
        self.assertEqual(len(database.ideas(1)), 1)

        path = "/profile/delete"
        data = dict(confirm="1", password=self.passwords[1], user_id=4, nickname="Liene")
        self.assertEqual(self.client.post(path, data=data).status_code, 403)
        self.send(path, 400, **(data | dict(confirm="0")))
        self.send(path, 400, **(data | dict(password=self.passwords[4])))
        self.assertTrue(database.user_exists(1))
        self.assertEqual(len(database.ideas(1)), 1)

        # Serverim jāizmanto sesijas ID, arī ja formā atsūtīts cits ID un vārds.
        self.assertEqual(self.send(path, **data).headers["location"], "/login?deleted=1")
        self.assertFalse(database.user_exists(1))
        self.assertIsNone(database.authenticate("Zīle", self.passwords[1]))
        self.assertEqual(database.ideas(1), [])
        self.assertEqual(len(database.ideas(4)), 1)
        self.assertEqual(database.users(), [dict(id=4, nickname="Liene", avatar="4")])
        self.assertEqual(sessions.current(other).user_id, 4)
        for key in (earlier, current):
            self.assertIsNone(sessions.current(key))
            self.client.cookies.clear()
            self.client.cookies.set("pm", key)
            self.assertEqual(self.client.get("/profile").headers["location"], "/login")
        with self.assertRaises(ValueError):
            database.register(token, "Liepa", "1", token_hex(12))
        with self.assertRaises(PermissionError):
            database.delete_profile(1, self.passwords[1])
        with self.assertRaises(PermissionError):
            database.create_invite(1)
        with self.assertRaises(PermissionError):
            database.save_idea(1, None, idea)

    def test_profile_linked_to_event(self):
        idea = dict(city="Testpils", category="activity", title="Pikniks")
        database.save_idea(4, None, idea)
        day = "2027-01-02"
        eid = database.create_event(1, dict(idea, participant_ids=[4], all_day="1",
                                            start_date=day, end_date=day))
        copy = database.event(1, eid)["ideas"][0]
        for uid in (1, 4):
            with self.assertRaisesRegex(ValueError, "pasākumu"):
                database.delete_profile(uid, self.passwords[uid])
            database.save_availability(uid, eid, [day])
            database.vote(uid, eid, copy["id"], True)
        database.confirm(1, eid, dict(start_at=day, activity_id=copy["id"]))
        with self.assertRaisesRegex(ValueError, "pasākumu"):
            database.delete_profile(4, self.passwords[4])
        self.assertEqual(database.event(1, eid)["ideas"][0], dict(copy, liked=True))
        self.assertEqual(len(database.ideas(4)), 1)

    def test_delete_profile_rollback_and_migration(self):
        # Tikai šajā nejauši nosauktajā shēmā atveidojam iepriekšējās tiesības.
        database.save_idea(1, None, dict(city="Testpils", category="activity", title="Pikniks"))
        with database.connection() as db:
            schema = db.execute("SELECT current_schema() AS name").fetchone()["name"]
        self.assertRegex(schema, r"^test_[0-9a-f]{16}$")
        with psycopg.connect(os.environ["ADMIN_DATABASE_URL"]) as db:
            db.execute(sql.SQL("REVOKE DELETE ON TABLE {}.users FROM planmingle_app")
                       .format(sql.Identifier(schema)))
        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
            database.delete_profile(1, self.passwords[1])
        self.assertTrue(database.user_exists(1))
        self.assertEqual(len(database.ideas(1)), 1)
        migration = Path("migrations/003_delete_profile.sql").read_text(encoding="utf-8")
        with psycopg.connect(os.environ["ADMIN_DATABASE_URL"]) as db:
            db.execute(re.sub(r"\bplanmingle\b", schema, migration))
        database.delete_profile(1, self.passwords[1])
        self.assertFalse(database.user_exists(1))
        self.assertEqual(database.ideas(1), [])

    def test_keep_last_profile(self):
        from concurrent.futures import ThreadPoolExecutor

        def remove(uid):
            try:
                database.delete_profile(uid, self.passwords[uid])
                return True
            except ValueError as exc:
                self.assertIn("Pēdējo", str(exc))
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(remove, [1, 4])), [True, False])
        self.assertEqual(len(database.users()), 1)

    def test_session_restart(self):
        import sessions

        self.sign_in(1)
        day = "2027-01-02"
        idea = dict(city="Testpils", category="activity", title="Pikniks")
        database.save_idea(1, None, idea)
        eid = database.create_event(1, dict(idea, participant_ids=[4], duration=3,
                                            start_date=day, end_date=day))
        path = f"/events/{eid}"
        self.csrf = self.token(path)
        key = self.client.cookies.get("pm")
        slots = [day + f"T{hour}:00" for hour in (18, 19, 20)]
        # Citam servera procesam nav iepriekšējā procesa atmiņas.
        with patch.object(sessions, "sessions", {}):
            self.send(path + "/availability", slots=slots)
            for page in (path, "/", "/events", "/ideas", "/profile", "/events/new"):
                self.assertEqual(self.client.get(page).status_code, 200)
            self.assertTrue(self.client.cookies.get("pm") == key)
            self.assertTrue(self.token(path) == self.csrf)
            self.assertEqual(database.event(1, eid)["slots"], slots)
            self.send("/logout")
        self.assertIsNone(sessions.current(key))
        self.sign_in(1)
        self.assertEqual(database.event(1, eid)["slots"], slots)

    def test_session_cookie_and_migration(self):
        import sessions
        from hashlib import sha256

        # Atveidojam iepriekšējo shēmu bez sesiju tabulas tikai šajā pagaidu testā.
        with database.connection() as db:
            schema = db.execute("SELECT current_schema() AS name").fetchone()["name"]
        self.assertRegex(schema, r"^test_[0-9a-f]{16}$")
        migration = Path("migrations/004_user_sessions.sql").read_text(encoding="utf-8")
        with psycopg.connect(os.environ["ADMIN_DATABASE_URL"], autocommit=True) as db:
            db.execute(sql.SQL("DROP TABLE {}.user_sessions").format(sql.Identifier(schema)))
            db.execute(re.sub(r"\bplanmingle\b", schema, migration))

        self.csrf = self.token("/login")
        anonymous = self.client.cookies.get("pm")
        response = self.send("/login", nickname="Ieva", password=self.passwords[1])
        key = self.client.cookies.get("pm")
        self.assertTrue(key != anonymous)
        self.assertIsNone(sessions.current(anonymous))
        for attribute in ("HttpOnly", "SameSite=lax", "Max-Age=28800"):
            self.assertTrue(attribute in response.headers["set-cookie"])
        with database.connection() as db:
            row = db.execute("""
                SELECT token_hash, extract(epoch FROM expires_at - now()) AS seconds
                FROM user_sessions WHERE user_id = 1
            """).fetchone()
        self.assertTrue(row["token_hash"] == sha256(key.encode()).digest())
        self.assertTrue(row["token_hash"].hex() != self.token("/profile"))
        self.assertTrue(28740 < row["seconds"] <= 28800)
        self.sign_in(1)
        self.assertIsNone(sessions.current(key))
        active = self.client.cookies.get("pm")
        with psycopg.connect(os.environ["ADMIN_DATABASE_URL"]) as db:
            db.execute(sql.SQL("UPDATE {}.user_sessions SET expires_at = now()")
                       .format(sql.Identifier(schema)))
        self.assertIsNone(sessions.current(active))
        self.assertEqual(self.client.get("/profile").headers["location"], "/login")
        self.sign_in(4)
        with database.connection() as db:
            self.assertEqual(db.execute("SELECT user_id FROM user_sessions").fetchall(), [{"user_id": 4}])

    def test_concurrent_session_limit(self):
        import sessions
        from concurrent.futures import ThreadPoolExecutor
        from fastapi import Response
        from http.cookies import SimpleCookie

        def login(uid):
            response = Response()
            sessions.replace(response, None, uid, secure=True)
            cookie = SimpleCookie(response.headers["set-cookie"])["pm"]
            self.assertTrue(cookie["secure"])
            return cookie.value

        other = login(4)
        with patch.object(sessions, "MAX_PER_USER", 2), ThreadPoolExecutor(max_workers=3) as pool:
            keys = list(pool.map(login, [1, 1, 1]))
        self.assertEqual(sum(sessions.current(key) is not None for key in keys), 2)
        database.delete_profile(1, self.passwords[1])
        self.assertTrue(all(sessions.current(key) is None for key in keys))
        self.assertEqual(sessions.current(other).user_id, 4)
