"""Step 1: download permitted CC BY 4.0 PDFs and build the verified corpus inventory.

Supports both JOSS (openjournals/joss-papers) and JOSE (openjournals/jose-papers).
Title, DOI, publication year and licence come from Crossref XML; authors and keywords
come from JATS XML (falling back to Crossref XML when JATS is absent).

Usage: python src/collect.py
"""
import re
import shutil
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pypdfium2 as pdfium

from common import (
    CACHE, CONFIG, DATA, JOSE_RAW, JOSS_RAW, ROOT,
    norm_doi, read_csv, sha256, write_csv,
)
from domains import domain_meta, load_taxonomy
from metadata_xml import crossref_fields, jats_fields

CORPUS_FIELDS = [
    "paper_id", "record_id", "source", "source_id", "doi", "title", "year",
    "domain_code", "domain_name", "authors", "keywords", "licence", "licence_url",
    "licence_on_pdf", "doi_on_pdf", "jats_year", "pages", "size_kb", "sha256",
    "file", "source_url",
]


def fetch(url, target, tries=3):
    """Download URL to target if missing or empty."""
    if target.exists() and target.stat().st_size > 0:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                target.write_bytes(response.read())
            return target
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(2 * (attempt + 1))


def find_existing_pdf(stem):
    """Locate an already-downloaded PDF anywhere under data/pdfs/ to avoid re-downloading."""
    for match in (DATA / "pdfs").rglob(f"{stem}.pdf"):
        if match.stat().st_size > 0:
            return match
    return None


def prepare_one(pick):
    """Ensure PDF, Crossref XML, and optional JATS XML exist locally for one selection row."""
    source = pick["source"]
    source_id = pick["source_id"]
    domain = pick["domain_code"]
    stem = f"10.21105.{source_id}"
    raw_base = JOSE_RAW if source == "JOSE" else JOSS_RAW
    cache_dir = CACHE / "jose" if source == "JOSE" else CACHE

    pdf = DATA / "pdfs" / domain / f"{stem}.pdf"
    if not pdf.exists() or pdf.stat().st_size == 0:
        existing = find_existing_pdf(stem)
        if existing and existing != pdf:
            pdf.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(existing, pdf)
        else:
            fetch(f"{raw_base}/{source_id}/{stem}.pdf", pdf)

    crossref = cache_dir / f"{stem}.crossref.xml"
    if not crossref.exists() or crossref.stat().st_size == 0:
        fetch(f"{raw_base}/{source_id}/{stem}.crossref.xml", crossref)

    jats = cache_dir / f"{stem}.jats"
    jats_missing_marker = cache_dir / f"{stem}.jats.none"
    if (not jats.exists() or jats.stat().st_size == 0) and not jats_missing_marker.exists():
        found_jats = False
        for rel in (f"{source_id}/{stem}.jats", f"{source_id}/paper.jats/{stem}.jats"):
            try:
                fetch(f"{raw_base}/{rel}", jats, tries=1)
                found_jats = True
                break
            except OSError:
                continue
        if not found_jats:
            jats_missing_marker.touch()

    return pick, pdf, crossref, jats, f"{raw_base}/{source_id}/{stem}.pdf"


def inspect_one(args):
    """Verify PDF readability, page-1 CC BY licence note, DOI presence, and metadata."""
    number, (pick, pdf, crossref, jats, source_url), record_lookup = args
    source = pick["source"]
    source_id = pick["source_id"]
    domain = pick["domain_code"]

    meta = crossref_fields(crossref)
    extra = jats_fields(jats) if jats.exists() and jats.stat().st_size > 0 else {
        "authors": "", "keywords": "", "jats_year": "",
    }
    inv_rec = record_lookup.get(source_id, {})
    authors = extra["authors"] or meta["authors"] or inv_rec.get("authors", "")
    keywords = extra["keywords"] or inv_rec.get("keywords", "")
    year = meta["year"] or inv_rec.get("year", "")

    doc = pdfium.PdfDocument(pdf)
    try:
        pages = len(doc)
        front = doc[0].get_textpage().get_text_bounded()
        head_pages = " ".join(
            doc[i].get_textpage().get_text_bounded() for i in range(min(3, pages))
        )
    finally:
        doc.close()

    front_flat = " ".join(front.split())
    compact = re.sub(r"[^a-z0-9]+", "", head_pages.lower())
    licensed = "creativecommons" in compact and ("ccby" in compact or "40" in compact)
    doi_present = norm_doi(meta["doi"]) in front_flat.lower()
    dom_name, _ = domain_meta(domain)

    return {
        "paper_id": f"P{number:03d}",
        "record_id": inv_rec.get("record_id", ""),
        "source": source,
        "source_id": source_id,
        "doi": meta["doi"],
        "title": meta["title"],
        "year": year,
        "domain_code": domain,
        "domain_name": dom_name,
        "authors": authors,
        "keywords": keywords,
        "licence": "CC BY 4.0",
        "licence_url": meta["licence_url"] or "http://creativecommons.org/licenses/by/4.0/",
        "licence_on_pdf": "yes" if licensed else "no",
        "doi_on_pdf": "yes" if doi_present else "no",
        "jats_year": extra["jats_year"],
        "pages": pages,
        "size_kb": round(pdf.stat().st_size / 1024, 1),
        "sha256": sha256(pdf),
        "file": pdf.relative_to(ROOT).as_posix(),
        "source_url": source_url,
    }


def sync_inventory_and_taxonomy(corpus_rows):
    """Sync pdf_collected status into data/paper_inventory.csv and config/domain_taxonomy.csv."""
    inv_path = DATA / "paper_inventory.csv"
    if not inv_path.exists():
        return
    by_source_id = {r["source_id"]: r for r in corpus_rows}
    inv_rows = read_csv(inv_path)
    fields = list(inv_rows[0].keys())
    for row in inv_rows:
        hit = by_source_id.get(row["source_id"])
        if hit:
            row["pdf_collected"] = "yes"
            row["pdf_file"] = hit["file"]
            row["pdf_sha256"] = hit["sha256"]
            row["pdf_size_kb"] = str(hit["size_kb"])
        else:
            row["pdf_collected"] = "no"
            row["pdf_file"] = ""
            row["pdf_sha256"] = ""
            row["pdf_size_kb"] = ""
    write_csv(inv_path, inv_rows, fields)

    _, domains_cfg = load_taxonomy()
    inv_counts = {}
    corp_counts = {}
    for row in inv_rows:
        inv_counts[row["domain_code"]] = inv_counts.get(row["domain_code"], 0) + 1
    for row in corpus_rows:
        corp_counts[row["domain_code"]] = corp_counts.get(row["domain_code"], 0) + 1
    tax_rows = []
    for code, cfg in domains_cfg.items():
        tax_rows.append({
            "domain_code": code,
            "domain_name": cfg["name"],
            "domain_group": cfg["group"],
            "scope_note": cfg["include"],
            "records_in_inventory": inv_counts.get(code, 0),
            "pdfs_in_corpus": corp_counts.get(code, 0),
        })
    write_csv(CONFIG / "domain_taxonomy.csv", tax_rows)


def main():
    selections = read_csv(CONFIG / "selection.csv")
    inv_path = DATA / "paper_inventory.csv"
    record_lookup = {r["source_id"]: r for r in read_csv(inv_path)} if inv_path.exists() else {}

    with ThreadPoolExecutor(max_workers=12) as pool:
        prepared = list(pool.map(prepare_one, selections))

    # Note: pypdfium2 wraps a C library that is not thread-safe, so inspect sequentially.
    rows = [
        inspect_one((i, item, record_lookup))
        for i, item in enumerate(prepared, start=1)
    ]

    # Remove any orphan PDFs not in the verified corpus selection
    expected_files = {ROOT / r["file"] for r in rows}
    for pdf_path in (DATA / "pdfs").rglob("*.pdf"):
        if pdf_path not in expected_files:
            pdf_path.unlink()

    write_csv(DATA / "corpus_inventory.csv", rows, CORPUS_FIELDS)
    sync_inventory_and_taxonomy(rows)

    lic_ok = sum(1 for r in rows if r["licence_on_pdf"] == "yes")
    doi_ok = sum(1 for r in rows if r["doi_on_pdf"] == "yes")
    total_mb = sum(r["size_kb"] for r in rows) / 1024
    print(f"{len(rows)} papers written ({total_mb:.1f} MB); licence_on_pdf={lic_ok}/{len(rows)}, doi_on_pdf={doi_ok}/{len(rows)}")


if __name__ == "__main__":
    main()
