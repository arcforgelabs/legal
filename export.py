"""Build a deterministic public release bundle or verify an unpacked consumer."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from check import ROUTES, release, documents


def files():
    manifest = release().encode()
    if Path("release.json").read_bytes() != manifest:
        raise ValueError("Review the release manifest first")
    yield "legal-release.json", manifest
    editions = Path("editions.json").read_bytes()
    yield "generated/editions.json", editions
    for route, raw in documents():
        yield f"generated/legal/{route}.html", raw
    for rows in json.loads(editions).values():
        for row in rows:
            name = row["file"]
            yield "generated/pdf/" + name, (Path("pdf") / name).read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path, help="Compare a website checkout without writing")
    parser.add_argument("--previous", type=Path, help="Preserve every previously released edition")
    args = parser.parse_args()
    if args.previous:
        previous = json.loads(args.previous.read_bytes())
        current = json.loads(Path("editions.json").read_bytes())
        for route in ROUTES:
            rows = previous[route]
            if not rows or current[route][-len(rows):] != rows:
                raise ValueError(f"Cannot replace or remove a published edition of {route}")
    entries = dict(files())
    if args.check:
        for name, content in entries.items():
            if (args.check / name).read_bytes() != content:
                raise ValueError(f"Release mismatch in {name}")
        print("Verified", len(entries), "files")
        return
    bundle = Path("legal.zip")
    with ZipFile(bundle, "w") as archive:
        for name, content in sorted(entries.items()):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content)
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    Path("legal.zip.sha256").write_bytes(f"{digest}  legal.zip\n".encode())
    print("Packaged", len(entries), "files", digest)


if __name__ == "__main__":
    main()
