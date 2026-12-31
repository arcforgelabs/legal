"""Render each new edition once. Run from legal/public after reviewing the source."""
from hashlib import sha256
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, NavigableString
from reportlab.lib.colors import HexColor
from reportlab.graphics import renderPDF
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.svgpath import SvgPath
from xml.etree import ElementTree
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle
from reportlab.pdfgen.canvas import Canvas

from check import ROUTES, validate
from pages import page

INK = "#18181B"
ACCENT = "#C41E30"
WIDTH = A4[0] - 108


def inline(node):
    if isinstance(node, NavigableString):
        return escape(str(node), quote=False)
    body = "".join(inline(child) for child in node.children)
    if node.name == "strong":
        return f"<b>{body}</b>"
    if node.name == "a":
        url = escape(urljoin("https://arcforge.au/", node["href"]), quote=True)
        return f'<a color="{ACCENT}" href="{url}"><u>{body}</u></a>'
    return body


def block(text, size=10.5, bold=False, colour=INK, **kwargs):
    style = ParagraphStyle("text", fontName="Helvetica-Bold" if bold else "Helvetica",
                           textColor=HexColor(colour), fontSize=size, leading=size * 1.39,
                           allowOrphans=0, allowWidows=0, **kwargs)
    return Paragraph(text, style)


def grid(tag):
    rows = []
    for i, tr in enumerate(tag.find_all("tr")):
        rows.append([block(inline(cell), 9, cell.name == "th", "#FFFFFF" if i == 0 else INK)
                     for cell in tr.find_all(["td", "th"])])
    weights = {2: [.24, .76], 3: [.26, .37, .37], 4: [.23, .27, .27, .23]}[len(rows[0])]
    return Table(rows, colWidths=[WIDTH * w for w in weights], repeatRows=1, spaceAfter=12,
                 style=TableStyle([("BACKGROUND", (0, 0), (-1, 0), HexColor(INK)),
                                   ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                                    [HexColor("#F4F4F5"), HexColor("#FFFFFF")]),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("TOPPADDING", (0, 0), (-1, -1), 7),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))


def brand(c):
    # Platform favicon, drawn as vectors so PDF bytes do not depend on image compression.
    scale = 22 / 1024
    c.saveState()
    c.translate(54, 812)
    c.scale(scale, -scale)
    c.setFillColor(HexColor("#0E1015"))
    c.roundRect(0, 0, 1024, 1024, 163.84, stroke=0, fill=1)
    c.translate(228, 231)
    c.scale(.921405, .937198)
    mark = Drawing(600, 600)
    for part in ElementTree.parse("logo.svg").iter("{http://www.w3.org/2000/svg}path"):
        mark.add(SvgPath(part.attrib["d"], fillColor=HexColor(part.attrib["fill"]), strokeColor=None))
    renderPDF.draw(mark, c, 0, 0)
    c.restoreState()


def render(route, raw, label, path):
    soup = BeautifulSoup(raw, "html.parser", from_encoding="utf-8")
    title = soup.h1.get_text(strip=True)
    url = "arcforge.au/" + route

    def frame(c, doc):
        c.setFillColor(HexColor(INK))
        c.setFont("Helvetica-Bold", 13)
        brand(c)
        c.drawString(83, 796, "Arc Forge")
        c.setFont("Helvetica", 9)
        c.setFillColor(HexColor("#52525B"))
        c.drawRightString(A4[0]-54, 796, title + "   /   " + label)
        c.setStrokeColor(HexColor("#D4D4D8"))
        c.line(54, 782, A4[0]-54, 782)
        c.setLineWidth(2)
        c.setStrokeColor(HexColor(ACCENT))
        c.line(54, 782, 92, 782)
        c.setFillColor(HexColor("#52525B"))
        c.drawString(54, 38, url)
        c.linkURL("https://" + url, (54, 33, 240, 49), relative=0)
        c.drawRightString(A4[0]-54, 38, f"Page {doc.page}")

    story = [block(escape(title), 25, True, spaceAfter=9)]
    if route != "legal/dpa":
        story.append(block(label, 11, True, ACCENT, spaceAfter=14))
    if route == "legal/choices":
        story.append(block("To change your settings, visit the live privacy choices page.", spaceAfter=10))
    for item in soup.find_all(["h2", "p", "strong", "table"]):
        if item.find_parent(["p", "table"]) or item.find_parent(class_="oc-page-hero"):
            continue
        text = inline(item).strip()
        if not text:
            continue
        if item.name == "table":
            story.append(grid(item))
        elif item.name == "h2":
            story.append(block(text, 16, True, keepWithNext=True, spaceAfter=8))
        elif "oc-label" in item.get("class", []):
            story.append(block(text, 10, True, ACCENT, spaceBefore=10, keepWithNext=True, spaceAfter=4))
        else:
            story.append(block(text, spaceAfter=7))
    doc = SimpleDocTemplate(str(path), pagesize=A4, author="Arc Forge", title=f"{title} | {label}",
                            invariant=1, pageCompression=0, leftMargin=48, rightMargin=48, topMargin=70, bottomMargin=58)
    doc.build(story, onFirstPage=frame, onLaterPages=frame, canvasmaker=Canvas)


def order(path):
    if path.stem == "original":
        return (0, 0)
    if not re.fullmatch(r"[1-9][0-9]*[.](0|[1-9][0-9]*)", path.stem):
        raise ValueError(f"Invalid edition: {path}")
    return tuple(map(int, path.stem.split(".")))


def generate(stage, check):
    """Stage everything first so a failed conversion leaves the release intact."""
    history = {}
    outputs = {}
    for route in ROUTES:
        rows = history[route] = []
        sources = sorted((Path("editions") / route).glob("*.md"), key=order, reverse=True)
        if not sources or sources[0].stem == "original":
            raise ValueError(f"Missing current edition for {route}")
        for source in sources:
            version = source.stem
            raw = page(route, source)
            validate(route, raw)
            if version == "original":
                label = "Previous public draft" if route == "legal/dpa" else "Before version 1.0"
            else:
                label = "Version " + version
                if not re.search(r'<p class="oc-label">' + re.escape(label) + r'[,<]', raw.decode()):
                    raise ValueError(f"Check version label in {source}")
            if not rows:
                outputs[Path(f"docs/{route}.html")] = raw
            name = route.split("/")[-1] + "-" + version + ".pdf"
            render(route, raw, label, stage / name)
            data = (stage / name).read_bytes()
            outputs[Path("pdf") / name] = data
            rows.append(dict(file=name, version=version, source=sha256(raw).hexdigest(),
                             markdown=sha256(source.read_bytes()).hexdigest(), pdf=sha256(data).hexdigest()))
    outputs[Path("editions.json")] = (json.dumps(history, indent=2) + "\n").encode()
    for dest, data in outputs.items():
        if dest.exists() and dest.read_bytes() == data:
            continue
        if check:
            raise ValueError(f"Stale generated file: {dest}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare without writing")
    with TemporaryDirectory(dir=".") as folder:
        generate(Path(folder), parser.parse_args().check)
