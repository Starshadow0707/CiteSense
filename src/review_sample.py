"""Draw a fixed random sample of table values and references to check against the pages.

For every sampled item the matching region of the original PDF page is rendered, so
the extracted text can be compared with what is printed. The XML is not used here:
this check covers the two-column papers too, which have no XML.

Outputs:
  validation/week03_table_values_review.csv
  validation/week03_references_review.csv
  validation/week03_crops/*.png
  .cache/week03_review.html               local browser sheet, crops next to values

Verdicts already entered in the CSV files are kept when the script is run again.
A verdict is dropped if the extracted text it was given for has changed.

Usage: python src/review_sample.py
"""
import html
import json
import random

import pypdfium2 as pdfium
from PIL import Image

from common import BENCHMARK, CACHE, DATA, ROOT, VALIDATION, read_csv, write_csv
from extract_tables_refs import parse_document
from tables import associations

SEED = 2027              # round 2; round 1 (seed 2026) is kept in week03_round1_*.csv
CROPS = VALIDATION / "week03_crops"
TABLES_JOSS, TABLES_PMLR, VALUES_PER_TABLE = 14, 6, 3
REFS_JOSS, REFS_PMLR = 30, 10
SCALE = 2.0
VERDICT_COLUMNS = ("verdict", "wrong_fields", "note", "checked_by", "author_sign_off")
REF_FIELDS = ("authors", "year", "title", "container", "volume", "issue", "first_page", "last_page", "doi")


def documents():
    """[(source, paper_id, pdf_path, tables, references)] for both paper sets."""
    found = []
    for paper in read_csv(DATA / "corpus_inventory.csv"):
        record = json.loads((DATA / "parsed" / paper["domain_code"] / f"{paper['paper_id']}.json")
                            .read_text(encoding="utf-8"))
        found.append(("journal", paper["paper_id"], ROOT / paper["file"], record["tables"], record["references"]))
    for paper in read_csv(BENCHMARK / "multicolumn" / "multicolumn_manifest.csv"):
        path = CACHE / "pmlr" / f"{paper['paper_id']}.pdf"
        if not path.exists():
            raise SystemExit("two-column PDFs are not cached: run  python src/multicolumn.py  first")
        tables, references, _ = parse_document(path, paper["sha256"])
        found.append(("two_column", paper["paper_id"], path, tables, references))
    return found


def crop(path, regions, name, pad=6):
    """Render [(page, box)] one below the other: an entry can run over two pages."""
    CROPS.mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(path)
    pieces = []
    for page_number, (x0, top, x1, bottom) in regions:
        image = document[page_number - 1].render(scale=SCALE).to_pil().convert("L")
        pieces.append(image.crop((max(int((x0 - pad) * SCALE), 0), max(int((top - pad) * SCALE), 0),
                                  min(int((x1 + pad) * SCALE), image.width),
                                  min(int((bottom + pad) * SCALE), image.height))))
    joined = Image.new("L", (max(p.width for p in pieces), sum(p.height for p in pieces)), 255)
    offset = 0
    for piece in pieces:
        joined.paste(piece, (0, offset))
        offset += piece.height
    joined.save(CROPS / name, optimize=True)
    document.close()
    return f"week03_crops/{name}"


def kept_verdicts(path, key_columns):
    if not path.exists():
        return {}
    return {tuple(r[k] for k in key_columns): {c: r.get(c, "") for c in VERDICT_COLUMNS} for r in read_csv(path)}


def draw_values(docs):
    chooser = random.Random(SEED)
    rows = []
    for source, wanted in (("journal", TABLES_JOSS), ("two_column", TABLES_PMLR)):
        pool = [(d, t) for d in docs if d[0] == source for t in d[3] if associations(t)]
        for (_, paper_id, path, _, _), table in chooser.sample(pool, min(wanted, len(pool))):
            first_page = [v for v in associations(table) if v["page"] == table["page"]]
            image = crop(path, [(table["page"], table["bbox"])], f"{paper_id}-T{table['index']}.png")
            for value in sorted(chooser.sample(first_page, min(VALUES_PER_TABLE, len(first_page))),
                                key=lambda v: (v["row"], v["col"])):
                rows.append({"paper_id": paper_id, "source": source, "page": table["page"],
                             "table": table["index"], "row": value["row"], "col": value["col"],
                             "row_label": value["row_label"], "column_header": value["column_header"],
                             "value": value["value"], "crop": image})
    return rows


def draw_references(docs):
    chooser = random.Random(SEED)
    rows = []
    for source, wanted in (("journal", REFS_JOSS), ("two_column", REFS_PMLR)):
        pool = [(d, r) for d in docs if d[0] == source for r in d[4]]
        for (_, paper_id, path, _, _), ref in chooser.sample(pool, min(wanted, len(pool))):
            span = ref["spans"][0]
            image = crop(path, [(s["page"], s["bbox"]) for s in ref["spans"]], f"{paper_id}-R{ref['index']}.png", pad=3)
            row = {"paper_id": paper_id, "source": source, "page": span["page"], "ref_index": ref["index"]}
            for field in REF_FIELDS:
                row[field] = "; ".join(ref[field]) if field == "authors" else ref[field]
            row["crop"] = image
            rows.append(row)
    return rows


def attach(rows, path, keys):
    old = kept_verdicts(path, keys)
    for row in rows:
        row.update(old.get(tuple(str(row[k]) for k in keys), dict.fromkeys(VERDICT_COLUMNS, "")))
    write_csv(path, rows)


def sheet(values, references):
    cell = lambda v: html.escape(str(v))
    parts = ["<!doctype html><meta charset='utf-8'><title>Week 03 page check</title>",
             "<style>body{font:14px system-ui,sans-serif;margin:24px}section{border-top:1px solid #999;padding:12px 0}"
             "img{max-width:100%;border:1px solid #ccc;background:#fff}table{border-collapse:collapse;margin:8px 0}"
             "td,th{border:1px solid #bbb;padding:3px 8px;text-align:left;vertical-align:top}</style>",
             "<h1>Week 03 page check</h1><p>Compare each image (original page) with the extracted text. "
             "Enter your name in the <b>author_sign_off</b> column of the CSV for every row you agree with.</p>",
             "<h2>Table values</h2>"]
    for image in dict.fromkeys(v["crop"] for v in values):
        group = [v for v in values if v["crop"] == image]
        parts.append(f"<section><h3>{cell(group[0]['paper_id'])}, table {cell(group[0]['table'])}, "
                     f"page {cell(group[0]['page'])}</h3><img src='../validation/{cell(image)}'><table><tr><th>row</th><th>col</th>"
                     "<th>row label</th><th>column header</th><th>value</th><th>verdict</th></tr>")
        parts += ["<tr>" + "".join(f"<td>{cell(v[k])}</td>" for k in
                                   ("row", "col", "row_label", "column_header", "value", "verdict")) + "</tr>"
                  for v in group]
        parts.append("</table></section>")
    parts.append("<h2>References</h2>")
    for ref in references:
        parts.append(f"<section><h3>{cell(ref['paper_id'])}, reference {cell(ref['ref_index'])}, "
                     f"page {cell(ref['page'])}: {cell(ref['verdict'])}</h3><img src='../validation/{cell(ref['crop'])}'><table>")
        parts += [f"<tr><th>{f}</th><td>{cell(ref[f])}</td></tr>" for f in REF_FIELDS]
        parts.append(f"</table><p>{cell(ref['note'])}</p></section>")
    out = CACHE / "week03_review.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(parts) + "\n", encoding="utf-8", newline="\n")


def main():
    for old in CROPS.glob("*.png"):
        old.unlink()
    docs = documents()
    values, references = draw_values(docs), draw_references(docs)
    attach(values, VALIDATION / "week03_table_values_review.csv", ("paper_id", "table", "row", "col", "value"))
    attach(references, VALIDATION / "week03_references_review.csv", ("paper_id", "ref_index") + REF_FIELDS)
    sheet(values, references)
    print(f"values={len(values)} references={len(references)}")


if __name__ == "__main__":
    main()
