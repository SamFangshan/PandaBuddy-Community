"""Compare authorised local HTML/text captures. A change queues review and never renews a note."""

import argparse
from html.parser import HTMLParser
from pathlib import Path

from guide.catalog import clean, digest

LIMIT = 4 * 1024 * 1024


class Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hide = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "template", "head"):
            self.hide += 1
        elif tag in ("br", "p", "div", "li", "tr", "td", "article"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "template", "head"):
            self.hide = max(0, self.hide - 1)
        elif tag in ("p", "div", "li", "article"):
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hide:
            self.parts.append(data)


def extract(path):
    with path.open("rb") as f:
        raw = f.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Use a smaller page capture")
    text = raw.decode("utf-8-sig")
    if path.suffix.lower() in {".html", ".htm"}:
        page = Visible()
        page.feed(text)
        page.close()
        text = "".join(page.parts)
    elif path.suffix.lower() != ".txt":
        raise ValueError("Use UTF-8 .txt, .html or .htm files")
    text = " ".join(text.split())
    if not text:
        raise ValueError("Empty capture")
    return text


def compare(old, new, markers):
    old_text, new_text = extract(old), extract(new)
    for marker in markers:
        clean(marker, 120)
    missing = [term for term in markers if term.casefold() not in new_text.casefold()]
    return {
        "old": digest(old_text.encode()),
        "new": digest(new_text.encode()),
        "missing": missing,
        "changed": old_text != new_text,
        "status": "review" if missing or new_text != old_text else "no text change detected",
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("old", type=Path)
    cli.add_argument("new", type=Path)
    cli.add_argument("--marker", action="append", default=[])
    args = cli.parse_args()
    report = compare(args.old, args.new, args.marker)
    print(report["status"], "· no changes to the published guide")
    print("Previous", report["old"])
    print("Current ", report["new"])
    for term in report["missing"]:
        print("Missing marker", term)
    if report["status"] == "review":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
