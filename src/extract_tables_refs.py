"""Week 3: parse tables and bibliographic references with page references.

Outputs:
  data/parsed/<domain>/<paper_id>.json   tables (cells, grid) and references
  results/tables_index.csv               one row per table
  results/table_cells.csv                one row per value, with row label and column header
  results/references.csv                 one row per reference entry
  results/tables_references_failures.csv items that need manual review

Offsets in "spans" count characters inside the page text stored by Week 2 in
data/extracted/<domain>/<paper_id>.json.

Usage: python src/extract_tables_refs.py [--limit N] [--workers N]
"""
import argparse
import json
import re
from concurrent.futures import ProcessPoolExecutor

from common import DATA, RESULTS, ROOT, read_csv, sha256, write_csv
from page_structure import read_structure
from pdf_layout import analyse_document, read_words
from references import document_references
from tables import associations, document_tables

PARSED = DATA / "parsed"
SCHEMA_VERSION = "1.0"
CAPTION_LINE_RE = re.compile(r"^(?:Table|TABLE)\s*(\d+)\s*[:.|]")
SPARSE_FILL = 0.6


def caption_labels(analysis):
    """{label: page} for every line that opens a table caption."""
    found = {}
    for number, page in enumerate(analysis, 1):
        for line in page["lines"]:
            match = CAPTION_LINE_RE.match(line.text.strip())
            if match:
                found.setdefault(match.group(1), number)
    return found


def review_flags(paper_id, tables, references, captions):
    """Items a person should open the PDF for, each with a short code."""
    rows = []
    add = lambda code, page, item, detail: rows.append(
        {"paper_id": paper_id, "code": code, "page": page, "item": item, "detail": detail[:200]})
    parsed = {t["label"] for t in tables if t["label"]}
    for label, page in sorted(captions.items(), key=lambda x: int(x[0])):
        if label not in parsed:
            add("CAPTION_WITHOUT_TABLE", page, f"Table {label}",
                "a table caption is printed but no table carries this number")
    for table in tables:
        filled = sum(bool(v) for line in table["grid"] for v in line)
        if filled < SPARSE_FILL * table["n_rows"] * table["n_cols"]:
            add("SPARSE_TABLE", table["page"], f"table {table['index']}",
                f"only {filled} of {table['n_rows'] * table['n_cols']} cells hold text")
    for table in tables:
        if not table["caption"]:
            add("TABLE_WITHOUT_CAPTION", table["page"], f"table {table['index']}",
                "no caption found: check that this is a table and not a ruled figure")
    if not references:
        add("NO_REFERENCES", "", "bibliography", "no reference section was found")
    for ref in references:
        missing = [k for k in ("authors", "year", "title") if not ref[k]]
        if missing:
            add("REFERENCE_INCOMPLETE", ref["page"], f"reference {ref['index']}",
                f"missing {', '.join(missing)}: {ref['raw']}")
    return rows


def parse_document(path, key):
    """(tables, references, analysis) of one PDF."""
    pages, _ = read_words(path, key)
    _, analysis = analyse_document(pages)
    structure = read_structure(path, key)
    return document_tables(structure), document_references(analysis, structure), analysis


def parse_paper(paper):
    path = ROOT / paper["file"]
    if not path.exists() or path.stat().st_size < 1000:
        raise FileNotFoundError(f"{paper['file']} is missing or is a Git LFS pointer (run: git lfs pull)")
    if sha256(path) != paper["sha256"]:
        raise ValueError(f"checksum mismatch for {paper['file']}")
    tables, references, analysis = parse_document(path, paper["sha256"])
    paper_id = paper["paper_id"]
    record = {"schema_version": SCHEMA_VERSION, "paper_id": paper_id, "doi": paper["doi"],
              "pdf_file": paper["file"], "pdf_sha256": paper["sha256"],
              "tables": tables, "references": references}
    out = PARSED / paper["domain_code"] / f"{paper_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n",
                   encoding="utf-8", newline="\n")

    table_rows, cell_rows, ref_rows = [], [], []
    for table in tables:
        table_id = f"{paper_id}-T{table['index']}"
        table_rows.append({
            "table_id": table_id, "paper_id": paper_id, "domain_code": paper["domain_code"],
            "page": table["page"], "pages": " ".join(map(str, table["pages"])), "label": table["label"],
            "n_rows": table["n_rows"], "n_cols": table["n_cols"], "header_rows": table["n_header_rows"],
            "bbox": " ".join(map(str, table["bbox"])), "caption": table["caption"]})
        for item in associations(table):
            cell_rows.append({"table_id": table_id, "page": item["page"], "row": item["row"], "col": item["col"],
                              "row_label": item["row_label"], "column_header": item["column_header"],
                              "value": item["value"], "bbox": " ".join(map(str, item["bbox"]))})
    for ref in references:
        first = ref["spans"][0]
        ref_rows.append({
            "paper_id": paper_id, "ref_index": ref["index"], "page": ref["page"],
            "char_start": first["start"], "char_end": first["end"], "bbox": " ".join(map(str, first["bbox"])),
            "style": ref["style"], "authors": "; ".join(ref["authors"]), "year": ref["year"],
            "title": ref["title"], "container": ref["container"], "volume": ref["volume"], "issue": ref["issue"],
            "first_page": ref["first_page"], "last_page": ref["last_page"], "doi": ref["doi"],
            "doi_source": ref["doi_source"], "url": ref["url"], "raw": ref["raw"]})
    return table_rows, cell_rows, ref_rows, review_flags(paper_id, tables, references, caption_labels(analysis))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--limit", type=int, default=0, help="only the first N papers")
    parser.add_argument("--workers", type=int, default=None, help="parallel processes")
    args = parser.parse_args()

    corpus = read_csv(DATA / "corpus_inventory.csv")
    if args.limit:
        corpus = corpus[: args.limit]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(parse_paper, corpus, chunksize=4))
    names = ("tables_index", "table_cells", "references", "tables_references_failures")
    totals = []
    for position, name in enumerate(names):
        rows = [row for result in results for row in result[position]]
        totals.append(len(rows))
        if not args.limit:
            write_csv(RESULTS / f"{name}.csv", rows)
    print(f"papers={len(corpus)} tables={totals[0]} values={totals[1]} references={totals[2]} flags={totals[3]}")


if __name__ == "__main__":
    main()
