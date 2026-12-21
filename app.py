"""FastAPI saņem pieprasījumu, nolasa datus un aizpilda HTML veidni."""
import os
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from secrets import compare_digest
from urllib.parse import urlencode
from unicodedata import normalize
from zoneinfo import ZoneInfo

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.datastructures import FormData, UploadFile
from starlette.formparsers import FormParser, MultiPartException, MultiPartParser

import database
import images
import sessions
import validation
from validation import AVATARS, positive_id

# Lokāli nolasa .env, Render izmanto serverī iestatītos mainīgos.
load_dotenv()
from mcp_server import mcp


@asynccontextmanager
async def lifespan(app):
    # Vienā procesā palaižam gan tīmekļa lapu, gan lasīšanas rīkus.
    async with mcp.session_manager.run():
        yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"))
app.mount("/mcp", mcp.streamable_http_app())
secure = bool(os.getenv("RENDER_EXTERNAL_HOSTNAME"))


def avatar_file(person):
    # Sākotnējām četrām ikonām datubāzē bija emocijzīmes.
    code = str(person["avatar"])
    if code in AVATARS:
        return code
    return {"🌸": "1", "🌿": "2", "🌻": "3", "🦋": "4"}.get(code, "1")


templates.env.globals.update(avatars=AVATARS, avatar_file=avatar_file)


def redirect(path):
    # Pēc formas iesniegšanas pārlūks atver lapu no jauna bez atkārtota POST.
    return RedirectResponse(path, status_code=303)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.middleware("http")
async def check_session(request: Request, call_next):
    # MCP ir atsevišķs protokols. Profila sesiju vajag tikai lapas formām.
    path = request.url.path
    if path == "/mcp":
        request.scope["path"] = "/mcp/"
        request.scope["raw_path"] = b"/mcp/"
    if path.startswith(("/static/", "/mcp/")) or path in ("/mcp", "/health"):
        return await call_next(request)

    key = request.cookies.get("pm")
    session = sessions.current(key)
    # Arī citā logā vai servera procesā dzēsts profils vairs nedrīkst darboties.
    if session and session.user_id:
        try:
            exists = await run_in_threadpool(database.user_exists, session.user_id)
        except psycopg.Error as exc:
            return await unavailable(request, exc)
        if not exists:
            sessions.revoke_user(session.user_id)
            session = None
    cookie = None
    if path not in ("/login", "/join") and (not session or not session.user_id):
        # Pirms pieteikšanās atceramies tikai pasākuma numuru.
        number = path.removeprefix("/events/")
        target = f"?event={number}" if number.isdigit() else ""
        return redirect("/login" + target)
    if not session:
        if request.method != "GET":
            return redirect("/login")
        cookie = PlainTextResponse()
        session = sessions.replace(cookie, key, None, secure)

    request.state.session = session
    if request.method == "POST":
        # Formas marķierim jāsakrīt ar šajā sesijā izveidoto.
        try:
            form = await read_form(request)
        except OverflowError:
            reason = "Attēls nedrīkst pārsniegt 10 MiB." if path == "/ideas/save" else "Forma ir pārāk liela."
            return PlainTextResponse(reason, 413)
        except (MultiPartException, ValueError):
            return PlainTextResponse("Pārbaudi formu un izvēlies ne vairāk kā vienu attēlu.", 400)
        if not compare_digest(form.get("csrf", "").encode(), session.csrf.encode()):
            await form.close()
            return PlainTextResponse("Atjauno lapu un mēģini vēlreiz.", 403)
        request.state.form = form

    try:
        response = await call_next(request)
    finally:
        if request.method == "POST":
            await form.close()
    if cookie is not None:
        response.headers["set-cookie"] = cookie.headers["set-cookie"]
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' blob: https: http:; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    return response


def page(request, template, error="", **data):
    # Šie lauki ir pieejami visām veidnēm, arī navigācijai.
    session = request.state.session
    people = database.users() if session.user_id else []
    user = next((p for p in people if p["id"] == session.user_id), None)
    context = dict(user=user, users=people, csrf=session.csrf, error=error,
                   form=FormData(), q="", category="", edit_id=None, vote_index=None)
    context.update(data)
    return templates.TemplateResponse(request=request, name=template + ".html",
                                      context=context, status_code=400 if error else 200)


@app.get("/login")
def login_page(request: Request):
    return page(request, "login", next_event=request.query_params.get("event", ""),
                deleted=request.query_params.get("deleted") == "1")


@app.post("/login")
def login(request: Request):
    form = request.state.form
    ip = request.client.host if request.client else "local"
    nickname = normalize("NFC", form.get("nickname", "").strip())
    # Vārda rakstība nedrīkst mainīt mēģinājumu skaitītāju.
    account = ("login", nickname.casefold()[:64])
    if not sessions.allowed(ip, account):
        return PlainTextResponse("Pārāk daudz mēģinājumu. Pagaidi piecas minūtes.", 429)
    uid = database.authenticate(nickname, form.get("password", ""))
    if not uid:
        return page(request, "login", "Pārbaudi vārdu un paroli.", form=form,
                    next_event=form.get("next_event", ""))
    sessions.success(ip, account)
    event = form.get("next_event", "")
    response = redirect("/events/" + event if event.isdigit() else "/")
    sessions.replace(response, request.cookies.get("pm"), uid, secure)
    return response


@app.post("/logout")
def logout(request: Request):
    # Dzēšam gan servera sesiju, gan pārlūka sīkdatni.
    sessions.logout(request.cookies.get("pm"))
    response = redirect("/login")
    response.delete_cookie("pm")
    return response


@app.get("/profile")
def profile(request: Request):
    return page(request, "profile", saved=request.query_params.get("saved") == "1")


@app.post("/profile")
def save_profile(request: Request):
    # Profilu nosaka sesija, pat ja formā kāds pievieno svešu ID.
    form = request.state.form
    try:
        database.update_profile(request.state.session.user_id, form.get("nickname", ""),
                                form.get("avatar", ""))
    except ValueError as exc:
        return page(request, "profile", str(exc), form=form)
    return redirect("/profile?saved=1")


@app.post("/profile/invite")
def invite(request: Request):
    token = database.create_invite(request.state.session.user_id)
    return page(request, "profile", invite_token=token)


@app.post("/profile/delete")
def delete_profile(request: Request):
    # Profila ID vienmēr ņemam no sesijas. Forma drīkst apstiprināt tikai savu dzēšanu.
    uid = request.state.session.user_id
    form = request.state.form
    if form.get("confirm") != "1":
        return page(request, "profile", "Apstiprini sava profila dzēšanu.", delete_error=True)
    ip = request.client.host if request.client else "local"
    account = ("delete", uid)
    if not sessions.allowed(ip, account):
        return PlainTextResponse("Pārāk daudz mēģinājumu. Pagaidi piecas minūtes.", 429)
    try:
        database.delete_profile(uid, form.get("password", ""))
    except ValueError as exc:
        return page(request, "profile", str(exc), delete_error=True)
    sessions.success(ip, account)
    sessions.revoke_user(uid)
    response = redirect("/login?deleted=1")
    response.delete_cookie("pm")
    return response


@app.get("/join")
def join_page(request: Request):
    return page(request, "join")


@app.post("/join")
def join(request: Request):
    form = request.state.form
    try:
        uid = database.register(form.get("token", ""), form.get("nickname", ""),
                                form.get("avatar", ""), form.get("password", ""))
    except ValueError as exc:
        return page(request, "join", str(exc), form=form)
    # Pēc reģistrācijas jaunajam profilam izveidojam savu sesiju.
    response = redirect("/profile")
    sessions.replace(response, request.cookies.get("pm"), uid, secure)
    return response


@app.get("/")
@app.get("/events")
def home(request: Request, q: str = ""):
    # Sesijas ID nodrošina, ka sarakstā ir tikai mani pasākumi.
    rows = database.events(request.state.session.user_id, q)
    return page(request, "home", events=rows, q=q)


@app.get("/ideas")
def ideas(request: Request, q: str = "", category: str = "", edit_id: int | None = None):
    rows = database.ideas(request.state.session.user_id, q, category)
    return page(request, "ideas", ideas=rows, q=q, category=category, edit_id=edit_id)


@app.post("/ideas/save")
def save_idea(request: Request):
    # Ja nav idejas ID, izveidojam jaunu ierakstu. Citādi labojam esošo.
    form = request.state.form
    uid = request.state.session.user_id
    idea_id = None
    try:
        idea_id = positive_id(form["idea_id"]) if form.get("idea_id") else None
        database.save_idea(uid, idea_id, form)
    except ValueError as exc:
        message = str(exc)
        if getattr(form.get("image"), "filename", None):
            message += " Pēc labošanas izvēlies attēlu vēlreiz."
        return page(request, "ideas", message, form=form, ideas=database.ideas(uid), edit_id=idea_id)
    return redirect("/ideas")


@app.post("/ideas/{idea_id}/delete")
def delete_idea(request: Request, idea_id: int):
    database.delete_idea(request.state.session.user_id, positive_id(idea_id))
    return redirect("/ideas")


@app.get("/events/new")
def plan(request: Request):
    return page(request, "plan", today=validation.riga_today().isoformat())


@app.post("/events/new")
def create_event(request: Request):
    # Vairākas atzīmētas dalībnieces veido sarakstu ar vienu lauka nosaukumu.
    form = request.state.form
    data = dict(form, participant_ids=form.getlist("participant_ids"))
    try:
        event_id = database.create_event(request.state.session.user_id, data)
    except ValueError as exc:
        return page(request, "plan", str(exc), form=form, today=validation.riga_today().isoformat())
    return redirect(f"/events/{event_id}")


def calendar_url(event):
    if event["status"] != "confirmed":
        return None
    if event["duration"] is None:
        # Beigu datums nav ieskaitīts. Arī pulksteņa maiņas dienā tā ir viena diena.
        day = date.fromisoformat(event["start_at"])
        dates = f"{day:%Y%m%d}/{day + timedelta(days=1):%Y%m%d}"
    else:
        # Stundu pasākumiem Google saņem UTC laiku ar pareizo Rīgas nobīdi.
        local = datetime.fromisoformat(event["start_at"]).replace(tzinfo=ZoneInfo("Europe/Riga"))
        start = local.astimezone(timezone.utc)
        end = start + timedelta(hours=event["duration"])
        dates = f"{start:%Y%m%dT%H%M%SZ}/{end:%Y%m%dT%H%M%SZ}"
    chosen = [i for i in event["ideas"] if i["id"] in (event["activity_id"], event["food_id"])]
    details = [event["description"]] + [f"{i['title']} {i['url']}" for i in chosen]
    params = dict(action="TEMPLATE", text=event["title"], location=event["city"],
                  dates=dates,
                  details="\n".join(details), ctz="Europe/Riga")
    return "https://calendar.google.com/calendar/render?" + urlencode(params)


@app.get("/events/{event_id}")
def event_page(request: Request, event_id: int, vote_index: int | None = None):
    event = database.event(request.state.session.user_id, positive_id(event_id))
    return page(request, "event", event=event, calendar_url=calendar_url(event), vote_index=vote_index)


@app.post("/events/{event_id}/{action}")
def change_event(request: Request, event_id: int, action: str):
    # Katrai pogai sava darbība. Atļaujas atkārtoti pārbauda datubāzes funkcija.
    uid = request.state.session.user_id
    form = request.state.form
    event_id = positive_id(event_id)
    path = f"/events/{event_id}"
    try:
        if action == "availability":
            database.save_availability(uid, event_id, form.getlist("slots"))
        elif action == "vote":
            liked = {"1": True, "0": False}.get(form.get("liked"))
            database.vote(uid, event_id, positive_id(form.get("idea_id")), liked)
        elif action == "confirm":
            database.confirm(uid, event_id, form)
            return redirect(path)
        else:
            return PlainTextResponse("Darbība nav atrasta.", 404)
    except ValueError as exc:
        event = database.event(uid, event_id)
        return page(request, "event", str(exc), event=event, calendar_url=calendar_url(event), form=form)
    event = database.event(uid, event_id)
    return redirect(path + ("#results" if event["complete"] else "#vote"))


# Neizpaužam tehniskus datubāzes paziņojumus vai savienojuma informāciju.
@app.exception_handler(psycopg.Error)
async def unavailable(request, exc):
    return PlainTextResponse("Datus neizdevās saglabāt vai nolasīt. Mēģini vēlreiz.", 503)


@app.exception_handler(PermissionError)
async def forbidden(request, exc):
    return PlainTextResponse(str(exc), 403)


@app.exception_handler(LookupError)
async def missing(request, exc):
    return PlainTextResponse("Ieraksts nav atrasts.", 404)


@app.exception_handler(ValueError)
async def invalid(request, exc):
    return PlainTextResponse(str(exc), 400)


async def read_form(request):
    # Tikai idejas formai atļaujam vienu failu papildus ierastajiem 64 KiB.
    multipart = request.headers.get("content-type", "").split(";")[0].strip().lower() == "multipart/form-data"
    allow_image = multipart and request.url.path == "/ideas/save"
    limit = 65536 + (images.MAX_FILE if allow_image else 0)
    size = 0

    async def limited_stream():
        nonlocal size
        async for part in request.stream():
            size += len(part)
            if size > limit:
                raise OverflowError
            yield part

    if not multipart:
        return await FormParser(request.headers, limited_stream()).parse()
    parser = MultiPartParser(request.headers, limited_stream(), max_files=int(allow_image),
                             max_fields=20 if allow_image else 1000, max_part_size=65536)
    form = await parser.parse()
    for key, value in form.multi_items():
        if isinstance(value, UploadFile):
            if key != "image" or len(form.getlist("image")) != 1:
                await form.close()
                raise ValueError
            size -= value.size
    if size > 65536:
        await form.close()
        raise OverflowError
    return form


@app.get("/photos/{collection}/{idea_id}")
def photo(request: Request, collection: str, idea_id: int):
    stored = database.photo(request.state.session.user_id, collection, positive_id(idea_id))
    return Response(images.jpeg(stored), media_type="image/jpeg",
                    headers={"X-Content-Type-Options": "nosniff"})
