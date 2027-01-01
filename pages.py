"""Turn the legal Markdown into the website's public document fragments."""
import re
from html import escape

from bs4 import BeautifulSoup
from markdown_it import MarkdownIt

PARSER = MarkdownIt("commonmark", {"html": False}).enable("table")


def table(node):
    out = ['                    <div class="oc-legal-table-wrap">',
           '                    <table class="oc-legal-table">']
    for i, tr in enumerate(node.find_all("tr")):
        cells = tr.find_all(["td", "th"])
        if i == 0:
            cols = "".join(f'<th scope="col">{c.decode_contents()}</th>' for c in cells)
            out.extend([f'                        <thead><tr>{cols}</tr></thead>',
                        '                        <tbody>'])
        else:
            first = f'<th scope="row">{cells[0].decode_contents()}</th>'
            rest = "".join(str(c) for c in cells[1:])
            out.append(f'                        <tr>{first}{rest}</tr>')
    return "\n".join(out + ['                        </tbody>', '                    </table>',
                            '                    </div>'])


def choice(node):
    title, explanation = node.find_all("p")
    label = escape(title.get_text(), quote=True)
    return f'''                    <div class="oc-choice" data-privacy-choice>
                        <div>
                            {title.decode_contents()}
                            {explanation}
                        </div>
                        <button type="button" class="oc-switch" role="switch" aria-checked="true" aria-label="{label}" data-privacy-switch><span></span></button>
                    </div>
                    <p class="oc-choice-status" data-privacy-status aria-live="polite"></p>'''


def page(route, path):
    source = path.read_text(encoding="utf8")
    soup = BeautifulSoup(PARSER.render(source), "html.parser")
    nodes = soup.find_all(recursive=False)
    if nodes[0].name != "h1":
        raise ValueError("Start with the document title")
    title = nodes.pop(0).decode_contents()
    version = ""
    if nodes[0].name == "p":
        version = f'                <p class="oc-label">{nodes.pop(0).decode_contents()}</p>\n'
    sections = [f'''        <section class="oc-page-hero">
            <div class="oc-shell">
                <h1>{title}</h1>
{version}                <a class="oc-back" href="/legal">← BACK TO LEGAL</a>
            </div>
        </section>''']
    while nodes:
        heading = nodes.pop(0)
        if heading.name == "hr" and route == "legal/subprocessors":
            grid, date = nodes[:2]
            if grid.name != "table" or date.name != "p":
                raise ValueError("Expected a table and update date")
            del nodes[:2]
            sections.append(f'''        <section class="oc-policy-section oc-policy-section--wide">
            <div class="oc-shell">
{table(grid)}
                <p class="oc-fine">{date.decode_contents()}</p>
            </div>
        </section>''')
            continue
        if heading.name != "h2" or nodes[0].name != "h3":
            raise ValueError(f"Expected a section label and heading in {route}")
        label = heading.decode_contents()
        anchor = ' id="emails"' if label.endswith(" {#emails}") else ""
        label = label.removesuffix(" {#emails}")
        if route == "legal/choices" and label.endswith(" {#privacy-details}"):
            label = label.removesuffix(" {#privacy-details}")
            anchor = ' id="privacy-details"'
        subtitle = nodes.pop(0).decode_contents()
        body = []
        while nodes and nodes[0].name not in ("h2", "hr"):
            item = nodes.pop(0)
            if item.name == "table":
                body.append(table(item))
            elif item.name == "blockquote" and route == "legal/choices":
                body.append(choice(item))
            elif item.name == "p":
                text = str(item)
                if route in ("privacy", "terms"):
                    text = re.sub(r'(<a href="[^"]+")>', r'\1 class="quiet-link">', text)
                body.append("                    " + text)
            else:
                raise ValueError(f"Unsupported block in {route}: {item.name}")
        sections.append(f'''        <section class="oc-policy-section"{anchor}>
            <div class="oc-shell oc-policy">
                <div>
                    <p class="oc-label">{label}</p>
                    <h2 class="oc-policy-title">{subtitle}</h2>
                </div>
                <div class="oc-prose">
{chr(10).join(body)}
                </div>
            </div>
        </section>''')
    return ("\n\n".join(sections) + "\n").encode()
