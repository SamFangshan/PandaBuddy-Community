"""Run a private, local ranking set without sending its prompts anywhere."""

import argparse
import json
from pathlib import Path

from guide.catalog import HOME, clean, current, digest, index, key
from guide.retrieval import Search, search_places
from guide.text import mentions


def score(items, cases):
    if not isinstance(cases, list) or not 1 <= len(cases) <= 500:
        raise ValueError("Supply 1–500 cases as a JSON array")
    result = []
    seen = set()
    for number, case in enumerate(cases, 1):
        if not isinstance(case, dict) or set(case) != {"query", "expected"}:
            raise ValueError(f"Case {number} requires query and expected")
        query = clean(case["query"], 1200)
        if query.casefold() in seen:
            raise ValueError(f"Repeated query on case {number}")
        seen.add(query.casefold())
        expected = case["expected"]
        if expected is not None and key(expected) not in items:
            raise ValueError(f"Case {number} targets an unknown place")
        baseline = [
            p["id"] for p in items.values() if any(s and mentions(query, s) for s in (p["name"], p["zh"]))
        ]
        actual = [p["id"] for p in search_places(items, Search(query=query, limit=3))]
        result.append({"case": number, "expected": expected, "baseline": baseline[:1], "top3": actual})
    eligible = [r for r in result if r["expected"] is not None]
    absent = [r for r in result if r["expected"] is None]
    return {
        "literal_hit_at_1": [sum(r["expected"] in r["baseline"] for r in eligible), len(eligible)],
        "hit_at_1": [sum(r["expected"] in r["top3"][:1] for r in eligible), len(eligible)],
        "hit_at_3": [sum(r["expected"] in r["top3"] for r in eligible), len(eligible)],
        "correctly_empty": [sum(not r["top3"] for r in absent), len(absent)],
        "errors": [r for r in result if next(iter(r["top3"]), None) != r["expected"]],
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("file", type=Path)
    args = cli.parse_args()
    obj, snapshot = current(HOME)
    raw = args.file.read_bytes()
    metrics = score(index(obj), json.loads(raw))
    print(json.dumps({"snapshot": snapshot, "cases": digest(raw), "scores": metrics}, indent=2))


if __name__ == "__main__":
    main()
