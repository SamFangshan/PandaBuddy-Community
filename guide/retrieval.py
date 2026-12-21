"""A bounded evidence API for the web app, model tools and MCP clients."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .catalog import clean, today
from .planner import MAX_DAYS, MAX_STOPS, build, ranked

Topic = Literal["visit", "transport", "return", "booking", "food", "access"]
Style = Literal["", "planner", "explorer", "slow", "food"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Search(Strict):
    query: str = Field(min_length=1, max_length=1200)
    style: Style = ""
    limit: int = Field(default=8, ge=1, le=MAX_STOPS)


class Evidence(Strict):
    place_id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,47}$")
    topic: Topic
    visit_date: str = ""


class Route(Strict):
    ids: list[str] = Field(min_length=1, max_length=MAX_STOPS)
    count: int = Field(ge=1, le=MAX_DAYS)
    start: str = ""
    style: Style = ""
    reorder: bool = True


def visit_on(raw):
    if not raw:
        return today()
    if date.fromisoformat(raw).isoformat() != raw:
        raise ValueError("Expected an ISO date")
    return max(today(), date.fromisoformat(raw))


def search_places(items, args):
    query = clean(args.query.replace("\n", " "), 1200)
    return [
        {k: p[k] for k in ("id", "area", "name", "zh", "description", "source", "checked")}
        for p in ranked(items, query, args.style)[: args.limit]
    ]


def check_evidence(items, args):
    """Absence, expiry and disagreement each require explicit handling."""
    on = visit_on(args.visit_date).isoformat()
    p = items[args.place_id]
    if args.topic in p["review"]:
        return {
            "id": p["id"],
            "topic": args.topic,
            "for": on,
            "status": "review",
            "evidence": [],
            "sources": p["review"][args.topic],
        }
    claims = [n for n in p["notes"] if n["topic"] == args.topic and n["checked"] <= on <= n["until"]]
    status = "supported" if claims else "missing"
    return {
        "id": p["id"],
        "topic": args.topic,
        "for": on,
        "status": status,
        "evidence": claims if status == "supported" else [],
        "sources": [c["source"] for c in claims],
    }


def route_preview(items, args):
    days = build(items, args.model_dump())
    missing = []
    for i, d in enumerate(days):
        for stop in d["stops"]:
            identity = stop["id"]
            topics = ["access", "booking", "transport"]
            if stop is d["stops"][-1]:
                topics.append("return")
            for topic in topics:
                proof = check_evidence(
                    items, Evidence(place_id=identity, topic=topic, visit_date=d["date"])
                )
                if proof["status"] != "supported":
                    missing.append(
                        {"day": i + 1, "id": identity, "topic": topic, "status": proof["status"]}
                    )
    return {"days": days, "times_are_estimates": True, "checks": missing}


TOOLS = {
    "search_places": (
        Search,
        search_places,
        "Find places by city or name. This only establishes identity.",
    ),
    "check_evidence": (
        Evidence,
        check_evidence,
        "Look up one dated claim. Only supported evidence can back a claim.",
    ),
    "route_preview": (
        Route,
        route_preview,
        "Order selected IDs, estimate visit slots and list missing checks. No live routing.",
    ),
}


def invoke(items, name, params):
    schema, function, _ = TOOLS[name]
    return function(items, schema.model_validate(params))


def definitions():
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": doc,
                "parameters": schema.model_json_schema(),
            },
        }
        for name, (schema, _, doc) in TOOLS.items()
    ]
