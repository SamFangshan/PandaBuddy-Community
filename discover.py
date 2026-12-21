"""Build a review queue from a city title. No automatic admission to the guide."""

import argparse
import json
import re
import sys
from urllib.parse import urlencode

from collect import HOME, atomic
from guide.catalog import clean, encode, key, today
from guide.sources import fetch, values, wiki_url

SEARCH = "https://en.wikipedia.org/w/api.php?"
SIGHT = re.compile(
    r"\b(garden|pavilion|museum|park|temple|pagoda|mosque|monastery|abbey|"
    r"palace|mount|mountain|gallery|shrine|tomb|mausoleum|zoo|theatre|botanical|"
    r"lake|beach|island|grottoes|church|waterfall|historic|gate|town|square|"
    r"village|bridge|street|market|wall|fort|road|cathedral|ruins|wharf|opera)s?\b",
    re.IGNORECASE,
)
TRANSIT = re.compile(r"\b(station|airport|terminal|metro|railway|ferry)\b", re.IGNORECASE)
SKIP = re.compile(
    r"\b(collapse|fire of|disaster|high school|subdistrict|district|county|"
    r"battle|accident|siege|attack|prison|explosion|hospital)\b",
    re.IGNORECASE,
)


def classify(title):
    if SKIP.search(title):
        return "other"
    if TRANSIT.search(title):
        return "transport"
    return "sight" if SIGHT.search(title) else "other"


def discover(city, radius, read=fetch):
    city = clean(city, 110)
    if type(radius) is not int or not 10 <= radius <= 10000:
        raise ValueError("Radius must be 10 to 10000 metres")
    data = json.loads(read(wiki_url([city])))["entities"]
    if len(data) != 1:
        raise ValueError("Ambiguous title")
    entity = next(iter(data.values()))
    if "Q148" not in [v["id"] for v in values(entity, "P17")]:
        raise ValueError("Use a specific China city title or an approved manual source")
    coords = [p for p in values(entity, "P625") if p.get("globe", "").endswith("/Q2")]
    if len(coords) != 1:
        raise ValueError("No unique centre. Use the wiki command with individual titles.")
    lat, lon = coords[0]["latitude"], coords[0]["longitude"]
    url = SEARCH + urlencode(
        {
            "action": "query",
            "list": "geosearch",
            "gscoord": f"{lat}|{lon}",
            "gsradius": radius,
            "gslimit": 120,
            "gsnamespace": 0,
            "format": "json",
        }
    )
    rows = json.loads(read(url))["query"]["geosearch"]
    results = []
    for row in rows:
        title = clean(row["title"], 200)
        results.append(
            {
                "title": title,
                "queue": classify(title),
                "metres": round(row["dist"]),
                "page": "https://en.wikipedia.org/?curid=" + str(int(row["pageid"])),
            }
        )
    return {
        "title": city,
        "radius": radius,
        "retrieved": today().isoformat(),
        "centre": [lat, lon],
        "id": entity["id"],
        "source": url,
        "candidates": results,
    }


def run(home, name, city=None, radius=10000):
    target = home / "queues" / (key(name) + ".json")
    previous = json.loads(target.read_bytes()) if target.exists() else {}
    if not city:
        city, radius = previous["title"], previous["radius"]
    candidate = discover(city, radius)
    results = candidate["candidates"]
    if not results:
        raise ValueError("No results. Check the title or use another source.")
    old = {r["title"] for r in previous.get("candidates", [])}
    atomic(target, encode(candidate))
    print("Review the centre and title", candidate["id"], candidate["centre"])
    print("Candidates only. A name match does not confirm visitor access.")
    for group in ("sight", "transport", "other"):
        entries = [r for r in results if r["queue"] == group]
        print(group.upper(), len(entries))
        if group != "other":
            for r in entries:
                print(" " if r["title"] in old else "+", r["title"], r["page"])
    print("Full queue", target)
    if len(results) == 120:
        print("Limit reached. Try another district centre for outlying places.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("name", help="Short local collection key")
    cli.add_argument("city", nargs="?", help="English Wikipedia title. Omit to repeat a search.")
    cli.add_argument("--radius", type=int, default=10000)
    args = cli.parse_args()
    try:
        run(HOME, args.name, args.city, args.radius)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit("Discovery stopped: " + str(exc))
