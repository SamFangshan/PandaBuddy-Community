"""Small public-feed adapters. Request URLs never come from a browser or a model."""

import json
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .catalog import clean, note, place, today

AGENT = "PandaBuddy-Community/1.0 (https://github.com/SamFangshan/PandaBuddy-Community)"
UNESCO = (
    "https://data.unesco.org/api/explore/v2.1/catalog/datasets/whc001/records"
    "?select=id_no,name_en,name_zh,category,date_inscribed,iso_codes,coordinates"
    "&where=iso_codes%3D%22CN%22&order_by=id_no&limit=100"
)
WIKI = "https://www.wikidata.org/w/api.php?"
LIMIT = 12 * 1024 * 1024


def fetch(url):
    request = Request(url, headers={"User-Agent": AGENT, "Accept": "application/json"})
    with urlopen(request, timeout=30) as response:
        data = response.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Feed too large. Split the collection.")
    return data


def wiki_url(titles):
    if not 1 <= len(titles) <= 18 or any("|" in t for t in titles):
        raise ValueError("Use 1–18 English article titles per collection")
    return WIKI + urlencode(
        {
            "action": "wbgetentities",
            "sites": "enwiki",
            "titles": "|".join(clean(t, 120) for t in titles),
            "props": "labels|descriptions|claims",
            "languages": "en|zh|zh-hans",
            "format": "json",
            "redirects": "yes",
        }
    )


def values(entity, prop):
    claims = entity.get("claims", {}).get(prop, [])
    live = [c for c in claims if c.get("rank") != "deprecated"]
    best = [c for c in live if c.get("rank") == "preferred"] or live
    return [
        c["mainsnak"]["datavalue"]["value"]
        for c in best
        if c.get("mainsnak", {}).get("snaktype") == "value"
    ]


def wikidata(payload, spec, checked):
    rows = payload["entities"]
    issues = []
    if len(rows) != len(spec["titles"]):
        issues.append("title count differs, check redirects or duplicate aliases")
    for qid, entity in rows.items():
        if not re.fullmatch(r"Q[1-9][0-9]*", qid) or entity.get("id") != qid:
            # Only echo the local argument number. Don't print remote text to a terminal.
            title = entity.get("title")
            number = spec["titles"].index(title) + 1 if title in spec["titles"] else None
            issues.append(f"unresolved title #{number}" if number else "invalid entity ID")
            continue
        countries = [v["id"] for v in values(entity, "P17")]
        if not countries:
            issues.append(f"{qid} missing country (P17)")
        elif "Q148" not in countries:
            issues.append(f"{qid} outside the selected country")
    if issues:
        raise ValueError("Review this group before retrying. " + ". ".join(issues[:20]))

    for qid, entity in rows.items():

        def label(part, *langs, entity=entity):
            table = entity.get(part, {})
            return next((table[lang]["value"] for lang in langs if lang in table), "")

        points = [
            p
            for p in values(entity, "P625")
            if p["globe"].endswith("/Q2") and p.get("latitude") is not None
        ]
        coord = None
        if len(points) == 1:
            coord = [points[0]["latitude"], points[0]["longitude"]]
        yield {
            "id": qid.lower(),
            "area": spec["area"],
            "area_zh": spec["area_zh"],
            "name": label("labels", "en"),
            "zh": label("labels", "zh-hans", "zh"),
            "description": label("descriptions", "en"),
            "description_zh": label("descriptions", "zh-hans", "zh"),
            "point": coord,
            "checked": checked,
            "source": "https://www.wikidata.org/wiki/" + qid,
        }


def heritage(payload, checked):
    rows = payload["results"]
    if len(rows) != payload["total_count"] or len(rows) < 55:
        raise ValueError("Incomplete UNESCO page or unexpected count")
    for row in rows:
        identity = str(row["id_no"])
        if (
            not identity.isdigit()
            or "CN" not in row["iso_codes"]
            or row["category"] not in ("Cultural", "Mixed", "Natural")
        ):
            raise ValueError("Invalid or out-of-scope UNESCO record")
        geo = (row.get("coordinates") or {}).get("geometry", {})
        points = geo.get("coordinates") if geo.get("type") == "MultiPoint" else None
        # A serial property may span provinces. Never pin it to its first component.
        coord = list(reversed(points[0])) if points and len(points) == 1 else None
        year = str(int(row["date_inscribed"]))
        yield {
            "id": "wh-" + identity,
            "area": "World Heritage",
            "area_zh": "世界遗产",
            "name": row["name_en"],
            "zh": row.get("name_zh") or "",
            "kind": row["category"],
            "description": row["category"] + " heritage · Inscribed in " + year,
            "description_zh": year + " 年列入世界遗产名录",
            "point": coord,
            "checked": checked,
            "source": "https://whc.unesco.org/en/list/" + identity + "/",
        }


def normalize(raw, spec):
    if len(raw) > LIMIT:
        raise ValueError("Source file too large")
    obj = json.loads(raw)
    checked = today().isoformat()
    notes = []
    if spec["type"] == "unesco":
        rows = heritage(obj, checked)
    elif spec["type"] == "wikidata":
        rows = wikidata(obj, spec, checked)
    else:
        if not isinstance(obj, dict) or not obj or set(obj) - {"places", "notes"}:
            raise ValueError("Expected a JSON object with places or notes")
        rows = obj.get("places", [])
        notes = [note(row) for row in obj.get("notes", [])]
    places = sorted((place(row) for row in rows), key=lambda p: p["id"])
    if not places and not notes:
        raise ValueError("Refusing empty input")
    return {"places": places, "notes": notes, "spec": spec}
