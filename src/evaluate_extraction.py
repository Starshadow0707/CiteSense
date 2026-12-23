"""Score extraction on the 720-PDF corpus and log pages that need manual review.

  1. Section headings and page numbers against PDF bookmarks (all 720 papers)
  2. Reading order of three methods against publisher JATS XML (663 papers have it)
  3. Failure log for manual review, merged with recorded review verdicts

Usage: python src/fetch_jats.py && python src/extract_text.py && python src/evaluate_extraction.py
"""
import re
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from common import CACHE, DATA, RESULTS, ROOT, VALIDATION, read_csv, read_json, write_csv, write_json
from extract_text import EXTRACTED, document_text
from headings import FULL, SIZE_AND_BOLD, SIZE_ONLY, detect_headings
from pdf_layout import analyse_document, baseline_groups, read_words, segment_lines
from scoring import (dehyphenate, jats_paragraphs, match_headings, on_page, prf, read_bookmarks,
                     reading_order_scores, shingles, split_of, stream_pages, tokens, usable_bookmarks)

VARIANTS = {"size_only": SIZE_ONLY, "size_or_bold": SIZE_AND_BOLD, "full_rules": FULL}
METHODS = ("stream", "naive", "column_aware")
JATS_DIR = CACHE / "jats"
MANUAL_REVIEW = VALIDATION / "extraction_manual_review.csv"
SEVERITY = {
    "TEXT_LOSS": "high", "ORDER_DRIFT": "high", "ENCODING": "high",
    "HEADING_MISSED": "medium", "HEADING_WRONG_PAGE": "medium", "LOW_TEXT_PAGE": "medium",
    "TABLE_REGION": "medium", "METHOD_DISAGREEMENT": "medium",
    "HEADING_EXTRA": "low", "BOOKMARK_ANCHOR_OFF": "low", "BOOKMARK_UNUSABLE": "low", "COLUMN_UNCERTAIN": "low", "ROTATED_TEXT": "low",
}


def table_like_rows(words):
    """Baselines that hold three or more separated cells, a sign of a table."""
    lines = segment_lines(words)
    per_baseline = Counter()
    for line in lines:
        per_baseline[round(line.top / 4)] += 1
    return sum(1 for n in per_baseline.values() if n >= 3)


def evaluate_paper(paper):
    path = ROOT / paper["file"]
    record = read_json(EXTRACTED / paper["domain_code"] / f"{paper['paper_id']}.json")
    pages, naive = read_words(path, paper["sha256"])
    body_size, analysis = analyse_document(pages)
    pid = paper["paper_id"]
    failures = []
    raw_pages = stream_pages(path)
    bookmarks, dangling = usable_bookmarks(read_bookmarks(path, paper["title"]), raw_pages)

    def log(code, page, detail):
        failures.append({"dataset": "corpus", "paper_id": pid, "page": page, "code": code,
                         "severity": SEVERITY[code], "detail": detail[:160]})

    # 1. Headings and page references
    for mark in dangling:
        log("BOOKMARK_UNUSABLE", mark["page"], f"bookmark text is not in the PDF: {mark['title']}")
    variants = {}
    for name, options in VARIANTS.items():
        found = detect_headings(analysis, body_size, paper["title"], options)
        pairs = match_headings(bookmarks, found)
        variants[name] = (len(pairs), len(found), len(bookmarks))
        if name == "full_rules":
            page_ok = sum(bookmarks[i]["page"] == found[j]["page"] for i, j in pairs)
            level_ok = sum(bookmarks[i]["level"] == found[j]["level"] for i, j in pairs)
            matched_ref = {i for i, _ in pairs}
            matched_found = {j for _, j in pairs}
            for i, mark in enumerate(bookmarks):
                if i not in matched_ref:
                    log("HEADING_MISSED", mark["page"], f"bookmark not detected: {mark['title']}")
            for j, item in enumerate(found):
                if j not in matched_found:
                    log("HEADING_EXTRA", item["page"], f"detected but not bookmarked: {item['text']}")
            verified = sum(on_page(found[j]["text"], raw_pages[found[j]["page"] - 1]) for _, j in pairs)
            anchor_off = 0
            for i, j in pairs:
                claimed, ours = bookmarks[i]["page"], found[j]["page"]
                if claimed == ours:
                    continue
                if on_page(found[j]["text"], raw_pages[claimed - 1]):
                    log("HEADING_WRONG_PAGE", ours, f"{found[j]['text']}: bookmark says page {claimed}")
                else:
                    anchor_off += 1
                    log("BOOKMARK_ANCHOR_OFF", ours,
                        f"{found[j]['text']}: bookmark says page {claimed}, text is not on that page")
    row = {
        "paper_id": pid, "split": split_of(pid), "source": paper["source"], "pages": len(pages),
        "bookmarks": len(bookmarks), "detected": variants["full_rules"][1],
        "matched": variants["full_rules"][0], "page_correct": page_ok, "level_correct": level_ok,
        "page_verified": verified, "bookmark_anchor_off": anchor_off, "bookmarks_unusable": len(dangling),
    }

    # 2. Reading order against publisher XML
    document = document_text(record)
    texts = {
        "stream": "\n".join(raw_pages),
        "naive": "\n".join(naive),
        "column_aware": document,
    }
    jats = JATS_DIR / f"{pid}.jats"
    paragraphs, titles = jats_paragraphs(jats) if jats.exists() else ([], [])
    row["has_jats"] = int(bool(paragraphs))
    for method in METHODS:
        scores = reading_order_scores(paragraphs, texts[method]) if paragraphs else None
        row[f"{method}_recall"], row[f"{method}_order"] = scores if scores else ("", "")
    found = [{"text": s["heading"], "page": s["page"]} for s in record["sections"]]
    row["jats_titles"] = len(titles)
    row["jats_titles_found"] = len(match_headings([{"title": t} for t in titles], found))

    if paragraphs:
        recall, order = row["column_aware_recall"], row["column_aware_order"]
        if recall < 0.85:
            log("TEXT_LOSS", "", f"only {recall:.1%} of publisher 5-word sequences found intact")
        if order < 0.90:
            log("ORDER_DRIFT", "", f"order score {order:.3f} against publisher XML")
    else:
        ours, stream = set(shingles(tokens(document))), set(shingles(tokens(dehyphenate(texts["stream"]))))
        overlap = len(ours & stream) / len(ours | stream) if ours | stream else 1.0
        if overlap < 0.65:
            log("METHOD_DISAGREEMENT", "", f"no publisher XML; overlap with file order only {overlap:.1%}")

    # 3. Page-level checks
    for number, (page, raw) in enumerate(zip(analysis, pages), 1):
        if len(page["text"]) < 200:
            log("LOW_TEXT_PAGE", number, f"{len(page['text'])} characters extracted")
        bad = len(re.findall(r"\(cid:\d+\)|\ufffd", page["text"]))
        if bad:
            log("ENCODING", number, f"{bad} glyphs without a Unicode mapping")
        if page["rotated"]:
            log("ROTATED_TEXT", number, f"{page['rotated']} rotated words left out")
        rows = table_like_rows(raw["words"])
        if rows >= 4:
            log("TABLE_REGION", number, f"{rows} table-like rows; cell order needs checking")
        if page["layout"] == "two_column":
            # JOSS and JOSE templates are single column, so this is usually a wide table.
            log("COLUMN_UNCERTAIN", number,
                f"read as two columns ({page['crossing_share']:.0%} of lines cross the gutter); check row order")
    layouts = Counter(p["layout"] for p in analysis)
    return row, variants, layouts, failures


def summarize(rows, variant_counts):
    """Aggregate metrics for one slice of papers."""
    total = lambda key: sum(r[key] for r in rows)
    out = {"papers": len(rows), "pages": total("pages")}
    out["headings"] = {
        name: prf(*(sum(v[name][k] for v in variant_counts) for k in range(3)))
        for name in VARIANTS
    }
    matched = total("matched")
    out["page_reference_accuracy"] = round(total("page_correct") / matched, 4) if matched else 0
    out["page_verified_in_raw_text"] = round(total("page_verified") / matched, 4) if matched else 0
    out["bookmark_anchor_off"] = total("bookmark_anchor_off")
    out["level_accuracy"] = round(total("level_correct") / matched, 4) if matched else 0
    out["bookmark_headings"] = total("bookmarks")
    out["bookmarks_unusable_dropped"] = total("bookmarks_unusable")
    jats = [r for r in rows if r["has_jats"]]
    out["jats_papers"] = len(jats)
    out["jats_title_recall"] = round(
        sum(r["jats_titles_found"] for r in jats) / max(1, sum(r["jats_titles"] for r in jats)), 4)
    out["reading_order"] = {
        method: {
            "text_recall_mean": round(sum(r[f"{method}_recall"] for r in jats) / len(jats), 4),
            "order_score_mean": round(sum(r[f"{method}_order"] for r in jats) / len(jats), 4),
            "papers_below_85_recall": sum(r[f"{method}_recall"] < 0.85 for r in jats),
        }
        for method in METHODS
    } if jats else {}
    return out


def apply_manual_review(failures):
    """Carry recorded verdicts into the log so that re-running never loses review work."""
    verdicts = {}
    if MANUAL_REVIEW.exists():
        for r in read_csv(MANUAL_REVIEW):
            verdicts[(r["dataset"], r["paper_id"], str(r["page"]), r["code"])] = r
    for f in failures:
        r = verdicts.get((f["dataset"], f["paper_id"], str(f["page"]), f["code"]))
        f["review_status"] = r["verdict"] if r else "open"
        f["reviewed_by"] = r["reviewer"] if r else ""
        f["review_note"] = r["note"] if r else ""
    return failures


def main():
    corpus = read_csv(DATA / "corpus_inventory.csv")
    if not any(JATS_DIR.glob("*.jats")):
        raise SystemExit("publisher XML not found; run: python src/fetch_jats.py")
    with ProcessPoolExecutor() as pool:
        results = list(pool.map(evaluate_paper, corpus, chunksize=4))
    rows = [r for r, _, _, _ in results]
    variants = [v for _, v, _, _ in results]
    layouts = Counter()
    for _, _, c, _ in results:
        layouts.update(c)
    failures = apply_manual_review([f for *_, fs in results for f in fs])
    order = {"high": 0, "medium": 1, "low": 2}
    failures.sort(key=lambda f: (order[f["severity"]], f["code"], f["paper_id"], str(f["page"])))

    write_csv(RESULTS / "extraction_per_paper.csv", rows)
    write_csv(RESULTS / "extraction_failures.csv", failures)
    summary = {"all": summarize(rows, variants), "page_layouts": dict(sorted(layouts.items()))}
    for split in ("dev", "test"):
        keep = [i for i, r in enumerate(rows) if r["split"] == split]
        summary[split] = summarize([rows[i] for i in keep], [variants[i] for i in keep])
    codes = defaultdict(int)
    for f in failures:
        codes[f["code"]] += 1
    summary["failures"] = {
        "total": len(failures), "papers_affected": len({f["paper_id"] for f in failures}),
        "by_code": dict(sorted(codes.items())),
        "papers_with_high_severity": len({f["paper_id"] for f in failures if f["severity"] == "high"}),
    }
    write_json(RESULTS / "extraction_evaluation.json", summary)
    s = summary["dev"]
    print("dev headings", s["headings"]["full_rules"], "page", s["page_reference_accuracy"],
          "level", s["level_accuracy"], "verified", s["page_verified_in_raw_text"], "anchor_off", s["bookmark_anchor_off"])
    print("dev order", {m: (v["text_recall_mean"], v["order_score_mean"]) for m, v in s["reading_order"].items()})
    print("results/extraction_evaluation.json holds the test split and the full corpus")


if __name__ == "__main__":
    main()
