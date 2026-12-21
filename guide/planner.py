"""Ground plans in reviewed IDs. No street routing, schedules or admission by inference."""

from __future__ import annotations

import math
import re
from datetime import date, timedelta
from functools import lru_cache

from . import geo, window
from .catalog import clean, key, today
from .text import mentions, place_key

FORMATS = ("ideas", "outline", "timed")
STYLES = ("", "food", "planner", "explorer", "slow")
MAX_DAYS = 14
MAX_STOPS = 42
MAX_PER_DAY = 5
THEMES = (
    r"garden|园林|花园",
    r"museum|博物馆",
    r"temple|pagoda|monastery|寺|塔",
    r"canal|street|road|lane|街|巷|运河",
    r"mountain|hill|peak|hike|山|徒步",
    r"food|dining|market|小吃|美食|菜场",
    r"lake|river|water|湖|江|河",
    r"mosque|清真寺",
)


def terms_of(text):
    # A city name shared across titles should not drown out a short distinguishing noun.
    # Overlapping Han bigrams avoid relying on word separators.
    return set(re.findall(r"[a-z0-9]{3,}", text)) | set(re.findall(r"(?=([\u3400-\u9fff]{2}))", text))


def aliases(p):
    for name in (p["name"], p["zh"]):
        if name:
            yield name
            base = re.sub(r"\s*[(（][^()（）]+[)）]$", "", name).strip()
            if base and base != name:
                yield base


def ranked(items, question, style):
    text = place_key(question)
    terms = [word for word in THEMES if re.search(word, text)]
    theme_only = any(re.fullmatch("(?:" + word + ")s?", text) for word in terms)
    areas = {
        p["area"]
        for p in items.values()
        if any(name and mentions(question, name) for name in [p["area"], p["area_zh"]])
    }
    area_terms = {
        token
        for p in items.values()
        if p["area"] in areas
        for token in terms_of(place_key(p["area"] + " " + p["area_zh"]))
    }
    query_terms = (
        terms_of(text) - area_terms - {"the", "and", "for", "can", "with", "from", "that", "you"}
    )

    def score(p):
        full_name = any(mentions(question, s) for s in aliases(p))
        tokens = terms_of(place_key(p["name"] + " " + p["zh"]))
        overlap = len(query_terms & tokens)
        blob = " ".join([p["name"], p["zh"], p["kind"], p["description"], p["description_zh"]])
        matches = sum(bool(re.search(word, blob, re.IGNORECASE)) for word in terms)
        preferred = (
            style == "planner"
            and any(n["topic"] == "booking" for n in p["notes"])
            or style == "explorer"
            and bool(re.search(r"pavilion|gate|lane|hill|巷|亭", blob, re.IGNORECASE))
            or style == "food"
            and (
                any(n["topic"] == "food" for n in p["notes"])
                or bool(re.search(THEMES[5], blob, re.IGNORECASE))
            )
        )
        return (bool(full_name), overlap, matches, preferred, bool(p["notes"]), bool(p["point"]))

    matched = []
    for p in items.values():
        flags = score(p)
        if (areas and p["area"] in areas) or flags[0] or (theme_only and flags[2]):
            matched.append((flags, p))
    matched.sort(key=lambda t: t[0], reverse=True)
    return [row for _, row in matched]


def ordered(ids, items):
    """Minimise straight-line backtracking within each city. Do not infer transit times."""
    points = {i: tuple(map(math.radians, items[i]["point"])) for i in ids if items[i]["point"]}

    @lru_cache(None)
    def km(a, b):
        return geo.arc_km(points[a], points[b])

    def distance(path):
        return sum(km(a, b) for a, b in zip(path, path[1:], strict=False))

    result = []
    for area in dict.fromkeys(items[i]["area"] for i in ids):
        group = [i for i in ids if items[i]["area"] == area]
        result.extend(geo.optimize([i for i in group if i in points], distance))
        result.extend(i for i in group if i not in points)
    return result


def ids_from(raw, items):
    if not isinstance(raw, list) or len(raw) > MAX_STOPS:
        raise ValueError("Invalid selection")
    if any(key(i) not in items for i in raw) or len(set(raw)) != len(raw):
        raise ValueError("Unknown or duplicate stop")
    return list(raw)


def day_count(value):
    if type(value) is not int or not 1 <= value <= MAX_DAYS:
        raise ValueError("Use 1–14 days")
    return value


def split(ids, count):
    """Preserve every chosen stop. Unfilled days stay open."""
    day_count(count)
    if not ids or len(ids) > MAX_PER_DAY * count:
        raise ValueError("Choose fewer places or add days")
    per_day, extra = divmod(len(ids), count)
    groups = []
    for day in range(count):
        n = per_day + int(day < extra)
        groups.append(ids[:n])
        ids = ids[n:]
    return groups


def schedule(groups, start="", style=""):
    """Editable placeholders only. Avoid implying a timed service or a booked slot."""
    if start:
        first = date.fromisoformat(start)
        if first.isoformat() != start or first.year > 9998:
            raise ValueError("Invalid start")
    result = []
    for number, group in enumerate(groups):
        times = {
            0: [],
            1: ["10:00"],
            2: ["10:00" if style == "slow" else "09:30", "14:00"],
            3: ["09:30", "11:30", "14:30"],
            4: ["09:00", "11:00", "14:00", "16:00"],
            5: ["08:30", "10:30", "13:30", "15:30", "17:30"],
        }[len(group)]
        result.append(
            {
                "date": (first + timedelta(days=number)).isoformat() if start else "",
                "stops": [{"id": i, "time": t} for i, t in zip(group, times, strict=True)],
            }
        )
    return result


def checked_days(raw, items):
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_DAYS:
        raise ValueError("Invalid day list")
    ids, result = [], []
    for i, row in enumerate(raw):
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("stops"), list)
            or len(row["stops"]) > MAX_PER_DAY
        ):
            raise ValueError("Invalid stops")
        stamp = clean(row.get("date", ""), 10, optional=True)
        if stamp:
            if date.fromisoformat(stamp).isoformat() != stamp:
                raise ValueError("Invalid date")
            if i and (
                not result[0]["date"]
                or (date.fromisoformat(stamp) - date.fromisoformat(result[0]["date"])).days != i
            ):
                raise ValueError("Dates out of order")
        elif i and result[0]["date"]:
            raise ValueError("Missing date")
        stops = []
        for stop in row["stops"]:
            t = clean(stop["time"], 5)
            if (
                not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", t)
                or stops
                and t <= stops[-1]["time"]
            ):
                raise ValueError("Times must increase within the day")
            ids.append(stop["id"])
            stops.append({"id": stop["id"], "time": t})
        result.append({"date": stamp, "stops": stops})
    if not ids_from(ids, items):
        raise ValueError("No stops selected")
    return result


def build(items, data):
    ids = ids_from(data["ids"], items)
    count = day_count(data["count"])
    if data.get("reorder", True):
        ids = ordered(ids, items)
    return schedule(split(ids, count), data.get("start", ""), data.get("style", ""))


def describe(days, items, zh):
    names = list(
        dict.fromkeys(
            (items[s["id"]]["area_zh"] if zh else "") or items[s["id"]]["area"]
            for day in days
            for s in day["stops"]
        )
    )
    return " → ".join(names[:3]) + (" …" if len(names) > 3 else "")


def suggestions(items, request):
    text = clean(request["question"].replace("\n", " "), 1200)
    style = request.get("style", "")
    if style not in STYLES:
        raise ValueError("Unknown travel style")
    hint = window.bounds(text)
    count = hint[1] if hint else request.get("count")
    days = count if count and type(count) is int and 1 <= count <= MAX_DAYS else None
    dates = window.dates(text, days) if days else []
    day = window.specific_day(text)
    start = dates[0] if dates else day.isoformat() if day else request.get("start", "")
    end = today()
    if start:
        first = date.fromisoformat(start)
        if first.isoformat() != start or first.year > 9998:
            raise ValueError("Invalid start")
        end = max(end, first + timedelta(days=(days or 1) - 1))
    # "In 2030" is enough to withhold expiring advice. It is not an itinerary start.
    if not dates and not day:
        years = [int(y) for y in re.findall(r"(?<!\d)(20\d\d)(?!\d)", text)]
        if years:
            end = max(end, date(max(years), 12, 31))
    picks = ranked(items, text, style)
    return {
        "ids": [p["id"] for p in picks[:MAX_STOPS]],
        "count": days,
        "over": bool(count and not days),
        "start": start,
        "through": end.isoformat(),
        "answer": "",
        "citations": [],
        "engine": "local",
    }
