import io
import json
import sys
import zipfile
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase, skipUnless
from unittest.mock import patch

import httpx

from guide.catalog import encode
from server import App, create_app
from tests.examples import fictional

ORIGIN = "http://127.0.0.1:8765"


class Rest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.library = self.home / "library.json"
        self.library.write_bytes(encode(fictional()))
        self.state = App(self.home, {"PANDA_TRACE": "1"})
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(self.state)),
            base_url=ORIGIN,
            headers={"Origin": ORIGIN},
        )
        self.addAsyncCleanup(self.client.aclose)
        self.version = (await self.client.get("/api/catalog")).json()["version"]

    def post(self, endpoint, **body):
        return self.client.post("/api/" + endpoint, json={"version": self.version, **body})

    async def test_publish_only_reviewed_content(self):
        response = await self.client.get("/api/catalog")
        self.assertNotIn("east gate", response.text)
        self.assertNotIn("boat leaves", response.text)
        self.assertIn("entry slot", response.text)
        self.assertFalse(response.json()["assistant"])
        self.assertEqual((await self.client.get("/healthz")).json()["records"], 6)
        self.assertIn("/api/ask", (await self.client.get("/openapi.json")).json()["paths"])
        self.assertIn("PandaBuddy", (await self.client.get("/")).text)
        self.assertIn("AFFERO", (await self.client.get("/LICENSE")).text)
        self.assertNotIn("openstreetmap", response.headers["content-security-policy"])
        for path in ("/server.py", "/library.json", "/traces.jsonl", "/.runtime/library.json", "/docs"):
            self.assertEqual((await self.client.get(path)).status_code, 404)

    async def test_origin_type_limits_and_schema(self):
        self.assertEqual(
            (await self.client.get("/", headers={"Host": "invalid.example"})).status_code, 403
        )
        r = await self.client.post(
            "/api/search", headers={"Origin": "https://invalid.example"}, json={"query": "abc"}
        )
        self.assertEqual(r.status_code, 403)
        r = await self.client.post("/api/search", content=b"{}", headers={"Content-Type": "text/plain"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(
            (await self.client.post("/api/search", json={"query": "a" * 65536})).status_code, 413
        )
        for probe in (
            {"question": "x", "count": True},
            {"question": "x", "active": ["unknown"]},
            {"question": "x", "field": "private"},
        ):
            r = await self.post("ask", **probe)
            self.assertEqual(r.status_code, 422)
            self.assertEqual(r.json(), {"error": "invalid"})

    async def test_snapshot_and_trace(self):
        a = await self.post("ask", question="Plan a trip to Amber Bay", history=["confidential"])
        result = a.json()
        self.assertEqual(result["engine"], "local")
        self.assertEqual(len(result["ids"]), 4)
        plan = await self.post("plan", ids=result["ids"], count=2)
        self.assertEqual(len(plan.json()["days"]), 2)
        log = (self.home / "traces.jsonl").read_text()
        self.assertNotIn("Amber Bay", log)
        self.assertNotIn("confidential", log)
        self.assertNotIn("reeds", log)
        self.assertIn(result["trace"], log)
        self.library.write_bytes(encode({}))
        self.assertEqual((await self.post("plan", ids=["pier"], count=1)).status_code, 409)
        self.assertEqual((await self.client.get("/healthz")).json()["records"], 0)

    async def test_evidence_statuses(self):
        for i, topic, want in (
            ("grove", "return", "review"),
            ("pier", "return", "missing"),
            ("reeds", "transport", "supported"),
        ):
            r = await self.client.post("/api/evidence", json={"place_id": i, "topic": topic})
            self.assertEqual(r.json()["status"], want)
        r = await self.client.post("/api/search", json={"query": "蓝谷 museum", "limit": 1})
        self.assertEqual(r.json()[0]["id"], "otter")

    async def test_bounded_service(self):
        with patch.object(self.state.heavy, "acquire", return_value=False):
            self.assertEqual((await self.post("ask", question="Amber Bay")).status_code, 503)

    async def test_unlisted_venue_in_a_known_area(self):
        question = "Directions to the “Starlight Gardens” in Amber Bay?"
        result = await self.client.post("/api/search", json={"query": question})
        self.assertEqual(result.json(), [])
        reply = await self.post("ask", question=question)
        self.assertEqual(reply.json()["ids"], [])
        self.assertEqual(reply.json()["engine"], "local")

    async def test_export(self):
        plan = (await self.post("plan", ids=["reeds", "road"], count=1)).json()
        data = {"days": plan["days"], "mode": "timed", "zh": True}
        result = (await self.post("document", **data)).json()
        self.assertIn("芦苇馆", str(result["rows"]))
        self.assertNotIn("example.com", str(result["links"]))
        for fmt in self.state.formats:
            with self.subTest(fmt=fmt):
                r = await self.post("document", format=fmt, **data)
                self.assertEqual(r.status_code, 200)
                if fmt == "pdf":
                    self.assertTrue(r.content.startswith(b"%PDF-"))
                else:
                    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                        self.assertIn("芦苇馆", z.read("word/document.xml").decode())
                        self.assertTrue(any(n.startswith("word/media/") for n in z.namelist()))
        data["days"][0]["stops"][0]["id"] = "madeup"
        self.assertEqual((await self.post("document", **data)).status_code, 422)

    async def test_custom_proxy_origin(self):
        state = App(self.home, {"PANDA_ORIGIN": "https://guide.example.org"})
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(state)), base_url=ORIGIN
        ) as c:
            self.assertEqual((await c.get("/")).status_code, 403)
            result = await c.post(
                "/api/search",
                headers={"Host": "guide.example.org", "Origin": "https://guide.example.org"},
                json={"query": "Paper Garden"},
            )
            self.assertEqual(result.status_code, 200)


@skipUnless(find_spec("mcp"), "Install requirements-mcp.txt to run the stdio integration")
class Protocol(IsolatedAsyncioTestCase):
    async def test_real_stdio_handshake_and_read_only_calls(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        with TemporaryDirectory() as temp:
            (Path(temp) / "library.json").write_bytes(encode(fictional()))
            script = Path(__file__).resolve().parents[1] / "mcp_server.py"
            params = StdioServerParameters(
                command=sys.executable, args=["-B", str(script)], env={"PANDA_HOME": temp}
            )
            async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as client:
                await client.initialize()
                tools = (await client.list_tools()).tools
                self.assertSetEqual(
                    {t.name for t in tools}, {"search_places", "check_evidence", "route_preview"}
                )
                self.assertTrue(all(t.annotations.readOnlyHint for t in tools))
                for name, args in (
                    ("search_places", {"query": "Amber Bay"}),
                    ("search_places", {"query": "Where is the ice rink in Amber Bay?"}),
                    ("check_evidence", {"place_id": "grove", "topic": "return"}),
                    ("route_preview", {"ids": ["reeds", "pier"], "count": 1}),
                ):
                    res = await client.call_tool(name, args)
                    self.assertFalse(res.isError)
                    obj = res.structuredContent or json.loads(res.content[0].text)
                    self.assertEqual(len(obj["snapshot"]), 64)
                    if name == "search_places":
                        self.assertEqual(len(obj["result"]), 4 if args["query"] == "Amber Bay" else 0)
                    if name == "check_evidence":
                        self.assertEqual(obj["result"]["status"], "review")
                    if name == "route_preview":
                        self.assertTrue(obj["result"]["times_are_estimates"])
                res = await client.call_tool("check_evidence", {"place_id": "unknown", "topic": "return"})
                self.assertTrue(res.isError)
