"""Vieni un tie paši aprēķini tīmekļa lapai un Claude."""

from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal

MONTH_NAMES = ("Janvāris", "Februāris", "Marts", "Aprīlis", "Maijs", "Jūnijs",
               "Jūlijs", "Augusts", "Septembris", "Oktobris", "Novembris", "Decembris")


def slot_key(moment, duration):
    # Visas dienas izvēlē pusnakti lietotājai nerādām.
    return moment.date().isoformat() if duration is None else moment.isoformat(timespec="minutes")


# Saglabājam visus vienlīdz labos intervālus un cilvēku skaitu katrā lauciņā.
def schedule(row, participants, availability):
    # Kalendārā iekļaujam abas robeždienas. Pirmdienas numurs ir 0.
    months = {}
    weekday = {}
    for i in range((row["end_date"] - row["start_date"]).days + 1):
        day = row["start_date"] + timedelta(days=i)
        heading = f"{MONTH_NAMES[day.month - 1]} {day.year}"
        months.setdefault(heading, []).append(day.isoformat())
        weekday[day.isoformat()] = day.weekday()
    days = list(weekday)
    day_counts = dict.fromkeys(days, 0)
    free = defaultdict(set)
    for cell in availability:
        free[cell["slot"]].add(cell["user_id"])

    best = []
    maximum = 0
    duration = row["duration"]
    # Visai dienai ir tikai viens lauciņš ar datuma sākumu.
    hours = (0,) if duration is None else range(8, 24 - duration)
    for day in days:
        for hour in hours:
            start = datetime.fromisoformat(f"{day}T{hour:02}:00")
            # Kopu šķēlumā paliek tikai tās pašas personas visās secīgajās stundās.
            people = set.intersection(*(free[start + timedelta(hours=i)]
                                        for i in range(duration or 1)))
            # Dienas labāko sakritību saglabājam arī tad, ja citā dienā tiek vairāk cilvēku.
            day_counts[day] = max(day_counts[day], len(people))
            if not people or len(people) < maximum:
                continue
            if len(people) > maximum:
                maximum = len(people)
                best.clear()
            missing = [p["nickname"] for p in participants if p["submitted"] and p["id"] not in people]
            best.append(dict(start_at=slot_key(start, duration),
                             count=maximum, missing=missing))
    heatmap = {slot_key(t, duration): len(ids) for t, ids in free.items()}
    return dict(days=days, heatmap=heatmap, best_times=best,
                day_counts=day_counts, months=months, weekday=weekday)


# Katras kategorijas vietas skaitām no jauna.
def ranking(ideas, participant_count):
    results = []
    for category in ("activity", "food"):
        group = [i for i in ideas if i["category"] == category]
        group.sort(key=lambda i: (-i["likes"], i["id"]))
        last = None
        for position, item in enumerate(group, 1):
            if item["likes"] != last:
                rank = position
                last = item["likes"]
            percent = round(item["likes"] * 100 / participant_count, 1)
            results.append(dict(item, rank=rank, percent=percent))
    return results


# Summējam zināmās cenas un atzīmējam, vai kādas trūkst.
def costs(ideas, activity_id, food_id):
    prices = [i["price"] for i in ideas if i["id"] in (activity_id, food_id)]
    return dict(total=sum((p for p in prices if p is not None), Decimal(0)),
                unknown_price=None in prices)
