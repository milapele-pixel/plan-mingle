"""Vieni un tie paši aprēķini tīmekļa lapai un Claude."""

from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal


# Saglabājam visus vienlīdz labos intervālus un cilvēku skaitu katrā stundā.
def schedule(row, participants, availability):
    days = [(row["start_date"] + timedelta(days=i)).isoformat()
            for i in range((row["end_date"] - row["start_date"]).days + 1)]
    free = defaultdict(set)
    for cell in availability:
        free[cell["slot"]].add(cell["user_id"])

    best = []
    maximum = 0
    for day in days:
        for hour in range(8, 24 - row["duration"]):
            start = datetime.fromisoformat(f"{day}T{hour:02}:00")
            # Kopu šķēlumā paliek tikai tās pašas personas visās secīgajās stundās.
            people = set.intersection(*(free[start + timedelta(hours=i)]
                                        for i in range(row["duration"])))
            if not people or len(people) < maximum:
                continue
            if len(people) > maximum:
                maximum = len(people)
                best.clear()
            missing = [p["nickname"] for p in participants if p["submitted"] and p["id"] not in people]
            best.append(dict(start_at=start.isoformat(timespec="minutes"),
                             count=maximum, missing=missing))
    heatmap = {t.isoformat(timespec="minutes"): len(ids) for t, ids in free.items()}
    return dict(days=days, heatmap=heatmap, best_times=best)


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
