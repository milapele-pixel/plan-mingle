"""Formu pārbaudes serverī. Kļūdas parādām lietotājai latviski."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from unicodedata import normalize
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import images

AVATARS = {"1": "Zieds", "2": "Lapas", "3": "Saulespuķe", "4": "Tauriņš",
           "5": "Mēness", "6": "Ķirši", "7": "Kalni", "8": "Kaķis"}


# Noņemam liekās atstarpes un pārbaudām teksta garumu.
def field(data, key, label, limit, required=False):
    value = str(data.get(key) or "").strip()
    if required and not value:
        raise ValueError(f"Aizpildi lauku “{label}”.")
    if len(value) > limit or "\x00" in value:
        raise ValueError(f"Pārbaudi lauku “{label}” (līdz {limit} rakstzīmēm).")
    return value


# Saliktus burtus ar diakritiskajām zīmēm glabājam vienādā formā.
def nickname(value):
    name = normalize("NFC", (value or "").strip())
    if not 1 <= len(name) <= 30 or not name.isprintable():
        raise ValueError("Ievadi vārdu ar 1 līdz 30 rakstzīmēm.")
    return name


def profile(name, avatar):
    if avatar not in AVATARS:
        raise ValueError("Izvēlies kādu no piedāvātajām ikonām.")
    return nickname(name), avatar


# Eiro summas apstrādājam ar precīziem decimālskaitļiem.
def money(value):
    if value is None or not str(value).strip():
        return None  # Nezināma cena atšķiras no 0 €.
    try:
        amount = Decimal(str(value).strip().replace(",", "."))
        if amount.is_finite() and 0 <= amount <= 99999999 and amount == amount.quantize(Decimal(".01")):
            return amount.quantize(Decimal(".01"))
    except InvalidOperation:
        pass
    raise ValueError("Cena vai budžets jānorāda no 0 līdz 99999999 € ar ne vairāk kā divām zīmēm aiz komata.")


# Pieņemam tikai tīmekļa saites ar servera nosaukumu.
def link(data, key):
    value = field(data, key, "Saite", 2048)
    if not value:
        return ""
    try:
        parts = urlsplit(value)
        if (parts.scheme in ("https", "http") and parts.hostname and parts.username is None
                and not any(c.isspace() or c == "\\" for c in value)):
            return value
    except ValueError:
        pass
    raise ValueError("Ievadi pilnu http:// vai https:// saiti bez atstarpēm.")


# Ideju un pasākumu kopīgie lauki.
def common(data, categories):
    title = field(data, "title", "Nosaukums", 120, True)
    city = field(data, "city", "Pilsēta", 80, True)
    if data.get("category") not in categories:
        raise ValueError("Izvēlies derīgu kategoriju.")
    return dict(title=title, city=city, category=data["category"])


# Personīgās idejas papildu lauki ir neobligāti.
def idea(data):
    return dict(**common(data, ("activity", "food")), price=money(data.get("price")),
                url=link(data, "url"), note=field(data, "note", "Piezīme", 1000),
                image_url=images.from_form(data))


# ID jāiekļaujas PostgreSQL integer diapazonā.
def positive_id(value):
    try:
        number = int(str(value))
        if 0 < number <= 2147483647:
            return number
    except ValueError:
        pass
    raise ValueError("Pārbaudi izvēlēto ierakstu.")


# Servera atrašanās vieta nedrīkst mainīt Rīgas kalendāra dienu.
def riga_today():
    return datetime.now(ZoneInfo("Europe/Riga")).date()


# Kalendārā iekļaujam abas robeždienas.
def event(data):
    result = common(data, ("activity", "food", "both"))
    try:
        start = date.fromisoformat(str(data.get("start_date")))
        end = date.fromisoformat(str(data.get("end_date")))
    except ValueError:
        raise ValueError("Norādi sākuma un beigu datumu.") from None
    if start < riga_today():
        raise ValueError("Sākuma datums nedrīkst būt pagātnē. Izvēlies šodienu vai vēlāku datumu.")
    if start > end:
        raise ValueError("Beigu datums nedrīkst būt pirms sākuma datuma.")
    if (end - start).days >= 31:
        raise ValueError("Izvēlies ne vairāk kā 31 dienu.")
    if data.get("all_day") == "1":
        # Kalendāra dienas ilgums mainās, pārejot uz ziemas vai vasaras laiku.
        duration = None
        if end == date.max:
            raise ValueError("Izvēlies agrāku datumu, lai varētu aprēķināt nākamo dienu.")
    elif "all_day" not in data:
        try:
            duration = int(str(data.get("duration")))
        except ValueError:
            duration = 0
        if not 1 <= duration <= 15:
            raise ValueError("Ilgumam jābūt no 1 līdz 15 veselām stundām.")
    else:
        raise ValueError("Pārbaudi pasākuma ilguma izvēli.")
    return dict(**result, start_date=start, end_date=end, duration=duration,
                description=field(data, "description", "Apraksts", 2000),
                budget=money(data.get("budget")))


# Visam intervālam jāiekļaujas vienā dienā pēc Rīgas laika.
def slot(value, row, duration=1):
    if row["duration"] is None:
        # Visas dienas atzīmei pieņemam tikai datumu, datubāzē glabājam pusnakti.
        try:
            day = date.fromisoformat(str(value))
            if day.isoformat() == value and row["start_date"] <= day <= row["end_date"]:
                return datetime.combine(day, datetime.min.time())
        except ValueError:
            pass
        raise ValueError("Izvēlies datumu pasākuma robežās bez pulksteņa laika.")
    try:
        moment = datetime.strptime(str(value), "%Y-%m-%dT%H:00")
        if (row["start_date"] <= moment.date() <= row["end_date"]
                and 8 <= moment.hour <= 23 - duration):
            return moment
    except ValueError:
        pass
    raise ValueError("Izvēlies laiku pasākuma datumu robežās no 08.00 līdz 23.00.")
