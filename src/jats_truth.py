"""Tables and references as the publisher XML (JATS) records them.

The parsers never read this XML. It is used only to score them, the same way
Week 2 used it for reading order.
"""
from lxml import etree

from common import CACHE, squash
from pdf_layout import clean_text

XML_DIR = CACHE / "jats"


def local(element):
    return etree.QName(element).localname if isinstance(element.tag, str) else ""


def text_of(element):
    """Visible text of an element. TeX source is skipped, its MathML twin is kept."""
    if element is None:
        return ""
    parts = []

    def walk(node):
        if local(node) == "tex-math":
            return
        if node.text and isinstance(node.tag, str):
            parts.append(node.text)
        for child in node:
            walk(child)
            if child.tail:
                parts.append(child.tail)
        if local(node) in {"p", "break"}:
            parts.append(" ")

    walk(element)
    return squash(clean_text("".join(parts)))


def parse(paper_id):
    path = XML_DIR / f"{paper_id}.jats"
    if not path.exists():
        return None
    return etree.parse(str(path), etree.XMLParser(recover=True, resolve_entities=False, no_network=True))


def table_grid(table):
    """(grid, n_header_rows) with colspan and rowspan expanded to blank cells."""
    grid, pending, n_header = [], {}, 0
    for r, row in enumerate(table.iter("{*}tr")):
        line, col = [], 0
        cells = [c for c in row if local(c) in {"td", "th"}]
        for cell in cells:
            while (r, col) in pending:
                line.append("")
                col += 1
            span = int(cell.get("colspan", 1) or 1)
            down = int(cell.get("rowspan", 1) or 1)
            line.append(text_of(cell))
            line.extend([""] * (span - 1))
            for below in range(1, down):
                for k in range(span):
                    pending[r + below, col + k] = True
            col += span
        while (r, col) in pending:
            line.append("")
            col += 1
        grid.append(line)
        if local(row.getparent()) == "thead":
            n_header += 1
    width = max((len(line) for line in grid), default=0)
    return [line + [""] * (width - len(line)) for line in grid], n_header


def tables(tree):
    found = []
    for table in tree.findall(".//body//{*}table"):
        grid, n_header = table_grid(table)
        wrap = table.getparent()
        caption = text_of(wrap.find("{*}caption")) if local(wrap) == "table-wrap" else ""
        if grid and any(any(line) for line in grid):
            found.append({"grid": grid, "n_header_rows": n_header, "caption": caption})
    return found


def references(tree):
    """Structured fields of every <ref>."""
    found = []
    for ref in tree.findall(".//{*}ref-list/{*}ref"):
        citation = ref.find("{*}element-citation")
        if citation is None:
            citation = ref.find("{*}mixed-citation")
        if citation is None:
            continue
        get = lambda tag: text_of(citation.find(f".//{{*}}{tag}"))
        surnames = []
        for group in citation.findall(".//{*}person-group"):
            if group.get("person-group-type", "author") != "author":
                continue
            for person in group:
                if local(person) == "name":
                    surnames.append(text_of(person.find("{*}surname")))
                elif local(person) in {"string-name", "collab"}:
                    surnames.append(text_of(person))
        doi = ""
        for pub_id in citation.findall(".//{*}pub-id"):
            if pub_id.get("pub-id-type") == "doi":
                doi = text_of(pub_id)
        title, source = get("article-title"), get("source")
        if not title:                      # a book: the source is its title
            title, source = source, ""
        found.append({
            "key": ref.get("id", ""), "type": citation.get("publication-type", ""),
            "authors": [s for s in surnames if s], "year": get("year")[:4], "title": title,
            "container": source, "volume": get("volume"), "issue": get("issue"),
            "first_page": get("fpage"), "last_page": get("lpage"), "doi": doi,
            "url": get("uri"),
        })
    return found
