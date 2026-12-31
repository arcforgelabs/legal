"""Validate the public document set. No access to customer records is needed."""
import hashlib
import json
import sys
import re
from html.parser import HTMLParser
from pathlib import Path

ROUTES = ("terms", "privacy", "legal/use", "legal/dpa", "legal/subprocessors", "legal/choices")


class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.headings = 0

    def handle_starttag(self, tag, attrs):
        if tag not in "section div h1 h2 p a strong table thead tbody tr th td button span".split():
            raise ValueError(tag)
        for key, value in attrs:
            if key not in ("class id scope type role href aria-label aria-live aria-checked "
                           "data-privacy-choice data-privacy-switch data-privacy-status").split():
                raise ValueError(key)
            if key == "href" and not (value.startswith(("mailto:hello@arcforge.au", "https://"))
                                      or value.split("#")[0] in ["/legal", *("/" + r for r in ROUTES)]):
                raise ValueError(value)
        self.headings += tag == "h1"
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if self.stack.pop() != tag:
            raise ValueError(tag)

    def handle_comment(self, data):
        raise ValueError("Keep editorial comments out of public documents")


def validate(route, raw):
    doc = Document()
    doc.feed(raw.decode())
    doc.close()
    if doc.stack or doc.headings != 1 or b"{{" in raw:
        raise ValueError(route)


def documents():
    history = json.loads(Path("editions.json").read_bytes())
    if set(history) != set(ROUTES):
        raise ValueError("Unexpected edition list")
    for route in ROUTES:
        raw = Path(f"docs/{route}.html").read_bytes()
        validate(route, raw)
        entries = history[route]
        if not entries or entries[0]["source"] != hashlib.sha256(raw).hexdigest():
            raise ValueError(f"Generate the new edition for {route}")
        links = []
        last = None
        for entry in entries:
            version = entry["version"]
            if not re.fullmatch(r"(?:[1-9][0-9]*\.(?:0|[1-9][0-9]*)|original)", version):
                raise ValueError(version)
            source = Path("editions") / route / (version + ".md")
            if hashlib.sha256(source.read_bytes()).hexdigest() != entry["markdown"]:
                raise ValueError(f"Stale Markdown export: {source}")
            number = (0, 0) if version == "original" else tuple(map(int, version.split(".")))
            if last is not None and number >= last:
                raise ValueError("Versions must decrease")
            last = number
            filename = route.split("/")[-1] + "-" + version + ".pdf"
            if entry["file"] != filename:
                raise ValueError(filename)
            pdf = (Path("pdf") / filename).read_bytes()
            if not pdf.startswith(b"%PDF-") or hashlib.sha256(pdf).hexdigest() != entry["pdf"]:
                raise ValueError(filename)
            label = "Version " + version
            if version == "original":
                label = "Previous public draft" if route == "legal/dpa" else "Before version 1.0"
            href = f'/legal/versions/{filename}'
            if not links:
                if not re.search(r'<p class="oc-label">' + re.escape(label) + r'[,<]', raw.decode()):
                    raise ValueError("Wrong edition")
                download = f'<a class="oc-button" href="{href}" download>Download PDF</a>'
                label += " (current)"
            links.append(f'<li><a href="{href}" download>{label} · PDF</a></li>')
        actions = ('<div class="oc-editions">' + download +
                   '<details id="versions"><summary>Version history</summary><ul>' +
                   "".join(links) + '</ul></details></div>')
        slot = b'<a class="oc-back"'
        if raw.count(slot) != 1:
            raise ValueError(route)
        yield route, raw.replace(slot, actions.encode() + b"\n                " + slot)


def release():
    docs = {route: hashlib.sha256(raw).hexdigest() for route, raw in documents()}
    return json.dumps({"schema": 1, "documents": docs}, indent=2) + "\n"


if __name__ == "__main__":
    path = Path("release.json")
    data = release().encode()
    if sys.argv[1:] == ["--update"]:
        path.write_bytes(data)
    if path.read_bytes() != data:
        sys.exit("Document hashes changed. Review the wording and run python3 check.py --update.")
    print("Verified", len(ROUTES), "public documents")
