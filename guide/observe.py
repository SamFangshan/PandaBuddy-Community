"""Opt-in local tracing. No prompts, URLs, model output, headers or stable user IDs."""

from contextlib import contextmanager
from json import dumps
from threading import Lock
from time import perf_counter
from uuid import uuid4

_LOCK = Lock()


class Trace:
    def __init__(self, version, path=None):
        self.id = uuid4().hex
        self.version = version[:12]
        self.path = path
        self.stages = []

    @contextmanager
    def step(self, name):
        start = perf_counter()
        event = {"stage": name, "status": "ok"}
        try:
            yield
        except Exception:
            event["status"] = "error"
            raise
        finally:
            event["ms"] = round((perf_counter() - start) * 1000, 2)
            self.stages.append(event)

    def finish(self, outcome):
        if not self.path:
            return
        record = {"id": self.id, "snapshot": self.version, "outcome": outcome, "steps": self.stages}
        try:
            with _LOCK:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(dumps(record) + "\n")
        except OSError:
            pass  # A read-only mount must not turn a successful request into a retry.
