"""Small self-hosted PandaBuddy server. Bind only to loopback or a protected proxy."""

from __future__ import annotations

import argparse
import importlib.util
import json
import mimetypes
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import Field

from guide.assistant import Model, ask
from guide.catalog import HOME, current, index, link
from guide.exports import prepare
from guide.observe import Trace
from guide.retrieval import (
    Evidence,
    Route,
    Search,
    Strict,
    Style,
    check_evidence,
    route_preview,
    search_places,
)

ROOT = Path(__file__).resolve().parent
SOURCE = "https://github.com/SamFangshan/PandaBuddy-Community"
STATIC = frozenset(
    [
        "index.html",
        "app.js",
        "ui.js",
        "crew.js",
        "crew.css",
        "planner.js",
        "image.js",
        "map.js",
        "library.js",
        "style.css",
        "logo.svg",
        "valley.svg",
        "panda.svg",
        "leaflet.js",
        "leaflet.css",
        "leaflet-LICENSE.txt",
    ]
)
DOCS = {
    "pdf": ("reportlab", "application/pdf"),
    "docx": ("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
}
MAX_BODY = 65536


class App:
    def __init__(self, home=HOME, env=None):
        env = os.environ if env is None else env
        self.home = home
        self.model = Model(env)
        self.trace_path = home / "traces.jsonl" if env.get("PANDA_TRACE") == "1" else None
        self.source = link(env.get("PANDA_SOURCE_URL", SOURCE))
        self.tiles = env.get("PANDA_OSM_TILES") == "1"
        self.origin = env.get("PANDA_ORIGIN", "").rstrip("/")
        if self.origin:
            parts = urlsplit(self.origin)
            if (
                parts.scheme != "https"
                or not parts.hostname
                or parts.username
                or parts.path
                or parts.query
                or parts.fragment
            ):
                raise ValueError("PANDA_ORIGIN must be an HTTPS origin without a path")
        self.formats = [f for f, (mod, _) in DOCS.items() if importlib.util.find_spec(mod)]
        self.heavy = threading.BoundedSemaphore(3)
        self._cache = None
        self.lock = threading.Lock()

    def read(self):
        with self.lock:
            library, version = current(self.home)
            from guide.catalog import today

            signature = (version, today())
            if not self._cache or self._cache[0] != signature:
                self._cache = (signature, index(library))
            return self._cache[1], version

    def catalog(self):
        places, version = self.read()
        return {
            "places": places,
            "version": version,
            "assistant": self.model.enabled,
            "source": self.source,
            "formats": self.formats,
            "tiles": self.tiles,
        }


class Versioned(Strict):
    version: str = Field(pattern=r"^[a-f0-9]{64}$")


class Question(Versioned):
    question: str = Field(min_length=1, max_length=1200)
    history: list[str] = Field(default_factory=list, max_length=6)
    active: list[str] = Field(default_factory=list, max_length=42)
    count: int | None = Field(default=None, ge=1, le=14)
    start: str = Field(default="", max_length=10)
    style: Style = ""
    mode: Literal["ask", "ideas", "outline", "timed"] = "ask"
    zh: bool = False
    local: bool = False


class Itinerary(Route, Versioned):
    pass


class Export(Versioned):
    days: list[dict] = Field(min_length=1, max_length=14)
    notes: dict[str, str] = Field(default_factory=dict)
    mode: Literal["timed", "outline"]
    format: Literal["docx", "pdf", "preview"] = "preview"
    zh: bool = False


def create_app(service=None):
    state = service or App()
    app = FastAPI(title="PandaBuddy", version="1.0.0", docs_url=None, redoc_url=None)
    app.state.service = state

    @app.middleware("http")
    async def boundary(req: Request, call_next):
        host = req.headers.get("host", "")
        if state.origin:
            if host != urlsplit(state.origin).netloc:
                return JSONResponse({"error": "host"}, 403)
        else:
            if req.url.hostname not in ("127.0.0.1", "localhost") or "@" in host or "/" in host:
                return JSONResponse({"error": "host"}, 403)
        if req.method == "POST":
            if (
                req.headers.get("origin") != (state.origin or "http://" + host)
                or req.headers.get("sec-fetch-site", "same-origin") != "same-origin"
                or req.headers.get("content-type", "").split(";")[0] != "application/json"
            ):
                return JSONResponse({"error": "origin"}, 403)
            size = req.headers.get("content-length", "")
            if (
                "transfer-encoding" in req.headers
                or not size.isascii()
                or not size.isdigit()
                or len(size) > 6
                or not 0 < int(size) <= MAX_BODY
            ):
                return JSONResponse({"error": "body"}, 413)
        response = await call_next(req)
        tiles = " https://tile.openstreetmap.org" if state.tiles else ""
        response.headers.update(
            {
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "strict-origin-when-cross-origin",
                "Cache-Control": "no-store",
                "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
                "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:"
                + tiles
                + "; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; "
                "form-action 'self'; object-src 'none'",
            }
        )
        return response

    async def invalid(request, exc):
        return JSONResponse({"error": "invalid"}, status_code=422)

    for error in (RequestValidationError, ValueError, KeyError, TypeError, OverflowError, IndexError):
        app.add_exception_handler(error, invalid)

    def snapshot(version):
        items, actual = state.read()
        if actual != version:
            raise HTTPException(409, "Catalogue changed. Reload before editing.")
        return items

    @app.get("/healthz")
    def health():
        places, version = state.read()
        return {"ok": True, "records": len(places), "snapshot": version[:12]}

    @app.get("/api/catalog")
    def catalog():
        return state.catalog()

    @app.post("/api/search")
    def search(data: Search):
        return search_places(state.read()[0], data)

    @app.post("/api/evidence")
    def verify(data: Evidence):
        return check_evidence(state.read()[0], data)

    @app.post("/api/ask")
    def chat(data: Question):
        if not state.heavy.acquire(blocking=False):
            raise HTTPException(503, "Busy")
        trace = Trace(data.version, state.trace_path)
        outcome = "error"
        try:
            items = snapshot(data.version)
            answer = ask(items, data.model_dump(), state.model, trace)
            outcome = answer["engine"]
            return dict(answer, trace=trace.id, steps=trace.stages)
        finally:
            trace.finish(outcome)
            state.heavy.release()

    @app.post("/api/plan")
    def plan(data: Itinerary):
        trace = Trace(data.version, state.trace_path)
        with trace.step("route_preview"):
            result = route_preview(snapshot(data.version), data)
        trace.finish("planned")
        return dict(result, trace=trace.id, steps=trace.stages)

    @app.post("/api/document")
    def document(data: Export):
        plan = prepare(snapshot(data.version), data.model_dump())
        fmt = data.format
        if fmt == "preview":
            return plan
        if fmt not in state.formats:
            raise HTTPException(422, "Renderer unavailable")
        if not state.heavy.acquire(blocking=False):
            raise HTTPException(503, "Busy")
        try:
            process = subprocess.run(
                [sys.executable, "-I", "-B", str(ROOT / "documents.py"), fmt],
                input=json.dumps(plan).encode(),
                capture_output=True,
                timeout=22,
                env={k: os.environ[k] for k in ("PATH", "LANG", "TMPDIR") if k in os.environ},
            )
            if process.returncode or not process.stdout:
                raise HTTPException(500, "Rendering failed")
            return Response(
                process.stdout,
                media_type=DOCS[fmt][1],
                headers={"Content-Disposition": f'attachment; filename="PandaBuddy.{fmt}"'},
            )
        except (OSError, subprocess.TimeoutExpired):
            raise HTTPException(503, "Renderer unavailable") from None
        finally:
            state.heavy.release()

    @app.get("/LICENSE", include_in_schema=False)
    def license_text():
        return Response((ROOT / "LICENSE").read_bytes(), media_type="text/plain")

    @app.get("/", include_in_schema=False)
    def root():
        return static("index.html")

    @app.get("/{name}", include_in_schema=False)
    def static(name: str):
        if name not in STATIC:
            raise HTTPException(404)
        mime = mimetypes.guess_type(name)[0] or "text/plain"
        return Response((ROOT / "web" / name).read_bytes(), media_type=mime)

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--container",
        action="store_true",
        help="Listen on container interfaces. Publish on host loopback only.",
    )
    args = parser.parse_args()
    state = App()
    items, _ = state.read()
    print(state.origin or f"http://127.0.0.1:{args.port}", "·", len(items), "places", flush=True)
    uvicorn.run(
        create_app(state),
        host="0.0.0.0" if args.container else "127.0.0.1",
        port=args.port,
        access_log=False,
        proxy_headers=False,
        limit_concurrency=64,
    )


if __name__ == "__main__":
    main()
