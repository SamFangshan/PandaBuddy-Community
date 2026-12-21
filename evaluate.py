"""Offline regression set. Metrics describe these particular tasks, not live model quality."""

import argparse
import json
from datetime import timedelta

from guide.catalog import index, today
from guide.retrieval import Evidence, Route, Search, check_evidence, route_preview, search_places
from tests.examples import fictional

# One unambiguous best answer per question. Other plausible results do not affect a hit.
QUERIES = [
    ("Where's the Museum of Reeds?", "reeds"),
    ("Paper Garden", "grove"),
    ("榆木埠在哪里", "pier"),
    ("墨巷适合逛街吗", "road"),
    ("蓝谷的水獭馆", "otter"),
    ("Glass Brook", "brook"),
    ("A museum in Blue Hollow", "otter"),
    ("琥珀湾有没有博物馆", "reeds"),
    ("I like gardens in Amber Bay", "grove"),
    ("蓝谷的花园", "brook"),
    ("Where is a market in Amber Bay?", "road"),
    ("A river in Amber Bay", "pier"),
]
# A retrieval miss is a different test from withholding an expired or disputed claim.
UNMATCHED = (
    "How much is a SIM?",
    "What is the weather?",
    "机场售票窗口",
    "Show me the brass tower.",
    "Is there a planetarium in Amber Bay?",
    "蓝谷的「天空乐园」在哪里？",
    "Where is the Copper Museum in Blue Hollow?",
    "琥珀湾有琉璃博物馆吗？",
    "Can I get to “Paper Garden” in Blue Hollow?",
    "Amber Bay cinema",
)
CLAIMS = [
    ("reeds", "booking", 0, "supported"),
    ("reeds", "transport", 0, "supported"),
    ("road", "food", 0, "supported"),
    ("pier", "food", 0, "supported"),
    ("otter", "access", 0, "supported"),
    ("reeds", "booking", 12, "supported"),
    ("reeds", "return", 0, "missing"),
    ("pier", "return", 0, "missing"),
    ("grove", "return", 0, "review"),
    ("otter", "access", 1, "missing"),
    ("reeds", "booking", 13, "missing"),
    ("brook", "access", 0, "missing"),
]
TRIPS = [
    (["reeds", "pier", "grove"], 1, True),
    (["reeds", "grove", "pier", "otter"], 2, True),
    (["otter", "road"], 3, False),
    (["road", "pier", "grove", "reeds"], 2, False),
    (["pier"], 1, True),
    (["brook", "otter", "reeds", "pier", "road", "grove"], 3, True),
]


def evaluate():
    items = index(fictional())

    def matches(q):
        return [p["id"] for p in search_places(items, Search(query=q))]

    runs = []
    for query, expected in QUERIES:
        # The baseline can only recognise literal English/Chinese place names.
        baseline = [
            p["id"]
            for p in items.values()
            if any(label and label.casefold() in query.casefold() for label in (p["name"], p["zh"]))
        ]
        actual = matches(query)
        runs.append(
            {"question": query, "expected": expected, "baseline": baseline[:1], "top3": actual[:3]}
        )
    claims = []
    for place, topic, offset, want in CLAIMS:
        answer = check_evidence(
            items, Evidence(place_id=place, topic=topic, visit_date=str(today() + timedelta(days=offset)))
        )
        claims.append(
            {
                "place": place,
                "topic": topic,
                "day_offset": offset,
                "expected": want,
                "actual": answer["status"],
                "returned_text": bool(answer["evidence"]),
            }
        )
    trips = []
    for ids, n, reorder in TRIPS:
        result = route_preview(items, Route(ids=ids, count=n, reorder=reorder))
        stops = [s["id"] for d in result["days"] for s in d["stops"]]
        missing_returns = {r["day"] for r in result["checks"] if r["topic"] == "return"}
        occupied = {i for i, d in enumerate(result["days"], 1) if d["stops"]}
        # There is deliberately no supported return in this fixture.
        trips.append(
            len(result["days"]) == n
            and missing_returns == occupied
            and (sorted(stops) == sorted(ids) if reorder else ids == stops)
        )
    scores = {
        "literal_hit_at_1": [sum(r["expected"] in r["baseline"] for r in runs), len(runs)],
        "retrieval_hit_at_1": [sum(r["expected"] in r["top3"][:1] for r in runs), len(runs)],
        "retrieval_hit_at_3": [sum(r["expected"] in r["top3"] for r in runs), len(runs)],
        "no_matches": [sum(not matches(q) for q in UNMATCHED), len(UNMATCHED)],
        "evidence_decisions": [
            sum(
                c["expected"] == c["actual"] and (c["expected"] == "supported") == c["returned_text"]
                for c in claims
            ),
            len(claims),
        ],
        "route_invariants": [sum(trips), len(trips)],
    }
    return {"set": "fictional-v2", "scores": scores, "retrieval": runs, "claims": claims, "routes": trips}


def meets_floor(scores):
    required = {
        "retrieval_hit_at_1": 10,
        "retrieval_hit_at_3": 12,
        "no_matches": len(UNMATCHED),
        "evidence_decisions": 12,
        "route_invariants": 6,
    }
    return all(scores[k][0] >= floor for k, floor in required.items())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--details", action="store_true", help="Include per-example decisions")
    args = cli.parse_args()
    report = evaluate()
    print(json.dumps(report if args.details else report["scores"], indent=2, ensure_ascii=False))
    raise SystemExit(0 if meets_floor(report["scores"]) else 1)
