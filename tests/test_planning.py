import json
from datetime import timedelta
from unittest import TestCase
from unittest.mock import patch

from evaluate import evaluate, meets_floor
from guide.assistant import Model, ask
from guide.catalog import index, today
from guide.exports import prepare
from guide.observe import Trace
from guide.planner import build, checked_days, ranked, suggestions
from guide.retrieval import Route, invoke, route_preview
from guide.text import plan_json
from guide.window import bounds
from tests.examples import fictional, record


def tool(name="check_evidence", args=None):
    return {
        "type": "function",
        "id": "read-1",
        "function": {
            "name": name,
            "arguments": json.dumps(
                args if args is not None else {"place_id": "reeds", "topic": "booking"}
            ),
        },
    }


def reply(**fields):
    return {
        "content": json.dumps(
            {"answer": "Test answer.", "ids": ["reeds"], "citations": ["reeds"], "count": 1, **fields}
        )
    }


class Planning(TestCase):
    def setUp(self):
        self.items = index(fictional())

    def test_evaluation(self):
        scores = evaluate()["scores"]
        self.assertTrue(meets_floor(scores), scores)
        self.assertFalse(meets_floor({**scores, "evidence_decisions": [11, 12]}))

    def test_window_is_inclusive(self):
        for q, n in [
            ("three nights", 4),
            ("两天", 2),
            ("2028-02-28 to 2028-03-01", 3),
            ("2028年7月3日至7月7日", 5),
            ("Dec 31, 2028 to Jan 2, 2029", 3),
            ("one week", 7),
        ]:
            with self.subTest(q=q):
                self.assertEqual(bounds(q), (n, n))
        self.assertIsNone(bounds("3 day trips"))
        plan = suggestions(self.items, {"question": "Amber Bay, 2028-05-04 to 2028-05-06", "count": 5})
        self.assertEqual((plan["count"], plan["start"]), (3, "2028-05-04"))
        self.assertTrue(suggestions(self.items, {"question": "20 days"})["over"])

    def test_no_forced_places_outside_the_guide(self):
        self.assertEqual(ranked(self.items, "A museum in another country", ""), [])
        self.assertEqual(ranked(self.items, "What's my train number?", "food"), [])
        self.assertEqual(ranked(self.items, "博物馆", "")[0]["id"], "reeds")
        self.assertEqual(ranked(self.items, "墨巷", "")[0]["id"], "road")

    def test_order_and_return_are_distinct(self):
        data = Route(ids=["reeds", "grove", "pier"], count=1, reorder=False)
        result = route_preview(self.items, data)
        self.assertEqual([s["id"] for s in result["days"][0]["stops"]], data.ids)
        self.assertTrue(result["times_are_estimates"])
        self.assertEqual([p["id"] for p in result["checks"] if p["topic"] == "return"], ["pier"])
        data.reorder = True
        stops = route_preview(self.items, data)["days"][0]["stops"]
        self.assertNotEqual(stops[1]["id"], "grove")
        self.assertCountEqual([p["id"] for p in stops], data.ids)

    def test_no_silent_truncation(self):
        for ids in [[], ["unknown"], ["reeds", "reeds"], list(self.items)]:
            with self.assertRaises(ValueError):
                build(self.items, {"ids": ids, "count": 1})
        with self.assertRaises(ValueError):
            build(self.items, {"ids": ["reeds"], "count": True})
        days = build(self.items, {"ids": ["reeds"], "count": 3})
        self.assertEqual([len(d["stops"]) for d in days], [1, 0, 0])

    def test_heritage_attribution_survives_export_and_is_not_duplicated(self):
        library = fictional()
        library["guide"]["spec"]["type"] = "unesco"
        items = index(library)
        self.assertIn("UNESCO", items["reeds"]["credit"]["text"])
        days = build(items, {"ids": ["reeds", "grove"], "count": 1})
        doc = prepare(items, {"days": days, "mode": "outline"})
        credits = [r for r in doc["links"] if "CC BY-SA" in r[0]]
        self.assertEqual(len(credits), 1)
        self.assertTrue(credits[0][1].endswith("/by-sa/4.0/"))

    def test_export_drops_disputed_and_outdated_instructions(self):
        days = build(
            self.items,
            {
                "ids": ["reeds", "pier", "grove", "otter"],
                "count": 1,
                "start": str(today() + timedelta(days=1)),
            },
        )
        plan = prepare(self.items, {"days": days, "mode": "timed", "notes": {"0": "My meeting"}})
        text = json.dumps(plan, ensure_ascii=False)
        for bad in ("lobby", "east gate", "west gate", "boat leaves"):
            self.assertNotIn(bad, text)
        self.assertIn("East Quay", text)
        self.assertIn("My meeting", text)
        self.assertIn("≈", text)
        self.assertTrue(all(url.startswith("https://example.org") for _, url, _ in plan["links"]))

    def test_two_confirming_sources_one_instruction(self):
        data = fictional()
        data["guide"]["notes"].append(record(source="second"))
        items = index(data)
        day = build(items, {"ids": ["reeds"], "count": 1})
        plan = prepare(items, {"days": day, "mode": "outline"})
        self.assertEqual(sum("entry slot" in r[2] for r in plan["rows"]), 1)
        self.assertEqual(sum("booking" in r[1] for r in plan["links"]), 2)

    def test_export_validation_checks_clock_and_identity(self):
        a = {"id": "pier", "time": "10:00"}
        for b in (
            {"id": "road", "time": "09:00"},
            {"id": "pier", "time": "11:00"},
            {"id": "abc", "time": "13:00"},
            {"id": "road", "time": "24:30"},
        ):
            with self.assertRaises(ValueError):
                checked_days([{"stops": [a, b]}], self.items)
        with self.assertRaises(ValueError):
            checked_days(
                [{"stops": [a], "date": "2029-01-01"}, {"stops": [], "date": "2029-01-03"}], self.items
            )


class Generation(TestCase):
    def setUp(self):
        self.items = index(fictional())
        self.model = Model(
            {
                "PANDA_MODEL_BASE": "http://localhost:9123/v1",
                "PANDA_MODEL": "stub",
                "PANDA_MODEL_TOOLS": "1",
            }
        )
        self.query = {"question": "Amber Bay for three days"}
        self.trace = Trace("test")

    def run_model(self, *script, query=None):
        with patch.object(self.model, "request", side_effect=script) as send:
            answer = ask(self.items, query or self.query, self.model, self.trace)
            self.sent = send.call_args_list
        return answer

    def test_offline_no_calls(self):
        self.assertEqual(self.run_model(query={**self.query, "local": True})["engine"], "local")
        self.assertEqual(self.sent, [])
        self.assertFalse(Model({}).enabled)
        for base in (
            "http://remote.example",
            "https://user@example.org",
            "ftp://localhost",
            "https://test.org?q=x",
        ):
            with self.assertRaises(ValueError):
                Model({"PANDA_MODEL_BASE": base, "PANDA_MODEL": "test"})

    def test_constrained_loop_and_explicit_day_count(self):
        answer = self.run_model({"tool_calls": [tool()]}, reply(count=7))
        self.assertEqual(answer["engine"], "assistant")
        self.assertEqual(answer["count"], 3)
        self.assertEqual(
            [s["stage"] for s in self.trace.stages],
            ["retrieve", "generate", "check_evidence", "generate", "validate"],
        )
        self.assertIn("entry slot", self.sent[-1].args[0][-1]["content"])

    def test_scope_can_grow_only_after_a_search(self):
        wrong = {"tool_calls": [tool(args={"place_id": "otter", "topic": "access"})]}
        self.assertEqual(self.run_model(wrong)["engine"], "unavailable")
        alt = {"tool_calls": [tool("search_places", {"query": "Blue Hollow"})]}
        result = self.run_model(alt, wrong, reply(ids=["otter"], citations=["otter"]))
        self.assertEqual(result["ids"], ["otter"])
        self.assertEqual([c.args[1] for c in self.sent], [True, True, False])

    def test_future_filter_applies_to_tools_and_context(self):
        query = {"question": "Amber Bay", "start": str(today() + timedelta(days=10)), "count": 4}
        res = self.run_model({"tool_calls": [tool()]}, reply(), query=query)
        self.assertEqual(res["through"], str(today() + timedelta(days=13)))
        messages = self.sent[-1].args[0]
        for forbidden in ("entry slot", "east gate", "west gate", "boat leaves"):
            self.assertNotIn(forbidden, json.dumps(messages))
        self.assertEqual(json.loads(messages[-1]["content"])["status"], "missing")

    def test_lookup_displays_records_not_model_prose(self):
        checks = [{"place_id": "reeds", "topic": "booking"}, {"place_id": "grove", "topic": "return"}]
        result = self.run_model(reply(checks=checks, answer="Unverified extra detail"))
        self.assertEqual(result["engine"], "assistant")
        self.assertEqual(result["answer"], "")
        self.assertEqual([entry["status"] for entry in result["lookups"]], ["supported", "review"])
        self.assertNotIn("Unverified extra detail", str(result))
        self.assertEqual(
            self.run_model(reply(checks=[{"place_id": "outside", "topic": "return"}]))["engine"],
            "unavailable",
        )

    def test_single_date_and_year_filter_evidence(self):
        target = today() + timedelta(days=19)
        for when in (str(target), str(target.year + 1)):
            with self.subTest(when=when):
                result = self.run_model(
                    reply(answer="", checks=[{"place_id": "reeds", "topic": "booking"}]),
                    query={"question": "Museum of Reeds in " + when},
                )
                self.assertEqual(result["lookups"][0]["status"], "missing")
                self.assertNotIn("entry slot", str(self.sent))
                self.assertEqual(result["start"], when if "-" in when else "")

    def test_unrecognised_responses_are_discarded(self):
        for answer in (
            reply(ids=["forged"]),
            reply(citations=["unknown"]),
            reply(count=True),
            reply(ids=["reeds", "reeds"]),
            reply(answer="<a>x</a>"),
            reply(answer="https://example.org/"),
            reply(extra=1),
            {"content": '{"answer": "partial"'},
            OSError("provider diagnostic"),
        ):
            resp = self.run_model(answer)
            self.assertEqual(resp["engine"], "unavailable")
            self.assertNotIn("diagnostic", str(resp))
            self.assertFalse(resp["answer"])

    def test_budgets_and_bad_args(self):
        for calls in (
            [tool()] * 5,
            [tool("write")],
            [tool(args={"topic": "unsupported"})],
            [tool("search_places", {"query": "market", "extra": True})],
        ):
            self.assertEqual(self.run_model({"tool_calls": calls})["engine"], "unavailable")
        request = {"tool_calls": [tool()]}
        self.assertEqual(self.run_model(request, request, request)["engine"], "unavailable")
        self.assertEqual(len(self.sent), 3)

    def test_no_extra_fields_or_unknown_tools(self):
        with self.assertRaises(ValueError):
            invoke(self.items, "search_places", {"query": "amber", "path": "/"})
        with self.assertRaises(KeyError):
            invoke(self.items, "write_file", {})

    def test_only_trailing_delimiters_can_be_repaired(self):
        self.assertEqual(plan_json('{"a":[1,],"b":",}",}'), {"a": [1], "b": ",}"})
        with self.assertRaises(ValueError):
            plan_json('{"a": "truncated')
