"""Week 3 evaluation: parsed tables and references against the publisher XML.

Rules were written while looking at the dev split only (scoring.split_of, about
one paper in five). The test figures are the ones to quote.

Tables are compared three ways (scoring_tables.py). References are matched one to
one and compared field by field (scoring_refs.py). Each is also run without one
signal at a time, to show what that signal is worth.

Outputs:
  results/tables_references_evaluation.json
  results/table_scores.csv               one row per XML table
  results/reference_mismatches.csv       every field that differs from the XML
  results/twocolumn_tables_refs.csv      PMLR two-column papers (no XML, counts only)

Usage: python src/fetch_jats.py && python src/evaluate_tables_refs.py
"""
from collections import Counter

import pdfplumber

import jats_truth
import scoring_refs
import scoring_tables
from common import BENCHMARK, CACHE, DATA, RESULTS, ROOT, read_csv, write_csv, write_json
from extract_tables_refs import parse_document
from page_structure import read_structure
from pdf_layout import analyse_document, read_words
from references import document_references, entry_links, italic_runs, join_entry, parse_entry, \
    reference_lines, split_entries
from scoring import split_of
from tables import document_tables

SPLITS = ("dev", "test", "all")
TABLE_METHODS = ("pdfplumber_default", "rules_without_line_joining", "rules_full")
REF_METHODS = ("without_italics", "without_links", "full")


def default_tables(path):
    """Baseline: pdfplumber's own table finder with its default settings."""
    found = []
    with pdfplumber.open(path) as doc:
        for number, page in enumerate(doc.pages, 1):
            for table in page.extract_tables():
                grid = [[(c or "").replace("\n", " ") for c in row] for row in table]
                if grid and grid[0]:
                    found.append({"grid": grid, "n_header_rows": 1, "n_rows": len(grid),
                                  "n_cols": len(grid[0]), "page": number})
    return found


def table_summary(totals):
    ratio = lambda a, b: round(totals[a] / totals[b], 4) if totals[b] else 0.0
    return {
        "xml_tables": totals["xml"], "parsed_tables": totals["parsed"], "matched": totals["matched"],
        "detection_recall": ratio("matched", "xml"), "detection_precision": ratio("matched", "parsed"),
        "exact_shape_share_of_matched": ratio("shape_exact", "matched"),
        "exact_columns_share_of_matched": ratio("cols_exact", "matched"),
        "cell_content_recall": ratio("content_hits", "ref_cells"),
        "cell_content_precision": ratio("content_hits", "found_cells"),
        "association_recall": ratio("link_hits", "ref_links"),
        "association_precision": ratio("link_hits", "found_links"),
        "same_row_and_column": ratio("position_hits", "ref_cells"),
    }


def score_tables(corpus):
    totals = {(m, s): Counter() for m in TABLE_METHODS for s in SPLITS}
    detail = []
    for paper in corpus:
        tree = jats_truth.parse(paper["paper_id"])
        if tree is None:
            continue
        reference = jats_truth.tables(tree)
        structure = read_structure(ROOT / paper["file"], paper["sha256"])
        outputs = {"rules_full": document_tables(structure),
                   "rules_without_line_joining": document_tables(structure, join_wrapped=False)}
        if reference:
            outputs["pdfplumber_default"] = default_tables(ROOT / paper["file"])
        split = split_of(paper["paper_id"])
        for method, found in outputs.items():
            pairs = scoring_tables.match_tables(reference, found)
            count = Counter(xml=len(reference), parsed=len(found), matched=len(pairs))
            # Cells of a missed table still count against recall.
            matched_refs = {i for i, _, _ in pairs}
            matched_found = {j for _, j, _ in pairs}
            for i, table in enumerate(reference):
                if i not in matched_refs:
                    count["ref_cells"] += sum(scoring_tables.bag(table["grid"]).values())
                    count["ref_links"] += sum(scoring_tables.triples(table["grid"], table["n_header_rows"]).values())
            for j, table in enumerate(found):
                if j not in matched_found:
                    count["found_cells"] += sum(scoring_tables.bag(table["grid"]).values())
                    count["found_links"] += sum(scoring_tables.triples(table["grid"], table["n_header_rows"]).values())
            results = {}
            for i, j, _ in pairs:
                results[i] = (found[j], scoring_tables.compare_pair(reference[i], found[j]))
                count.update(results[i][1])
            totals[method, split].update(count)
            totals[method, "all"].update(count)
            if method == "rules_full":
                for i, table in enumerate(reference):
                    item, result = results.get(i, (None, None))
                    detail.append({
                        "paper_id": paper["paper_id"], "split": split, "xml_table": i + 1,
                        "found": int(item is not None), "page": item["page"] if item else "",
                        "xml_rows": len(table["grid"]), "xml_cols": len(table["grid"][0]),
                        "parsed_rows": item["n_rows"] if item else "", "parsed_cols": item["n_cols"] if item else "",
                        "cells_in_xml": result["ref_cells"] if result else sum(scoring_tables.bag(table["grid"]).values()),
                        "cells_found": result["content_hits"] if result else 0,
                        "associations_in_xml": result["ref_links"] if result else
                        sum(scoring_tables.triples(table["grid"], table["n_header_rows"]).values()),
                        "associations_found": result["link_hits"] if result else 0})
    summary = {m: {s: table_summary(totals[m, s]) for s in SPLITS} for m in TABLE_METHODS}
    return summary, detail


def reference_variants(path, key):
    """Records from the full parser and from the parser with one signal removed."""
    pages, _ = read_words(path, key)
    _, analysis = analyse_document(pages)
    structure = read_structure(path, key)
    variants = {m: [] for m in REF_METHODS}
    variants["full"] = document_references(analysis, structure)
    keep = {r["raw"] for r in variants["full"]}
    for lines in split_entries(reference_lines(analysis)):
        raw = join_entry(lines)
        if raw not in keep:
            continue
        runs, links = italic_runs(lines, structure), entry_links(lines, structure)
        variants["without_italics"].append(dict(parse_entry(raw, (), links), raw=raw))
        variants["without_links"].append(dict(parse_entry(raw, runs, ()), raw=raw))
    return variants


def reference_summary(totals):
    ratio = lambda a, b: round(totals[a] / totals[b], 4) if totals[b] else 0.0
    return {
        "xml_references": totals["xml"], "parsed_references": totals["parsed"], "matched": totals["matched"],
        "entry_recall": ratio("matched", "xml"), "entry_precision": ratio("matched", "parsed"),
        "fields": {f: {"xml_values": totals[f, "n"], "accuracy_all": ratio((f, "ok"), (f, "n")),
                       "printed_values": totals[f, "pn"], "accuracy_printed": ratio((f, "pok"), (f, "pn"))}
                   for f in scoring_refs.FIELDS},
    }


def score_references(corpus):
    totals = {(m, s): Counter() for m in REF_METHODS for s in SPLITS}
    mismatches = []
    for paper in corpus:
        tree = jats_truth.parse(paper["paper_id"])
        reference = jats_truth.references(tree) if tree is not None else []
        if not reference:
            continue
        split = split_of(paper["paper_id"])
        variants = reference_variants(ROOT / paper["file"], paper["sha256"])
        pairs = scoring_refs.match_references(reference, variants["full"])
        for method, records in variants.items():
            count = Counter(xml=len(reference), parsed=len(records), matched=len(pairs))
            for i, j in pairs:
                record = records[j]
                for field, (expected, found) in scoring_refs.field_values(reference[i], record).items():
                    ok = scoring_refs.agrees(field, expected, found)
                    printed = scoring_refs.is_printed(field, expected, record["raw"])
                    count[field, "n"] += 1
                    count[field, "ok"] += ok
                    count[field, "pn"] += printed
                    count[field, "pok"] += ok and printed
                    if method == "full" and not ok and field != "first_author":
                        mismatches.append({
                            "paper_id": paper["paper_id"], "split": split, "ref_index": record["index"],
                            "page": record["page"], "field": field, "printed_in_entry": int(printed),
                            "xml": "; ".join(expected) if field == "authors" else expected,
                            "parsed": "; ".join(found) if field == "authors" else found,
                            "raw": record["raw"]})
            totals[method, split].update(count)
            totals[method, "all"].update(count)
    summary = {m: {s: reference_summary(totals[m, s]) for s in SPLITS} for m in REF_METHODS}
    return summary, mismatches


def two_column_counts():
    """PMLR papers have no XML: report what was parsed, for the manual sample."""
    rows = []
    for paper in read_csv(BENCHMARK / "multicolumn" / "multicolumn_manifest.csv"):
        path = CACHE / "pmlr" / f"{paper['paper_id']}.pdf"
        if not path.exists():
            continue
        tables, refs, _ = parse_document(path, paper["sha256"])
        rows.append({
            "paper_id": paper["paper_id"], "split": split_of(paper["paper_id"]), "references": len(refs),
            "with_authors": sum(bool(r["authors"]) for r in refs), "with_year": sum(bool(r["year"]) for r in refs),
            "with_title": sum(bool(r["title"]) for r in refs),
            "with_venue": sum(bool(r["container"]) for r in refs), "tables": len(tables)})
    return rows


def corpus_counts():
    failures = read_csv(RESULTS / "tables_references_failures.csv")
    tables = read_csv(RESULTS / "tables_index.csv")
    refs = read_csv(RESULTS / "references.csv")
    return {
        "papers": len(read_csv(DATA / "corpus_inventory.csv")), "tables": len(tables),
        "papers_with_tables": len({t["paper_id"] for t in tables}),
        "tables_over_more_than_one_page": sum(len(t["pages"].split()) > 1 for t in tables),
        "table_values_with_row_and_column": len(read_csv(RESULTS / "table_cells.csv")),
        "references": len(refs), "papers_with_references": len({r["paper_id"] for r in refs}),
        "references_with_doi": sum(bool(r["doi"]) for r in refs),
        "review_flags": dict(sorted(Counter(f["code"] for f in failures).items())),
    }


def main():
    corpus = read_csv(DATA / "corpus_inventory.csv")
    if not jats_truth.XML_DIR.exists():
        raise SystemExit("publisher XML is missing: run  python src/fetch_jats.py")
    table_result, table_detail = score_tables(corpus)
    ref_result, mismatches = score_references(corpus)
    write_csv(RESULTS / "table_scores.csv", table_detail)
    write_csv(RESULTS / "reference_mismatches.csv", mismatches)
    two_column = two_column_counts()
    if two_column:
        write_csv(RESULTS / "twocolumn_tables_refs.csv", two_column)
    else:
        print("two-column PDFs are not cached: run  python src/multicolumn.py  to include them")
    write_json(RESULTS / "tables_references_evaluation.json", {
        "note": "Rules were tuned on the dev split only. Quote the test split.",
        "corpus": corpus_counts(), "tables": table_result, "references": ref_result,
    })
    for split in ("dev", "test"):
        t, r = table_result["rules_full"][split], ref_result["full"][split]
        print(split, "tables", {k: t[k] for k in ("detection_recall", "detection_precision",
                                                  "cell_content_recall", "association_recall")})
        print(split, "refs entry", r["entry_recall"], r["entry_precision"],
              {f: v["accuracy_printed"] for f, v in r["fields"].items()})
    print("baseline test", table_result["pdfplumber_default"]["test"])
    print("no joining test", table_result["rules_without_line_joining"]["test"]["association_recall"])


if __name__ == "__main__":
    main()
