"""Small normalisers shared by local and model-driven planning."""

import json
import re
import unicodedata


def plan_json(text):
    """Allow a trailing delimiter at a decoder-reported boundary. Never invent a value."""
    for _ in range(32):
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            if len(text) > 256_000 or text[e.pos : e.pos + 1] not in ("}", "]"):
                raise
            before = text[: e.pos].rstrip(" \r\n\t")
            if not before.endswith(","):
                raise
            value = before[:-1].rstrip(" \r\n\t")
            if not value or value[-1] in "[{,:":
                raise
            text = value + text[e.pos :]
    return json.loads(text)


def place_key(value):
    """Unify typography across a phone keyboard and regenerated English names."""
    folded = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.sub(r"[‐‑–]", "-", re.sub(r"[’‘ʼ]", "'", folded)).split())


def mentions(text, name):
    value = place_key(name)
    # Latin word boundaries prevent "Li" from excluding every occurrence of "little".
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(value) + r"(?![a-z0-9])", place_key(text)))
