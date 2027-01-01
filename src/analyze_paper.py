"""Analyze any research paper PDF end to end using CiteSense's Weeks 01-03 pipeline.

Usage:
  python src/analyze_paper.py path/to/paper.pdf [more.pdf ...] [--out output]

Writes one subfolder per PDF:
  paper.json        metadata, domain classification, layout summary, sections,
                    tables (with row/column associations), references, warnings
  text.md           page-referenced Markdown text in reading order
  sections.csv      detected section headings with page/doc offsets and bboxes
  references.csv    parsed bibliographic entries with page spans and DOIs
  tables/T*.csv     extracted tables with preserved row and column grids

Note: designed for born-digital scholarly PDFs. Scanned image-only pages are
flagged in warnings[] because OCR is not part of the core dependency set.
"""
import argparse
import csv
import json
import re
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium
from pypdf import PdfReader

from common import norm_doi, squash, write_csv
from domains import classify_record, domain_meta
from extract_baseline import CITATION_YEAR_RE, DOI_RE, PUBLISHED_RE, title_from_layout
from headings import detect_headings
from page_structure import read_structure
from pdf_layout import analyse_document, read_words
from references import document_references
from tables import associations, document_tables

SCHEMA_VERSION = "1.0"
PAGE_SEPARATOR = "\n\n"
BAD_GLYPH_RE = re.compile(r"\(cid:\d+\)|\ufffd")


def _extract_metadata(pdf_path, pages_analysis):
    """Read title, DOI, year and embedded metadata from page 1."""
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        p1_text = doc[0].get_textpage().get_text_bounded().replace("\r\n", "\n") if len(doc) else ""
    finally:
        doc.close()

    with pdfplumber.open(str(pdf_path)) as pdf:
        layout_title = squash(title_from_layout(pdf.pages[0])) if pdf.pages else ""

    embedded = PdfReader(str(pdf_path)).metadata
    embedded_title = squash(embedded.title or "") if embedded and embedded.title else ""
    title = embedded_title or layout_title

    doi_match = DOI_RE.search(p1_text)
    doi = norm_doi(doi_match.group(0).rstrip(".,;)")) if doi_match else ""

    year_match = PUBLISHED_RE.search(p1_text)
    year_source = "published_line" if year_match else ""
    if not year_match:
        year_match = CITATION_YEAR_RE.search(p1_text)
        year_source = "citation_block" if year_match else ""
    year = year_match.group(1) if year_match else ""

    opening = pages_analysis[0]["text"][:2500] if pages_analysis else ""
    domain_code, secondary_code, confidence = classify_record(title, "", opening, "")
    domain_name, domain_group = domain_meta(domain_code)
    secondary_name, _ = domain_meta(secondary_code) if secondary_code else ("", "")

    return {
        "title": title,
        "title_layout": layout_title,
        "title_embedded": embedded_title,
        "doi": doi,
        "year": year,
        "year_source": year_source,
        "domain_code": domain_code,
        "domain_name": domain_name,
        "domain_group": domain_group,
        "secondary_domain": secondary_code,
        "secondary_domain_name": secondary_name,
        "domain_confidence": confidence,
    }


def _collect_warnings(pages, sections, tables, references, metadata):
    """Build actionable manual-review warnings for an arbitrary input PDF."""
    warnings = []
    low_pages = [p["page"] for p in pages if len(p["text"].strip()) < 200]
    if low_pages:
        warnings.append(f"Low text (<200 chars) on pages {low_pages}: check for figures or scanned pages (no OCR).")
    enc_pages = [p["page"] for p in pages if BAD_GLYPH_RE.search(p["text"])]
    if enc_pages:
        warnings.append(f"Unmapped font glyphs ((cid:N)/U+FFFD) on pages {enc_pages}: inspect rendered page.")
    rot_pages = [p["page"] for p in pages if p["rotated_words_dropped"] > 0]
    if rot_pages:
        warnings.append(f"Rotated words skipped (often plot labels) on pages {rot_pages}.")
    if not metadata["title"]:
        warnings.append("No title detected on page 1.")
    if not metadata["doi"]:
        warnings.append("No DOI found on page 1.")
    if not metadata["year"]:
        warnings.append("No publication year found on page 1.")
    if len(sections) < 2:
        warnings.append("Fewer than 2 section headings detected: verify layout manually.")
    if not references:
        warnings.append("No bibliography section detected.")
    incomplete_refs = sum(1 for r in references if not (r["authors"] and r["year"] and r["title"]))
    if incomplete_refs:
        warnings.append(f"{incomplete_refs}/{len(references)} references missing author, year, or title.")
    uncaptioned = [t["index"] for t in tables if not t["caption"]]
    if uncaptioned:
        warnings.append(f"Tables without matched caption (verify not a drawn diagram/plot): {uncaptioned}.")
    return warnings


def analyze_pdf(pdf_path, out_dir="output"):
    """Run full CiteSense extraction pipeline on a single PDF and write artifacts."""
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    raw_pages, _ = read_words(pdf_path, key=f"cli_{pdf_path.stem}_{pdf_path.stat().st_size}")
    body_size, analysis = analyse_document(raw_pages)
    metadata = _extract_metadata(pdf_path, analysis)
    headings = detect_headings(analysis, body_size, metadata["title"])
    structure = read_structure(pdf_path, key=f"cli_{pdf_path.stem}_{pdf_path.stat().st_size}")
    tables = document_tables(structure)
    references = document_references(analysis, structure)

    pages, offset = [], 0
    for number, page in enumerate(analysis, 1):
        pages.append({
            "page": number,
            "width": round(page["width"], 2),
            "height": round(page["height"], 2),
            "layout": page["layout"],
            "gutter": page["gutter"],
            "char_start": offset,
            "char_end": offset + len(page["text"]),
            "rotated_words_dropped": page["rotated"],
            "text": page["text"],
            "margin_text": page["margin_text"],
        })
        offset += len(page["text"]) + len(PAGE_SEPARATOR)

    sections = []
    for h in headings:
        start = pages[h["page"] - 1]["char_start"]
        sections.append({
            "heading": h["text"],
            "number": h["number"],
            "level": h["level"],
            "page": h["page"],
            "page_offset": h["start"],
            "doc_offset": start + h["start"],
            "heading_end": start + h["end"],
            "bbox": h["bbox"],
        })
    total_chars = pages[-1]["char_end"] if pages else 0
    for i, sec in enumerate(sections):
        sec["section_end"] = sections[i + 1]["doc_offset"] if i + 1 < len(sections) else total_chars

    enriched_tables = []
    for t in tables:
        enriched_tables.append({**t, "associations": associations(t)})

    warnings = _collect_warnings(pages, sections, tables, references, metadata)

    folder = Path(out_dir) / pdf_path.stem
    (folder / "tables").mkdir(parents=True, exist_ok=True)

    payload = {
        "schema_version": SCHEMA_VERSION,
        "file": pdf_path.name,
        "n_pages": len(pages),
        "body_font_size": body_size,
        "metadata": metadata,
        "warnings": warnings,
        "pages": pages,
        "sections": sections,
        "tables": enriched_tables,
        "references": references,
    }
    (folder / "paper.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    md_lines = [f"# {metadata['title'] or pdf_path.stem}", ""]
    if metadata["doi"]:
        md_lines.append(f"**DOI:** `{metadata['doi']}`  ")
    if metadata["year"]:
        md_lines.append(f"**Year:** {metadata['year']} (`{metadata['year_source']}`)  ")
    md_lines.append(f"**Domain:** `{metadata['domain_code']}` - {metadata['domain_name']} (confidence {metadata['domain_confidence']})")
    md_lines.append("")
    for p in pages:
        md_lines += [f"<!-- page {p['page']} | layout={p['layout']} -->", "", p["text"], ""]
    (folder / "text.md").write_text("\n".join(md_lines), encoding="utf-8")

    write_csv(
        folder / "sections.csv",
        [
            {
                "level": s["level"], "number": s["number"], "heading": s["heading"],
                "page": s["page"], "page_offset": s["page_offset"],
                "doc_offset": s["doc_offset"], "section_end": s["section_end"],
                "bbox": " ".join(map(str, s["bbox"])),
            }
            for s in sections
        ],
        ["level", "number", "heading", "page", "page_offset", "doc_offset", "section_end", "bbox"],
    )

    write_csv(
        folder / "references.csv",
        [
            {
                "ref_index": r["index"], "page": r["page"], "style": r["style"],
                "authors": "; ".join(r["authors"]), "year": r["year"], "title": r["title"],
                "container": r["container"], "volume": r["volume"], "issue": r["issue"],
                "first_page": r["first_page"], "last_page": r["last_page"],
                "doi": r["doi"], "doi_source": r["doi_source"], "url": r["url"], "raw": r["raw"],
            }
            for r in references
        ],
        [
            "ref_index", "page", "style", "authors", "year", "title", "container",
            "volume", "issue", "first_page", "last_page", "doi", "doi_source", "url", "raw",
        ],
    )

    for t in tables:
        out_csv = folder / "tables" / f"T{t['index']}_p{t['page']}.csv"
        with open(out_csv, "w", newline="", encoding="utf-8") as handle:
            csv.writer(handle).writerows(t["grid"])

    return {
        "file": pdf_path.name,
        "folder": str(folder),
        "n_pages": len(pages),
        "domain": metadata["domain_code"],
        "sections": len(sections),
        "tables": len(tables),
        "references": len(references),
        "warnings": len(warnings),
    }


def main():
    parser = argparse.ArgumentParser(description="Extract structured JSON/CSV/Markdown from any research paper PDF.")
    parser.add_argument("pdf", nargs="+", help="Path(s) to input PDF file(s)")
    parser.add_argument("--out", default="output", help="Output directory (default: output)")
    args = parser.parse_args()
    for path in args.pdf:
        try:
            res = analyze_pdf(path, args.out)
            print(
                f"{res['file']}: {res['n_pages']} pages, domain={res['domain']}, "
                f"{res['sections']} sections, {res['tables']} tables, "
                f"{res['references']} references, {res['warnings']} warnings -> {res['folder']}"
            )
        except Exception as exc:
            print(f"{path}: failed ({type(exc).__name__}: {exc})")


if __name__ == "__main__":
    main()
