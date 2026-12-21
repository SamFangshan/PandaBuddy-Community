"""Fetch into quarantine, review changes, then publish one exact snapshot."""

import argparse
import json
import os
import re
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib.error import URLError

from guide.catalog import HOME, current, digest, encode, index, key, today
from guide.fieldwork import audit, choose_spec
from guide.sources import LIMIT, UNESCO, fetch, normalize, wiki_url


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    try:
        os.replace(handle.name, path)
    finally:
        Path(handle.name).unlink(missing_ok=True)


@contextmanager
def writing(home):
    """POSIX file locks leave readers on either the complete old or new library."""
    import fcntl

    home.mkdir(parents=True, exist_ok=True)
    with (home / ".writer").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def verified(path, identity):
    if not re.fullmatch("[0-9a-f]{64}", identity):
        raise ValueError("Use the full SHA256 from the review step")
    content = (path / (identity + ".json")).read_bytes()
    if digest(content) != identity:
        raise ValueError("File changed after review")
    return json.loads(content)


def stage(home, name, spec, raw):
    name = key(name)
    library, base = current(home)
    batch = normalize(raw, spec)
    index({**library, name: batch})
    proposal = {"name": name, "base": base, "batch": batch, "raw": digest(raw)}
    content = encode(proposal)
    identity = digest(content)
    atomic(home / "raw" / (proposal["raw"] + ".json"), raw)
    atomic(home / "review" / (identity + ".json"), content)
    return identity


def check(home, identity):
    proposal = verified(home / "review", identity)
    verified(home / "raw", proposal["raw"])
    library, base = current(home)
    if proposal["base"] != base:
        raise ValueError("Library changed. Stage and review a new candidate.")
    name = key(proposal["name"])
    batch = proposal["batch"]
    index({**library, name: batch})
    return library, name, batch


def differences(before, after):
    def entries(batch):
        items = {("place", p["id"]): p for p in batch.get("places", [])}
        items.update({("note", n["place"], n["topic"], n["source"]): n for n in batch.get("notes", [])})
        return items

    old, new = entries(before), entries(after)
    for k in sorted(old.keys() | new.keys()):
        if k not in new:
            yield "REMOVE", old[k]
        elif k not in old:
            yield "ADD", new[k]
        elif old[k] != new[k]:
            changed = {field for field in new[k] if new[k][field] != old[k].get(field)}
            if changed == {"checked"}:
                yield "RECHECK", new[k]
            else:
                yield "BEFORE", old[k]
                yield "AFTER", new[k]


def review(home, identity):
    library, name, batch = check(home, identity)
    print("Collection", name)
    for tag, row in differences(library.get(name, {}), batch):
        print(tag, json.dumps(row, ensure_ascii=False))
    print("Review file", home / "review" / (identity + ".json"))
    print("Candidate", identity)


def replace(home, library, updated):
    index(updated)
    before = (home / "library.json").read_bytes() if (home / "library.json").exists() else encode(library)
    atomic(home / "history" / (digest(before) + ".json"), before)
    atomic(home / "library.json", encode(updated))
    print("Previous version", digest(before))
    print("Published", digest(encode(updated)))


def publish(home, identity, allow_removals=False):
    with writing(home):
        library, name, batch = check(home, identity)
        old = library.get(name, {})
        if not allow_removals and any(tag == "REMOVE" for tag, _ in differences(old, batch)):
            raise ValueError(
                "Missing records. Check the source, then use --allow-removals if intentional."
            )
        replace(home, library, {**library, name: batch})


def obtain(home, name, spec):
    if spec["type"] == "wikidata":
        raw = fetch(wiki_url(spec["titles"]))
    elif spec["type"] == "unesco":
        raw = fetch(UNESCO)
    else:
        raise ValueError("Recheck the references and run import again for manual collections")
    return stage(home, name, spec, raw)


def status(home):
    library, version = current(home)
    items = index(library)
    print("Version", version)
    print("Places", len(items), "· mapped", sum(p["point"] is not None for p in items.values()))
    for name, batch in library.items():
        print(name, batch["spec"]["type"], len(batch["places"]), "places,", len(batch["notes"]), "notes")
        for n in batch["notes"]:
            if n["until"] < today().isoformat():
                print("EXPIRED", n["place"], n["topic"], n["until"], n["source"])


def main(argv=None, home=HOME):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="method", required=True)
    w = sub.add_parser("wiki", help="Resolve English Wikipedia titles through Wikidata")
    w.add_argument("name")
    w.add_argument("--area", required=True)
    w.add_argument("--area-zh", default="")
    w.add_argument("--titles", nargs="+", required=True)
    sub.add_parser("unesco", help="Fetch the China World Heritage directory")
    manual = sub.add_parser("import", help="Stage a local JSON file of places or sourced notes")
    manual.add_argument("name")
    manual.add_argument("file", type=Path)
    sub.add_parser("refresh").add_argument("name")
    sub.add_parser("review").add_argument("digest")
    apply = sub.add_parser("apply")
    apply.add_argument("digest")
    apply.add_argument("--allow-removals", action="store_true")
    sub.add_parser("restore").add_argument("digest")
    sub.add_parser("status")
    sub.add_parser("audit", help="Write a review checklist and a portable acquisition recipe")
    rebuild = sub.add_parser("rebuild", help="Stage one public feed from a saved recipe")
    rebuild.add_argument("recipe", type=Path)
    rebuild.add_argument("name")
    args = parser.parse_args(argv)
    if args.method == "status":
        return status(home)
    if args.method == "audit":
        return audit(home, atomic)
    if args.method == "restore":
        with writing(home):
            return replace(home, current(home)[0], verified(home / "history", args.digest))
    if args.method == "apply":
        return publish(home, args.digest, args.allow_removals)
    if args.method == "review":
        return review(home, args.digest)
    if args.method == "import":
        with args.file.open("rb") as source:
            identity = stage(home, args.name, {"type": "manual"}, source.read(LIMIT + 1))
    elif args.method == "rebuild":
        identity = obtain(home, args.name, choose_spec(args.recipe, args.name))
    elif args.method == "refresh":
        spec = current(home)[0][key(args.name)]["spec"]
        identity = obtain(home, args.name, spec)
    elif args.method == "unesco":
        identity = obtain(home, "unesco", {"type": "unesco"})
    else:
        spec = {"type": "wikidata", "titles": args.titles, "area": args.area, "area_zh": args.area_zh}
        identity = obtain(home, args.name, spec)
    review(home, identity)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, URLError) as error:
        sys.exit("Collection stopped: " + str(error))
