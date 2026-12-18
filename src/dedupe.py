"""Step 2: multi-scope duplicate detection across metadata pools and downloaded PDFs.

Four signals, from strictest to loosest:
  1. same DOI after normalising
  2. same file hash (byte-identical PDF)
  3. same title after removing case, accents and punctuation
  4. near match: fuzzy title similarity (>= 92) and word 5-gram Jaccard overlap

Signals 1 to 3 and a text overlap of 0.50 or more mark a pair as duplicate.
Softer matches (similar title >= 92, or text overlap 0.20 to 0.50) are logged for review.

Usage: python src/dedupe.py
"""
from collections import Counter, defaultdict
from itertools import combinations
import math

import pypdfium2 as pdfium
from rapidfuzz import fuzz, process

from common import (
    DATA, RESULTS, ROOT, norm_doi, norm_title, read_csv, sha256,
    write_csv, write_json,
)

TITLE_REVIEW = 92      # rapidfuzz ratio, 0-100
TEXT_DUPLICATE = 0.50  # Jaccard overlap of 5-word shingles
TEXT_REVIEW = 0.20


def exact_matches(records, key):
    """Find pairs sharing the same non-empty normalised key."""
    seen, pairs = {}, []
    for record in records:
        value = key(record)
        if not value:
            continue
        if value in seen:
            pairs.append((seen[value], record["id"]))
        else:
            seen[value] = record["id"]
    return pairs


def similar_titles(records, cutoff=TITLE_REVIEW):
    """Find pairs with distinct normalised titles whose fuzzy similarity >= cutoff."""
    indexed = [(r["id"], norm_title(r["title"])) for r in records if norm_title(r["title"])]
    if len(indexed) < 2:
        return []
    ids = [item[0] for item in indexed]
    titles = [item[1] for item in indexed]
    scores = process.cdist(titles, titles, scorer=fuzz.ratio, score_cutoff=cutoff, workers=-1)
    pairs = []
    for i, j in zip(*scores.nonzero()):
        if i < j and titles[i] != titles[j]:
            pairs.append((ids[i], ids[j], float(scores[i, j])))
    return pairs


def shingles(text, size=5):
    """Return hashed word n-grams for memory-efficient Jaccard checks."""
    words = norm_title(text).split()
    return {hash(tuple(words[i:i + size])) for i in range(max(len(words) - size + 1, 0))}


def jaccard(a, b):
    """Exact Jaccard similarity between two sets."""
    return len(a & b) / len(a | b) if a and b else 0.0


def body_text(path):
    """Extract all text from a PDF using pypdfium2."""
    pdf = pdfium.PdfDocument(path)
    try:
        return " ".join(page.get_textpage().get_text_bounded() for page in pdf)
    finally:
        pdf.close()


def exact_jaccard_candidates(sets_by_id, min_jaccard):
    """Exact AllPairs prefix-filtering candidate generator for Jaccard >= min_jaccard.

    Orders tokens by ascending document frequency so high-frequency boilerplate
    (e.g., Creative Commons footer lines) falls outside every document's prefix.
    Guaranteed zero false negatives for any pair with jaccard(A, B) >= min_jaccard.
    """
    items = [(rid, s) for rid, s in sets_by_id.items() if s]
    if len(items) < 2:
        return []

    df = Counter()
    for _, s in items:
        df.update(s)

    postings = defaultdict(list)
    ordered = {}
    for rid, s in items:
        tokens = sorted(s, key=lambda tok: (df[tok], tok))
        ordered[rid] = tokens
        prefix_len = len(tokens) - math.ceil(min_jaccard * len(tokens)) + 1
        for tok in tokens[:max(1, prefix_len)]:
            postings[tok].append(rid)

    candidate_pairs = set()
    for rids in postings.values():
        if len(rids) < 2:
            continue
        rids.sort()
        for i in range(len(rids)):
            a = rids[i]
            for j in range(i + 1, len(rids)):
                candidate_pairs.add((a, rids[j]))

    hits = []
    for a, b in sorted(candidate_pairs):
        overlap = jaccard(sets_by_id[a], sets_by_id[b])
        if overlap >= min_jaccard:
            hits.append((a, b, overlap))
    return hits


def find_duplicates(records):
    """Detect duplicates across DOI, SHA-256 hash, title, fuzzy title, and 5-gram overlap."""
    found = []

    def add(a, b, signal, score, verdict):
        found.append({
            "first": a,
            "second": b,
            "signal": signal,
            "score": round(score, 3),
            "verdict": verdict,
        })

    for a, b in exact_matches(records, lambda r: norm_doi(r.get("doi"))):
        add(a, b, "doi", 1, "duplicate")
    for a, b in exact_matches(records, lambda r: r.get("sha256")):
        add(a, b, "file_hash", 1, "duplicate")
    for a, b in exact_matches(records, lambda r: norm_title(r.get("title"))):
        add(a, b, "title", 1, "duplicate")
    for a, b, score in similar_titles(records):
        add(a, b, "similar_title", score / 100, "review")

    sets = {r["id"]: shingles(r["text"]) for r in records if r.get("text")}
    if len(sets) >= 2:
        for a, b, overlap in exact_jaccard_candidates(sets, TEXT_REVIEW):
            verdict = "duplicate" if overlap >= TEXT_DUPLICATE else "review"
            add(a, b, "text_overlap", overlap, verdict)
    return found


def highest_text_overlap(records):
    """Compute highest pairwise 5-gram Jaccard overlap across corpus PDFs."""
    sets = {r["id"]: shingles(r["text"]) for r in records if r.get("text")}
    if len(sets) < 2:
        return 0.0
    for threshold in (0.10, 0.03):
        hits = exact_jaccard_candidates(sets, threshold)
        if hits:
            return max(score for _, _, score in hits)
    return max(jaccard(a, b) for a, b in combinations(sets.values(), 2))


def main():
    pool = [
        {"id": r["source_id"], "doi": r["doi"], "title": r["title"]}
        for r in read_csv(DATA / "pool_metadata.csv")
    ]
    inventory = [
        {"id": r["record_id"], "doi": r["doi"], "title": r["title"]}
        for r in read_csv(DATA / "paper_inventory.csv")
    ]
    corpus_rows = read_csv(DATA / "corpus_inventory.csv")

    corpus = [
        {
            "id": row["paper_id"],
            "doi": row["doi"],
            "title": row["title"],
            "sha256": sha256(ROOT / row["file"]),
            "text": body_text(ROOT / row["file"]),
        }
        for row in corpus_rows
    ]

    scopes = (("pool", pool), ("inventory", inventory), ("corpus", corpus))
    log = [
        {"scope": scope, **hit}
        for scope, records in scopes
        for hit in find_duplicates(records)
    ]
    fields = ["scope", "first", "second", "signal", "score", "verdict"]
    write_csv(RESULTS / "duplicate_log.csv", log, fields)

    summary = {
        "pool_records": len(pool),
        "inventory_records": len(inventory),
        "corpus_files": len(corpus),
        "pool_duplicates": sum(1 for h in log if h["scope"] == "pool" and h["verdict"] == "duplicate"),
        "pool_review": sum(1 for h in log if h["scope"] == "pool" and h["verdict"] == "review"),
        "inventory_duplicates": sum(1 for h in log if h["scope"] == "inventory" and h["verdict"] == "duplicate"),
        "inventory_review": sum(1 for h in log if h["scope"] == "inventory" and h["verdict"] == "review"),
        "corpus_duplicates": sum(1 for h in log if h["scope"] == "corpus" and h["verdict"] == "duplicate"),
        "corpus_review": sum(1 for h in log if h["scope"] == "corpus" and h["verdict"] == "review"),
        "highest_text_overlap_in_corpus": round(highest_text_overlap(corpus), 4),
    }
    write_json(RESULTS / "duplicate_summary.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
