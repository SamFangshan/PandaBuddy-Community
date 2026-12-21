"""Record what can be rebuilt and expose gaps that still need an editor."""

import csv
import io
import json
from collections import Counter
from datetime import timedelta

from .catalog import current, digest, encode, index, key, today
from .sources import wiki_url

CHECKS = {
    "visit": "What can a visitor actually do? Which branch or entrance?",
    "access": "Who can enter? Check document rules and any current restrictions.",
    "booking": "Is a reservation required? Check visitor eligibility and the official channel.",
    "transport": "Where do I board and get off? Verify each connection and the last mile.",
    "return": "How do I get back? Verify last pickup, cutoff and a fallback separately.",
}


def worksheet(library):
    places = index(library)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["area", "id", "name", "source", "topic", "status", "review_question"])
    soon = (today() + timedelta(days=7)).isoformat()

    def safe(text):
        return "'" + text if text.startswith(("=", "+", "-", "@")) else text

    for p in sorted(places.values(), key=lambda row: (row["area"], row["name"])):

        def row(topic, status, question, url=None, *, p=p):
            writer.writerow(
                [safe(p["area"]), p["id"], safe(p["name"]), url or p["source"], topic, status, question]
            )

        if not p["zh"]:
            row("name", "missing", "What Chinese name is printed at the venue?")
        if p["point"] is None:
            row("point", "missing", "Can we verify this exact venue, branch and entrance?")
        for topic, links in p["review"].items():
            for url in links:
                row(topic, "conflict", "Compare sources and resolve differing text for this topic.", url)
        for topic, question in CHECKS.items():
            if topic not in p["review"] and not any(n["topic"] == topic for n in p["notes"]):
                row(topic, "missing", question)
        for n in p["notes"]:
            if n["until"] <= soon:
                row(n["topic"], "due", "Recheck by " + n["until"], n["source"])
    return out.getvalue().encode("utf-8-sig")


def recipe(home):
    """The recipe stores approved selection criteria, not a copy of source material."""
    library, version = current(home)
    auto, manual, queries = {}, {}, {}
    for path in sorted((home / "queues").glob("*.json")):
        queue = json.loads(path.read_bytes())
        queries[key(path.stem)] = {k: queue[k] for k in ("title", "radius")}
    for name, batch in library.items():
        spec = batch["spec"]
        if spec["type"] == "manual":
            manual[name] = {
                "places": len(batch["places"]),
                "notes": len(batch["notes"]),
                "sha256": digest(encode(batch)),
            }
        else:
            auto[name] = spec
    return {
        "schema": 1,
        "from_version": version,
        "searches": queries,
        "collections": auto,
        "requires_originals": manual,
    }


def choose_spec(path, name):
    obj = json.loads(path.read_bytes())
    if obj.get("schema") != 1:
        raise ValueError("Unknown recipe version")
    spec = obj["collections"][key(name)]
    if spec == {"type": "unesco"}:
        return spec
    if spec.get("type") != "wikidata" or set(spec) != {"type", "area", "area_zh", "titles"}:
        raise ValueError("Only supported public feeds can be rebuilt")
    wiki_url(spec["titles"])
    return spec


def audit(home, save):
    library, _ = current(home)
    sheet = worksheet(library)
    folder = home / "fieldwork"
    save(folder / "review.csv", sheet)
    manifest = recipe(home)
    save(folder / "recipe.json", encode(manifest))
    counts = Counter(r["status"] for r in csv.DictReader(io.StringIO(sheet.decode("utf-8-sig"))))
    print("Unanswered checks", counts["missing"], "· due within 7 days", counts["due"])
    print("Sources in disagreement", counts["conflict"])
    print("Rebuildable collections", ", ".join(manifest["collections"]) or "none")
    print("Keep the original reviewer files for", ", ".join(manifest["requires_originals"]) or "none")
    print("Local review queue and recipe", folder)
