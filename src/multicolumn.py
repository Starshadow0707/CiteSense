"""Compare reading order on real two-column research papers (ICML and AISTATS, PMLR).

The 720-paper corpus is mostly single column, so two-column behaviour is measured
on a separate set of 40 PMLR papers. Their PDFs are downloaded from pinned
commits, checked by SHA-256 and kept in .cache/ (they are not committed).

Usage: python src/multicolumn.py              # evaluate the pinned manifest
       python src/multicolumn.py --select     # rebuild the manifest (needs git)
"""
import argparse
import hashlib
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

from common import BENCHMARK, CACHE, RESULTS, read_csv, write_csv, write_json
from evaluate_extraction import METHODS, VARIANTS, apply_manual_review
from headings import detect_headings
from pdf_layout import analyse_document, baseline_groups, read_words
from scoring import (bookmark_order_scores, drop_unbookmarked_standard, match_headings, prf,
                     read_bookmarks, split_of, stream_pages, tokens, usable_bookmarks)

MANIFEST = BENCHMARK / "multicolumn" / "multicolumn_manifest.csv"
PDF_CACHE = CACHE / "pmlr"
VOLUMES = (("v139", "ICML 2021", 14), ("v151", "AISTATS 2022", 13), ("v162", "ICML 2022", 13))
MIN_BOOKMARKS = 5
MIN_PROSE_PAIRS = 12
RAW = "https://raw.githubusercontent.com/mlresearch/{volume}/{commit}/{path}"


def fetch(url, attempts=4):
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                return response.read()
        except urllib.error.URLError:
            if attempt == attempts - 1:
                raise
            time.sleep(3 * (attempt + 1))


def select():
    """Walk each volume in a fixed stride and keep the first papers that carry bookmarks."""
    rows = []
    PDF_CACHE.mkdir(parents=True, exist_ok=True)
    for volume, venue, wanted in VOLUMES:
        with tempfile.TemporaryDirectory() as folder:
            url = f"https://github.com/mlresearch/{volume}.git"
            subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout", "--depth", "1",
                            url, folder], check=True)
            git = lambda *a: subprocess.check_output(["git", "-C", folder, *a], text=True)
            commit = git("rev-parse", "HEAD").strip()
            files = sorted(f for f in git("ls-tree", "-r", "--name-only", "HEAD").split("\n")
                           if f.endswith(".pdf") and "supp" not in f)
        kept = 0
        for path in (f for start in range(25) for f in files[start::25]):
            if kept == wanted:
                break
            body = fetch(RAW.format(volume=volume, commit=commit, path=path))
            name = Path(path).stem
            target = PDF_CACHE / f"{volume}_{name}.pdf"
            target.write_bytes(body)
            marks = read_bookmarks(target)
            if len(marks) < MIN_BOOKMARKS:
                target.unlink()
                continue
            kept += 1
            rows.append({
                "paper_id": f"{volume}_{name}", "venue": venue, "volume": volume, "commit": commit,
                "path": path, "sha256": hashlib.sha256(body).hexdigest(), "size_kb": len(body) // 1024,
                "bookmarks": len(marks), "licence": "CC BY 4.0 (PMLR publication agreement)",
                "paper_url": f"https://proceedings.mlr.press/{volume}/{name}.html",
            })
            print(volume, kept, name, flush=True)
    write_csv(MANIFEST, rows)


def local_pdf(row):
    target = PDF_CACHE / f"{row['paper_id']}.pdf"
    if not target.exists() or hashlib.sha256(target.read_bytes()).hexdigest() != row["sha256"]:
        body = fetch(RAW.format(**row))
        if hashlib.sha256(body).hexdigest() != row["sha256"]:
            raise ValueError(f"{row['paper_id']}: checksum differs from the manifest")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
    return target


def is_prose(words):
    """Running text, as opposed to plot labels, table cells or equation fragments."""
    return len(words) >= 6 and sum(w.isalpha() and len(w) > 1 for w in words) >= 0.7 * len(words)


def side_by_side_pairs(words, width, prose_only=True):
    """Lines that sit next to each other across the middle of a two-column page.

    The PMLR template puts the gutter at the page centre, so this needs no help
    from our own column detector. Returns (end of left line, start of right line).
    A page counts only when it holds many such pairs.
    """
    middle, pairs = width / 2, []
    for group in baseline_groups(words):
        left = [w for w in group if w[1] <= middle]
        right = [w for w in group if w[0] >= middle]
        if len(left) + len(right) != len(group) or not left or not right:
            continue
        a, b = tokens(" ".join(w[6] for w in left)), tokens(" ".join(w[6] for w in right))
        if (is_prose(a) and is_prose(b)) if prose_only else (len(a) >= 4 and len(b) >= 4):
            pairs.append(" ".join(a[-3:] + b[:3]))
    return pairs if len(pairs) >= MIN_PROSE_PAIRS else []


def layout_title(analysis):
    lines = analysis[0]["lines"] if analysis else []
    if not lines:
        return ""
    biggest = max(l.size for l in lines)
    return " ".join(l.text for l in lines if l.size >= biggest - 0.3)


def evaluate_paper(row):
    path = local_pdf(row)
    pages, naive = read_words(path, row["sha256"])
    body_size, analysis = analyse_document(pages)
    title = layout_title(analysis)
    raw_pages = stream_pages(path)
    bookmarks, dangling = usable_bookmarks(read_bookmarks(path, title), raw_pages)
    pid = row["paper_id"]
    result = {"paper_id": pid, "venue": row["venue"], "split": split_of(pid), "pages": len(pages),
              "two_column_pages": sum(p["layout"] == "two_column" for p in analysis)}
    variants = {}
    for name, options in VARIANTS.items():
        found = detect_headings(analysis, body_size, title, options)
        pairs = match_headings(bookmarks, found)
        variants[name] = (len(pairs), len(found), len(bookmarks))
    found = detect_headings(analysis, body_size, title)
    matched = match_headings(bookmarks, found)
    fair = drop_unbookmarked_standard(bookmarks, found)
    result.update(bookmarks=len(bookmarks), bookmarks_unusable=len(dangling), detected=len(found),
                  detected_fair=len(fair), matched=len(matched),
                  page_correct=sum(bookmarks[i]["page"] == found[j]["page"] for i, j in matched))

    texts = {"stream": raw_pages, "naive": naive, "column_aware": [p["text"] for p in analysis]}
    pairs_by_page = [side_by_side_pairs(p["words"], p["width"]) for p in pages]
    any_pairs = [side_by_side_pairs(p["words"], p["width"], prose_only=False) for p in pages]
    result["line_pairs"] = sum(map(len, pairs_by_page))
    result["any_pairs"] = sum(map(len, any_pairs))
    for method in METHODS:
        scores = bookmark_order_scores(bookmarks, texts[method])
        normalized = [" ".join(tokens(t)) for t in texts[method]]
        glued = sum(pair in normalized[i] for i, pairs in enumerate(pairs_by_page) for pair in pairs)
        glued_any = sum(pair in normalized[i] for i, pairs in enumerate(any_pairs) for pair in pairs)
        result.update({f"{method}_intact": scores["intact"], f"{method}_pairs": scores["pairs"],
                       f"{method}_in_order": scores["pairs_in_order"], f"{method}_glued": glued,
                       f"{method}_glued_any": glued_any})

    failures = []

    def log(code, page, severity, detail):
        failures.append({"dataset": "multicolumn", "paper_id": pid, "page": page, "code": code,
                         "severity": severity, "detail": detail[:160]})

    hit = {i for i, _ in matched}
    for i, mark in enumerate(bookmarks):
        if i not in hit:
            log("HEADING_MISSED", mark["page"], "medium", f"bookmark not detected: {mark['title']}")
    used = {j for _, j in matched}
    for j, item in enumerate(found):
        if j not in used:
            log("HEADING_EXTRA", item["page"], "low", f"detected but not bookmarked: {item['text']}")
    normalized = [" ".join(tokens(p["text"])) for p in analysis]
    for i, pairs in enumerate(pairs_by_page):
        glued = sum(pair in normalized[i] for pair in pairs)
        if glued >= 3:
            log("COLUMNS_MERGED", i + 1, "high", f"{glued} of {len(pairs)} side-by-side lines joined")
    return result, variants, failures


def summarize(rows, variants):
    total = lambda key: sum(r[key] for r in rows)
    out = {"papers": len(rows), "pages": total("pages"), "two_column_pages": total("two_column_pages"),
           "bookmark_headings": total("bookmarks"), "bookmarks_unusable_dropped": total("bookmarks_unusable"),
           "side_by_side_prose_pairs": total("line_pairs"), "side_by_side_any_pairs": total("any_pairs")}
    out["headings"] = {name: prf(*(sum(v[name][k] for v in variants) for k in range(3))) for name in VARIANTS}
    out["heading_precision_excluding_unbookmarked_standard"] = round(total("matched") / max(1, total("detected_fair")), 4)
    out["page_reference_accuracy"] = round(total("page_correct") / max(1, total("matched")), 4)
    out["reading_order"] = {
        m: {
            "headings_intact": round(total(f"{m}_intact") / max(1, total("bookmarks")), 4),
            "heading_pairs_in_order": round(total(f"{m}_in_order") / max(1, total(f"{m}_pairs")), 4),
            "cross_column_lines_joined": round(total(f"{m}_glued") / max(1, total("line_pairs")), 4),
            # First version of the measure, kept for transparency: it also counts
            # plot labels and equations, where reading across is correct.
            "joined_including_non_prose": round(total(f"{m}_glued_any") / max(1, total("any_pairs")), 4),
        }
        for m in METHODS
    }
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--select", action="store_true", help="rebuild the pinned manifest")
    args = parser.parse_args()
    if args.select or not MANIFEST.exists():
        select()
    results = [evaluate_paper(row) for row in read_csv(MANIFEST)]
    rows = [r for r, _, _ in results]
    variants = [v for _, v, _ in results]
    failures = apply_manual_review([f for *_, fs in results for f in fs])
    write_csv(RESULTS / "multicolumn_per_paper.csv", rows)
    write_csv(RESULTS / "multicolumn_failures.csv", failures)
    summary = {"all": summarize(rows, variants)}
    for split in ("dev", "test"):
        keep = [i for i, r in enumerate(rows) if r["split"] == split]
        summary[split] = summarize([rows[i] for i in keep], [variants[i] for i in keep])
    summary["failures_by_code"] = dict(sorted(Counter(f["code"] for f in failures).items()))
    write_json(RESULTS / "multicolumn_evaluation.json", summary)
    dev = summary["dev"]
    print("dev papers", dev["papers"], "headings", dev["headings"]["full_rules"], "page", dev["page_reference_accuracy"],
          "precision_fair", dev["heading_precision_excluding_unbookmarked_standard"])
    for method, values in dev["reading_order"].items():
        print("dev", method, values)


if __name__ == "__main__":
    main()
