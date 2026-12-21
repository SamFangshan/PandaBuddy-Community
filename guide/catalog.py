"""Schema shared by ingestion, review, and the read-only application."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import unicodedata
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_HOME = Path(__file__).resolve().parents[1] / ".runtime"
HOME = Path(os.environ.get("PANDA_HOME", DEFAULT_HOME)).expanduser().resolve()
KEY = re.compile(r"[a-z0-9][a-z0-9_-]{0,47}\Z")
MAX_PLACES = 3000
TOPICS = ("visit", "transport", "return", "booking", "food", "access")


def today():
    return datetime.now(UTC).date()


def encode(value):
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def clean(value, limit=180, *, optional=False):
    if not isinstance(value, str):
        raise ValueError("Expected text")
    text = unicodedata.normalize("NFC", value).strip()
    if not optional and not text:
        raise ValueError("Empty text")
    if len(text) > limit or any(unicodedata.category(c) in ("Cc", "Cs", "Cf") for c in text):
        raise ValueError("Invalid character or text too long")
    return text


def link(value):
    """References are displayed as links. No server-side fetch of supplied links."""
    url = clean(value, 600)
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or "." not in parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or any(c in url for c in ' <>"\\')
        or parsed.port not in (None, 443)
    ):
        raise ValueError("Expected a public HTTPS reference without credentials")
    return url


def stamp(s):
    d = date.fromisoformat(clean(s, 10))
    if d.isoformat() != s or d > today():
        raise ValueError("Expected a check date no later than today (UTC)")
    return s


def point(value):
    if value is None:
        return None
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError("Expected [latitude, longitude] or null")
    for n, bound in zip(value, (90, 180), strict=True):
        if type(n) not in (float, int) or not -bound <= n <= bound or not math.isfinite(n):
            raise ValueError("Coordinate out of range")
    return [round(n, 6) for n in value]


def key(raw):
    if not isinstance(raw, str) or not KEY.fullmatch(raw):
        raise ValueError("Expected a short lowercase identifier")
    return raw


def place(row):
    fields = {
        "id",
        "area",
        "area_zh",
        "name",
        "zh",
        "point",
        "description",
        "description_zh",
        "source",
        "checked",
        "kind",
    }
    if not isinstance(row, dict) or set(row) - fields:
        raise ValueError("Unknown place field")
    return {
        "id": key(row["id"]),
        "area": clean(row["area"], 70),
        "area_zh": clean(row.get("area_zh", ""), 70, optional=True),
        "name": clean(row["name"], 250),
        "zh": clean(row.get("zh", ""), 180, optional=True),
        "point": point(row.get("point")),
        "source": link(row["source"]),
        "checked": stamp(row["checked"]),
        "kind": clean(row.get("kind", "Place"), 40),
        **{k: clean(row.get(k, ""), 360, optional=True) for k in ("description", "description_zh")},
    }


def note(row):
    if not isinstance(row, dict) or set(row) - {
        "place",
        "topic",
        "text",
        "zh",
        "source",
        "checked",
        "until",
    }:
        raise ValueError("Unknown note field")
    if row["topic"] not in TOPICS:
        raise ValueError("Unknown note topic")
    checked = stamp(row["checked"])
    until = date.fromisoformat(clean(row["until"], 10))
    if until < date.fromisoformat(checked):
        raise ValueError("Note expiration precedes its check date")
    return {
        "place": key(row["place"]),
        "topic": row["topic"],
        "text": clean(row["text"], 440),
        "zh": clean(row.get("zh", ""), 440, optional=True),
        "source": link(row["source"]),
        "checked": checked,
        "until": until.isoformat(),
    }


def index(library, *, as_of=None):
    """Recheck data on read. A stale note remains auditable but never enters a plan."""
    when = (as_of or today()).isoformat()
    places = {}
    notes = []
    for collection, batch in library.items():
        key(collection)
        for row in batch["places"]:
            item = place(row)
            if batch.get("spec", {}).get("type") == "unesco":
                item["credit"] = {
                    "text": "UNESCO World Heritage List (adapted) · CC BY-SA 4.0",
                    "url": "https://creativecommons.org/licenses/by-sa/4.0/",
                }
            if item["id"] in places:
                raise ValueError("Duplicate place ID across collections: " + item["id"])
            places[item["id"]] = dict(item, notes=[], review={})
        notes.extend(note(row) for row in batch["notes"])
    if len(places) > MAX_PLACES or len(notes) > MAX_PLACES * 4:
        raise ValueError("Library exceeds the self-hosted edition's size limit")
    seen = set()
    for fact in notes:
        identity = (fact["place"], fact["topic"], fact["source"])
        if fact["place"] not in places or identity in seen:
            raise ValueError("Unknown place or duplicate note: " + fact["place"])
        seen.add(identity)
        if fact["checked"] <= when <= fact["until"]:
            places[fact["place"]]["notes"].append(fact)
    for p in places.values():
        # Retain source pointers, never disputed prose. Even benign paraphrases go to review.
        for topic in TOPICS:
            group = [n for n in p["notes"] if n["topic"] == topic]
            if len({n["text"] for n in group}) > 1 or len({n["zh"] for n in group if n["zh"]}) > 1:
                p["review"][topic] = [n["source"] for n in group]
        p["notes"] = [n for n in p["notes"] if n["topic"] not in p["review"]]
    return places


def current(home=HOME):
    path = home / "library.json"
    raw = path.read_bytes() if path.is_file() else encode({})
    return json.loads(raw), digest(raw)
