"""Extract page text and section headings with page references for the collected PDFs.

Outputs:
  data/extracted/<domain>/<paper_id>.json   page text, offsets, sections
  results/section_headings.csv              one row per heading
  results/page_layout.csv                   one row per page

Usage: python src/extract_text.py [--limit N] [--workers N]
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor

from common import DATA, RESULTS, ROOT, read_csv, sha256, write_csv
from headings import detect_headings
from pdf_layout import analyse_document, read_words

EXTRACTED = DATA / "extracted"
SCHEMA_VERSION = "1.0"
PAGE_SEPARATOR = "\n\n"


def build_record(paper, body_size, analysis, headings):
    """Assemble the per-paper JSON with page offsets and document offsets."""
    pages, offset = [], 0
    for number, page in enumerate(analysis, 1):
        pages.append({
            "page": number,
            "width": round(page["width"], 2), "height": round(page["height"], 2),
            "layout": page["layout"],
            "gutter": page["gutter"],
            "char_start": offset, "char_end": offset + len(page["text"]),
            "text": page["text"],
            "margin_text": page["margin_text"],
        })
        offset += len(page["text"]) + len(PAGE_SEPARATOR)
    sections = []
    for heading in headings:
        start = pages[heading["page"] - 1]["char_start"]
        sections.append({
            "heading": heading["text"], "number": heading["number"], "level": heading["level"],
            "page": heading["page"], "page_offset": heading["start"],
            "doc_offset": start + heading["start"], "heading_end": start + heading["end"],
            "bbox": heading["bbox"],
        })
    total = pages[-1]["char_end"] if pages else 0
    for i, section in enumerate(sections):
        section["section_end"] = sections[i + 1]["doc_offset"] if i + 1 < len(sections) else total
    return {
        "schema_version": SCHEMA_VERSION,
        "paper_id": paper["paper_id"], "doi": paper["doi"], "title": paper["title"],
        "pdf_file": paper["file"], "pdf_sha256": paper["sha256"],
        "licence": paper["licence"], "body_font_size": body_size,
        "page_separator": PAGE_SEPARATOR,
        "n_pages": len(pages), "sections": sections, "pages": pages,
    }


def document_text(record):
    """The full document string that doc_offset values point into."""
    return record["page_separator"].join(p["text"] for p in record["pages"])


def extract_paper(paper):
    path = ROOT / paper["file"]
    if not path.exists() or path.stat().st_size < 1000:
        raise FileNotFoundError(f"{paper['file']} is missing or is a Git LFS pointer (run: git lfs pull)")
    if sha256(path) != paper["sha256"]:
        raise ValueError(f"checksum mismatch for {paper['file']}")
    pages, _ = read_words(path, paper["sha256"])
    body_size, analysis = analyse_document(pages)
    headings = detect_headings(analysis, body_size, paper["title"])
    record = build_record(paper, body_size, analysis, headings)

    out = EXTRACTED / paper["domain_code"] / f"{paper['paper_id']}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")

    heading_rows = [
        {"paper_id": paper["paper_id"], "domain_code": paper["domain_code"], **{
            k: s[k] for k in ("level", "number", "heading", "page", "page_offset", "doc_offset", "section_end")},
         "bbox": " ".join(map(str, s["bbox"]))}
        for s in record["sections"]
    ]
    page_rows = [
        {"paper_id": paper["paper_id"], "page": i, "layout": p["layout"],
         "gutter": p["gutter"] or "", "gutter_source": p["gutter_source"],
         "crossing_share": p["crossing_share"], "chars": len(p["text"]),
         "margin_chars": len(p["margin_text"]), "rotated_words_dropped": p["rotated"],
         "furniture_lines_removed": len(p["furniture"])}
        for i, p in enumerate(analysis, 1)
    ]
    return heading_rows, page_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--limit", type=int, default=0, help="only the first N papers")
    parser.add_argument("--workers", type=int, default=None, help="parallel processes")
    args = parser.parse_args()

    corpus = read_csv(DATA / "corpus_inventory.csv")
    if args.limit:
        corpus = corpus[: args.limit]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(extract_paper, corpus, chunksize=4))
    headings = [row for h, _ in results for row in h]
    pages = [row for _, p in results for row in p]
    if not args.limit:
        write_csv(RESULTS / "section_headings.csv", headings)
        write_csv(RESULTS / "page_layout.csv", pages)
    print(f"papers={len(corpus)} pages={len(pages)} headings={len(headings)}")


if __name__ == "__main__":
    main()
