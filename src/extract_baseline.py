"""Step 4: rule-based header and section extraction checked against publisher & gold metadata.

Evaluates both:
  1. All collected JOSS and JOSE PDFs in data/corpus_inventory.csv
  2. The 115-paper JOSS gold header benchmark in benchmark/joss/joss_header_gold.jsonl

Checks DOI, publication year, page-1 layout title, embedded PDF metadata title,
author surname recall on page 1, and core section presence (Summary, Statement of Need, References).

Usage: python src/extract_baseline.py
"""
import json
import re
import time
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import pdfplumber
import pypdfium2 as pdfium
from pypdf import PdfReader
from rapidfuzz import fuzz

from common import (
    BENCHMARK, DATA, RESULTS, ROOT, norm_doi, norm_title, read_csv,
    squash, write_csv, write_json,
)

DOI_RE = re.compile(r"10\.\d{4,9}/[-._;()/:a-z0-9]+", re.I)
PUBLISHED_RE = re.compile(r"Published:\s*\d{1,2}\s*[A-Za-z]+\s*(\d{4})")
CITATION_YEAR_RE = re.compile(
    r"(?:et\s+al\.?|[^\n,]{1,40}),\s*\(((?:19|20)\d\d)\)\.\s.{5,260}?Open\s+Source",
    re.S | re.I,
)
SUMMARY_RE = re.compile(r"(?m)^\s*(?:\d+\.?\s*)?Summary\b", re.I)
NEED_RE = re.compile(r"(?m)^\s*(?:\d+\.?\s*)?Statement of [Nn]eed\b", re.I)
REFS_RE = re.compile(r"(?m)^\s*(?:\d+\.?\s*)?(?:References|Bibliography)\b", re.I)


def fold_ascii(text):
    """Strip diacritics and lowercase for surname recall checks."""
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def title_from_layout(page):
    """Extract the largest font text in the top 60% of page one."""
    words = page.extract_words(extra_attrs=["size"], use_text_flow=False, x_tolerance=1.5)
    words = [w for w in words if w["top"] < page.height * 0.6]
    if not words:
        return ""
    biggest = max(round(w["size"], 1) for w in words)
    lines = [w for w in words if abs(w["size"] - biggest) < 0.6]
    lines.sort(key=lambda w: (round(w["top"]), w["x0"]))
    return " ".join(w["text"] for w in lines)


def read_pdfium_texts(corpus):
    """Extract page counts and full normalized text sequentially via pypdfium2."""
    texts = {}
    for paper in corpus:
        path = ROOT / paper["file"]
        doc = pdfium.PdfDocument(path)
        try:
            pages = len(doc)
            page_texts = [
                doc[i].get_textpage().get_text_bounded().replace("\r\n", "\n")
                for i in range(pages)
            ]
        finally:
            doc.close()
        texts[paper["paper_id"]] = (pages, page_texts[0] if page_texts else "", "\n".join(page_texts))
    return texts


def extract_one(args):
    """Score page-1 layout title, embedded title, DOI, year, authors, and sections."""
    paper, (pages, p1_text, full_text) = args
    t0 = time.perf_counter()
    path = ROOT / paper["file"]

    with pdfplumber.open(path) as doc:
        title_layout = squash(title_from_layout(doc.pages[0]))

    doi_hit = DOI_RE.search(p1_text)
    year_hit = PUBLISHED_RE.search(p1_text)
    year_source = "published_line" if year_hit else ""
    if not year_hit:
        year_hit = CITATION_YEAR_RE.search(p1_text)
        year_source = "citation_block" if year_hit else ""
    embedded = PdfReader(path).metadata
    title_embedded = (embedded.title or "") if embedded else ""

    doi_found = doi_hit.group(0).rstrip(".") if doi_hit else ""
    year_found = year_hit.group(1) if year_hit else ""

    authors = [a.strip() for a in (paper.get("authors") or "").split(";") if a.strip()]
    p1_folded = fold_ascii(p1_text)
    found_authors = 0
    for author in authors:
        surname = fold_ascii(author.split()[-1])
        if surname and surname in p1_folded:
            found_authors += 1
    author_recall = round(found_authors / len(authors), 4) if authors else 1.0

    elapsed = round(time.perf_counter() - t0, 4)
    exp_norm = norm_title(paper["title"])
    lay_norm = norm_title(title_layout)
    emb_norm = norm_title(title_embedded)

    return {
        "paper_id": paper["paper_id"],
        "source": paper["source"],
        "source_id": paper["source_id"],
        "domain_code": paper["domain_code"],
        "year": paper["year"],
        "pages": pages,
        "doi_ok": int(norm_doi(doi_found) == norm_doi(paper["doi"])),
        "year_ok": int(year_found == paper["year"]),
        "year_source": year_source,
        "title_layout_ok": int(lay_norm == exp_norm),
        "title_layout_fuzzy95": int(fuzz.ratio(lay_norm, exp_norm) >= 95),
        "title_embedded_ok": int(emb_norm == exp_norm),
        "title_layout_similarity": round(fuzz.ratio(lay_norm, exp_norm)),
        "n_authors": len(authors),
        "authors_found": found_authors,
        "author_surname_recall": author_recall,
        "has_summary": int(bool(SUMMARY_RE.search(full_text))),
        "has_statement_of_need": int(bool(NEED_RE.search(full_text))),
        "has_references": int(bool(REFS_RE.search(full_text))),
        "seconds": elapsed,
        "expected_title": paper["title"],
        "layout_title": title_layout,
    }


def summarize(rows):
    """Aggregate header & section extraction metrics over a list of extracted rows."""
    n = len(rows)
    if not n:
        return {}
    metrics = {}
    for field in (
        "doi_ok", "year_ok", "title_layout_ok", "title_layout_fuzzy95", "title_embedded_ok",
        "has_summary", "has_statement_of_need", "has_references",
    ):
        correct = sum(r[field] for r in rows)
        metrics[field] = {"correct": correct, "total": n, "accuracy": round(correct / n, 4)}
    metrics["author_surname_recall_mean"] = round(sum(r["author_surname_recall"] for r in rows) / n, 4)
    metrics["all_authors_found_pct"] = round(sum(1 for r in rows if r["author_surname_recall"] == 1.0) / n, 4)
    metrics["mean_pages"] = round(sum(r["pages"] for r in rows) / n, 2)
    metrics["mean_seconds_per_pdf"] = round(sum(r["seconds"] for r in rows) / n, 4)
    return metrics


def main():
    corpus = read_csv(DATA / "corpus_inventory.csv")
    texts = read_pdfium_texts(corpus)
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(extract_one, [(p, texts[p["paper_id"]]) for p in corpus]))

    write_csv(RESULTS / "header_extraction.csv", rows)

    by_source = defaultdict(list)
    by_domain = defaultdict(list)
    for r in rows:
        by_source[r["source"]].append(r)
        by_domain[r["domain_code"]].append(r)

    summary = {
        "total_papers": len(rows),
        "overall": summarize(rows),
        "by_source": {src: summarize(sub) for src, sub in sorted(by_source.items())},
        "by_domain_title_layout_accuracy": {
            dom: round(sum(r["title_layout_ok"] for r in sub) / len(sub), 4)
            for dom, sub in sorted(by_domain.items())
        },
    }
    write_json(RESULTS / "header_extraction_summary.json", summary)

    # Also score the 115 JOSS gold header benchmark subset directly
    gold_path = BENCHMARK / "joss" / "joss_header_gold.jsonl"
    if gold_path.exists():
        gold_ids = {
            json.loads(line)["source_id"]
            for line in gold_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        }
        gold_rows = [r for r in rows if r["source_id"] in gold_ids]
        write_csv(RESULTS / "joss_gold_baseline_per_paper.csv", gold_rows)
        write_json(RESULTS / "joss_gold_baseline_summary.json", {
            "n_papers": len(gold_rows),
            **summarize(gold_rows),
        })

    print("Corpus overall:", summary["overall"])


if __name__ == "__main__":
    main()
