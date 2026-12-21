"""Offline source tests deliberately use invented identifiers and sites."""

import csv
import io
import json
from contextlib import redirect_stdout
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import collect
from discover import classify, discover
from guide.catalog import current, digest, encode, index, link, note, place, point, today
from guide.fieldwork import recipe, worksheet
from guide.sources import normalize, values, wiki_url
from tests.examples import fictional, record, venue


def claim(value, rank="normal"):
    return {"rank": rank, "mainsnak": {"snaktype": "value", "datavalue": {"value": value}}}


def entity():
    return {
        "id": "Q101",
        "labels": {"en": {"value": "Amber Bay"}, "zh": {"value": "琥珀湾"}},
        "claims": {
            "P17": [claim({"id": "Q148"})],
            "P625": [claim({"globe": "https://example.org/Q2", "latitude": 32, "longitude": 111})],
        },
    }


def wiki(row):
    return encode({"entities": {"Q101": row}})


SPEC = {"type": "wikidata", "area": "Amber Bay", "area_zh": "琥珀湾", "titles": ["Amber Bay"]}


class Ingestion(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        ctx = redirect_stdout(io.StringIO())
        ctx.__enter__()
        self.addCleanup(ctx.__exit__, None, None, None)

    def stage(self, *places, name="base", notes=None):
        return collect.stage(
            self.home, name, {"type": "manual"}, encode({"places": places, "notes": notes or []})
        )

    def test_publish_restore_preserves_snapshot(self):
        old = current(self.home)[1]
        token = self.stage(venue())
        self.assertEqual(current(self.home)[0], {})
        collect.main(["review", token], self.home)
        collect.main(["apply", token], self.home)
        data, new = current(self.home)
        self.assertEqual(len(index(data)), 1)
        self.assertNotEqual(old, new)
        collect.main(["restore", old], self.home)
        self.assertEqual(current(self.home), ({}, old))
        collect.main(["restore", new], self.home)
        self.assertEqual(current(self.home)[1], new)

    def test_reject_stale_review(self):
        first = self.stage(venue())
        second = self.stage(venue("more"), name="extra")
        collect.publish(self.home, second)
        with self.assertRaisesRegex(ValueError, "changed"):
            collect.publish(self.home, first)
        self.assertEqual(set(current(self.home)[0]), {"extra"})

    def test_detect_raw_and_candidate_edits(self):
        for folder in ("raw", "review"):
            with self.subTest(folder=folder):
                proposal = self.stage(venue())
                path = next((self.home / folder).glob("*.json"))
                path.write_bytes(path.read_bytes() + b" ")
                with self.assertRaisesRegex(ValueError, "changed"):
                    collect.publish(self.home, proposal)
                self.assertFalse((self.home / "library.json").exists())

    def test_unintended_removals(self):
        collect.publish(self.home, self.stage(venue(), venue("other")))
        proposal = self.stage(venue())
        with self.assertRaisesRegex(ValueError, "Missing records"):
            collect.publish(self.home, proposal)
        self.assertEqual(len(index(current(self.home)[0])), 2)
        collect.publish(self.home, proposal, True)
        self.assertEqual(len(index(current(self.home)[0])), 1)

    def test_no_orphaned_or_duplicate_observations(self):
        for fn in (
            lambda: self.stage(notes=[record()]),
            lambda: self.stage(venue(), venue()),
            lambda: self.stage(venue(), notes=[record(), record()]),
        ):
            with self.assertRaises(ValueError):
                fn()

    def test_recipe_has_inputs_but_no_review_text(self):
        raw = wiki(entity())
        main = collect.stage(self.home, "sample", SPEC, raw)
        collect.publish(self.home, main)
        collect.publish(self.home, self.stage(name="local", notes=[record("q101")]))
        collect.main(["audit"], self.home)
        obj = recipe(self.home)
        self.assertEqual(obj["collections"]["sample"], SPEC)
        self.assertNotIn("entry slot", json.dumps(obj))
        self.assertEqual(obj["requires_originals"]["local"]["notes"], 1)
        other = self.home / "other"
        with patch("collect.fetch", return_value=raw) as network:
            collect.main(["rebuild", str(self.home / "fieldwork" / "recipe.json"), "sample"], other)
        network.assert_called_once_with(wiki_url(SPEC["titles"]))
        candidate = next((other / "review").glob("*.json"))
        self.assertEqual(digest(candidate.read_bytes()), main)
        self.assertFalse((other / "library.json").exists())
        with self.assertRaises(ValueError):
            collect.main(["refresh", "local"], self.home)

    def test_empty_bad_and_future_data(self):
        for raw in (b"{}", b'{"places":[]}', b"{", b'{"no":3}'):
            with self.assertRaises(ValueError):
                normalize(raw, {"type": "manual"})
        for overrides in (
            {"checked": str(today() + timedelta(days=1))},
            {"id": "../x"},
            {"other": 1},
            {"name": "\n"},
        ):
            with self.assertRaises(ValueError):
                place({**venue(), **overrides})
        with self.assertRaises(ValueError):
            note(record(offset=-4))
        with self.assertRaises(ValueError):
            note(record(topic="weather"))
        for n in ([float("nan"), 0], [90, -190], [True, 1], 0, [1, 2, 3]):
            with self.assertRaises(ValueError):
                point(n)
        for u in (
            "http://example.org",
            "javascript:alert(0)",
            "https://x@y.org",
            "https://example.org/ x",
        ):
            with self.assertRaises(ValueError):
                link(u)

    def test_worksheet_keeps_conflicts_and_due_items(self):
        data = fictional()
        data["guide"]["places"][0]["name"] = "=1+1"
        rows = list(csv.DictReader(io.StringIO(worksheet(data).decode("utf-8-sig"))))
        self.assertEqual(sum(r["status"] == "conflict" for r in rows), 2)
        self.assertIn(("otter", "access", "due"), [(r["id"], r["topic"], r["status"]) for r in rows])
        self.assertTrue(all(r["name"].startswith("'") for r in rows if r["id"] == "reeds"))
        self.assertTrue(any(r["id"] == "road" and r["topic"] == "point" for r in rows))

    def test_wiki_validation_and_multiple_pins(self):
        row = entity()
        row["claims"]["P625"].append(
            claim({"globe": "https://example.org/Q2", "latitude": 31, "longitude": 117})
        )
        self.assertIsNone(normalize(wiki(row), SPEC)["places"][0]["point"])
        row["claims"]["P625"][1]["rank"] = "preferred"
        self.assertEqual(len(values(row, "P625")), 1)
        self.assertEqual(normalize(wiki(row), SPEC)["places"][0]["point"], [31, 117])
        row["claims"]["P17"][0]["rank"] = "deprecated"
        with self.assertRaises(ValueError):
            normalize(wiki(row), SPEC)
        with self.assertRaises(ValueError):
            normalize(wiki(entity()), {**SPEC, "titles": ["a", "b"]})
        with self.assertRaises(ValueError):
            wiki_url(["a|b"])

    def test_unresolved_sources_are_reported_together_and_never_partially_staged(self):
        first = self.stage(venue())
        collect.main(["apply", first], self.home)
        before = current(self.home)
        row = entity()
        del row["claims"]["P17"]
        data = {
            "-1": {"title": "Moon Park", "missing": ""},
            "Q101": row,
            "Q102": {**entity(), "id": "Q102"},
        }
        spec = {**SPEC, "titles": ["Amber Bay", "Sun Park", "Moon Park"]}
        with self.assertRaisesRegex(ValueError, r"unresolved title #3.*Q101 missing country"):
            collect.stage(self.home, "base", spec, encode({"entities": data}))
        self.assertEqual(current(self.home), before)
        self.assertEqual(len(list((self.home / "review").glob("*.json"))), 1)

    def test_serial_sites_do_not_have_a_single_entrance(self):
        rows = [
            {
                "id_no": i + 1,
                "category": "Cultural",
                "name_en": "Fictional area",
                "iso_codes": ["CN"],
                "date_inscribed": 2000,
                "coordinates": {
                    "geometry": {"type": "MultiPoint", "coordinates": [[119, 32], [118, 32]]}
                },
            }
            for i in range(60)
        ]
        rows[0]["coordinates"]["geometry"]["coordinates"].pop()
        raw = encode({"total_count": 60, "results": rows})
        places = index({"feed": normalize(raw, {"type": "unesco"})})
        self.assertEqual(places["wh-1"]["point"], [32, 119])
        self.assertIsNone(places["wh-2"]["point"])
        with self.assertRaises(ValueError):
            normalize(encode({"total_count": 64, "results": rows}), {"type": "unesco"})

    def test_discovery_queue_is_separate(self):
        self.assertEqual(
            [classify(t) for t in ("Museum", "Garden station", "Bridge collapse")],
            ["sight", "transport", "other"],
        )
        pages = iter(
            [
                wiki(entity()),
                encode({"query": {"geosearch": [{"pageid": 10, "title": "Silk Garden", "dist": 34}]}}),
            ]
        )
        q = discover("Amber Bay", 5000, lambda _: next(pages))
        self.assertEqual(q["candidates"][0]["queue"], "sight")
        self.assertFalse((self.home / "library.json").exists())
        with self.assertRaises(ValueError):
            discover("Area", 10001)
