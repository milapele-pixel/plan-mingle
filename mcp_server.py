"""Trīs publiski, tikai lasoši demonstrācijas rīki."""

import os
from datetime import date, datetime, timedelta

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from psycopg import Error

import database

# Papildus vietējām adresēm pieņemam konkrētās Render lietotnes adresi.
hosts = ["localhost:*", "127.0.0.1:*", "[::1]:*", "testserver"]
origins = ["http://localhost:*", "http://127.0.0.1:*", "https://claude.ai"]
if hostname := os.getenv("RENDER_EXTERNAL_HOSTNAME"):
    hosts.append(hostname)
    origins.append("https://" + hostname)
mcp = FastMCP("PlanMingle", streamable_http_path="/", stateless_http=True,
              transport_security=TransportSecuritySettings(allowed_hosts=hosts, allowed_origins=origins))
read_only = ToolAnnotations(readOnlyHint=True, destructiveHint=False)


def load(event):
    # Klientam neatklājam datubāzes kļūdu tehniskās detaļas.
    try:
        return database.demo_event(event)
    except LookupError as exc:
        return {"error": str(exc)}
    except Error:
        return {"error": "Datubāze pašlaik nav pieejama."}


def progress(row):
    # Atgriežam kopskaitu, neizpaužot atsevišķas balsis.
    return dict(id=row["id"], title=row["title"], status=row["status"], complete=row["complete"],
                all_day=row["duration"] is None, start_at=row["start_at"],
                votes=row["vote_count"], expected_votes=row["participant_count"] * row["idea_count"])


def availability_summary(people):
    unavailable = [p["nickname"] for p in people if p["unavailable"]]
    waiting = [p["nickname"] for p in people if not p["submitted"]]
    if unavailable:
        message = f"Nevienā piedāvātajā laikā netiek {', '.join(unavailable)}. Iesniegta tukša izvēle."
    else:
        message = "Neviena dalībniece nav iesniegusi tukšu izvēli."
    return dict(unavailable=unavailable, waiting=waiting, availability_message=message)


@mcp.tool(annotations=read_only)
def get_event_status(event: str | int) -> dict:
    """Pēc pasākuma ID vai nosaukuma noskaidro pieejamības un balsošanas statusu.
    Nosauc arī tās, kuras netiek nevienā laikā (unavailable). Viņas iesniedza tukšu
    izvēli un ir iekļautas submitted. Par vēl neatbildējušajām (waiting) pieejamība nav zināma.
    """
    row = load(event)
    if "error" in row:
        return row
    people = row["participants"]
    return dict(**progress(row), submitted=[p["nickname"] for p in people if p["submitted"]],
                **availability_summary(people))


@mcp.tool(annotations=read_only)
def find_best_dates(event: str | int) -> dict:
    """Pēc ID vai nosaukuma atrodi kopīgos vai labākos daļējos intervālus.
    Nosauc, kas netiek nevienā laikā (unavailable) un kas vēl nav atbildējusi (waiting).
    Katra intervāla missing rāda, kuras atbildējušās netiek uz visu šo intervālu.
    Visai dienai end_at ir nākamais datums, ko neieskaita.
    """
    row = load(event)
    if "error" in row:
        return row
    # Visa intervāla sākumu un beigas norādām pēc Rīgas laika.
    intervals = []
    for window in row["best_times"]:
        if row["duration"] is None:
            end_at = (date.fromisoformat(window["start_at"]) + timedelta(days=1)).isoformat()
        else:
            end = datetime.fromisoformat(window["start_at"]) + timedelta(hours=row["duration"])
            end_at = end.isoformat(timespec="minutes")
        intervals.append(dict(window, end_at=end_at))
    result = dict(id=row["id"], title=row["title"], duration_hours=row["duration"],
                  all_day=row["duration"] is None,
                  timezone="Europe/Riga", invited=row["participant_count"], intervals=intervals,
                  missing_meaning="Atbildējušās, kuras netiek uz visu konkrēto intervālu. Daļa var tikt citā laikā.",
                  **availability_summary(row["participants"]))
    if not intervals:
        result["message"] = "Piemērots laiks nav atrasts."
    return result


@mcp.tool(annotations=read_only)
def get_voting_results(event: str | int) -> dict:
    """Pēc ID vai nosaukuma saņem kategoriju topus un atbalsta procentus. Līdz visām balsīm rāda tikai progresu."""
    row = load(event)
    if "error" in row:
        return row
    result = progress(row)
    if row["complete"]:
        # Rīka atbildē iekļaujam tikai publiskos kopsavilkuma laukus.
        result["results"] = [{key: item[key] for key in ("category", "title", "rank", "likes", "percent")}
                             for item in row["results"]]
    return result
