"""Step 0: build the unified Open Journals pool, multi-source inventory, and balanced selection.

Combines four scholarly sources:
  1. JOSS (openjournals/joss-papers, CC BY 4.0) - 3,833 papers
  2. JOSE (openjournals/jose-papers, CC BY 4.0) - 98 papers
  3. SciREX (allenai/SciREX, Apache-2.0 annotations; source PDFs not redistributed) - 438 papers
  4. arXiv-cited & arXiv-listing metadata pool (metadata only; licence per paper) - 1,328 raw records

Deduplicates cross-source arXiv overlaps against JOSS/JOSE/SciREX, links JOSS version pairs,
classifies records across D01-D12 (+ D99 fallback), and generates a 720-paper CC BY 4.0 selection
(60 papers per domain across all 12 domains).

Usage: python src/pool.py [--fetch] [--keep-selection]
"""
import argparse
import hashlib
import json
import random
import re
import subprocess
import tarfile
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

from rapidfuzz import fuzz, process

from common import (
    BENCHMARK, CACHE, CONFIG, DATA, JOSE_COMMIT, JOSE_RAW, JOSS_COMMIT, JOSS_RAW,
    RESULTS, norm_doi, norm_title, read_csv, squash, write_csv,
)
from domains import classify_record, domain_meta, load_taxonomy
from metadata_xml import crossref_fields, jats_fields

INVENTORY_FIELDS = [
    "record_id", "source", "source_id", "doi", "arxiv_id", "title", "title_status",
    "authors", "year", "keywords", "domain_code", "domain_name", "domain_group",
    "secondary_domain", "secondary_domain_name", "domain_confidence", "license",
    "access_status", "pdf_url", "landing_url", "pdf_collected", "pdf_file",
    "pdf_sha256", "pdf_size_kb", "version_group", "cited_by_n", "n_references",
    "scirex_split", "n_words", "n_relations", "n_entities", "benchmark_role",
]

POOL_FIELDS = [
    "source", "source_id", "doi", "title", "year", "authors", "keywords",
    "domain_code", "secondary_domain", "domain_confidence", "licence",
    "pdf_url", "landing_url",
]

MAX_CORPUS_PER_DOMAIN = 60


def fetch_file(url, target, tries=3):
    """Download a single URL to target if missing or empty."""
    target = Path(target)
    if target.exists() and target.stat().st_size > 0:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:
                target.write_bytes(resp.read())
            return target
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(2 * (attempt + 1))


def list_repo_files(repo_name, url, commit, pattern):
    """List canonical paper IDs and relative paths from a shallow blobless git clone."""
    repo = CACHE / f"{repo_name}-tree"
    if not repo.exists():
        subprocess.run(
            ["git", "clone", "--filter=blob:none", "--no-checkout", url, str(repo)],
            check=True,
        )
    listing = subprocess.run(
        ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", commit],
        capture_output=True, text=True, check=True,
    ).stdout
    return sorted(set(re.findall(pattern, listing, re.M))), listing


def load_joss_records(fetch=False):
    """Load all 3,833 JOSS records from baseline snapshot + cached/new XMLs."""
    baseline = {r["source_id"]: r for r in read_csv(DATA / "sources" / "joss_drive_baseline.csv")}
    if fetch:
        ids, listing = list_repo_files(
            "joss", "https://github.com/openjournals/joss-papers.git", JOSS_COMMIT,
            r"^(joss\.\d{5})/10\.21105\.joss\.\d{5}\.pdf$",
        )
    else:
        ids = sorted(set(baseline.keys()) | {
            p.name.replace("10.21105.", "").replace(".crossref.xml", "")
            for p in CACHE.glob("10.21105.joss.*.crossref.xml")
        })
        listing = ""

    rows = []
    for jid in ids:
        if jid in baseline:
            rows.append(dict(baseline[jid]))
            continue
        stem = f"10.21105.{jid}"
        xml_path = CACHE / f"{stem}.crossref.xml"
        jats_path = CACHE / f"{stem}.jats"
        if fetch:
            fetch_file(f"{JOSS_RAW}/{jid}/{stem}.crossref.xml", xml_path)
            jats_rel = f"{jid}/paper.jats/{stem}.jats" if f"{jid}/paper.jats/{stem}.jats" in listing else f"{jid}/{stem}.jats"
            try:
                fetch_file(f"{JOSS_RAW}/{jats_rel}", jats_path)
            except OSError:
                pass
        meta = crossref_fields(xml_path)
        extra = jats_fields(jats_path) if jats_path.exists() else {"authors": "", "keywords": "", "n_references": ""}
        authors = extra["authors"] or meta["authors"]
        rows.append({
            "source": "JOSS",
            "source_id": jid,
            "doi": meta["doi"],
            "arxiv_id": "",
            "title": meta["title"],
            "title_status": "from source metadata",
            "authors": authors,
            "year": meta["year"],
            "keywords": extra["keywords"],
            "domain_code": "D99",
            "domain_name": "",
            "domain_group": "",
            "secondary_domain": "",
            "secondary_domain_name": "",
            "domain_confidence": "0.0",
            "license": meta["licence_url"] or "http://creativecommons.org/licenses/by/4.0/",
            "access_status": "Full text PDF permitted (CC BY 4.0)",
            "pdf_url": f"{JOSS_RAW}/{jid}/{stem}.pdf",
            "landing_url": f"https://joss.theoj.org/papers/{meta['doi']}",
            "pdf_collected": "no",
            "pdf_file": "",
            "pdf_sha256": "",
            "pdf_size_kb": "",
            "version_group": "",
            "cited_by_n": "",
            "n_references": str(extra["n_references"]),
            "scirex_split": "",
            "n_words": "",
            "n_relations": "",
            "n_entities": "",
            "benchmark_role": "",
        })
    return rows


def load_jose_records(fetch=False):
    """Load all 98 JOSE records from cached or fetched Crossref/JATS XMLs."""
    jose_cache = CACHE / "jose"
    if fetch:
        ids, listing = list_repo_files(
            "jose", "https://github.com/openjournals/jose-papers.git", JOSE_COMMIT,
            r"^(jose\.\d{5})/10\.21105\.jose\.\d{5}\.pdf$",
        )
    else:
        ids = sorted({
            p.name.replace("10.21105.", "").replace(".crossref.xml", "")
            for p in jose_cache.glob("10.21105.jose.*.crossref.xml")
        })
        listing = ""

    rows = []
    for jid in ids:
        stem = f"10.21105.{jid}"
        xml_path = jose_cache / f"{stem}.crossref.xml"
        jats_path = jose_cache / f"{stem}.jats"
        if fetch:
            fetch_file(f"{JOSE_RAW}/{jid}/{stem}.crossref.xml", xml_path)
            jats_rel = f"{jid}/paper.jats/{stem}.jats" if f"{jid}/paper.jats/{stem}.jats" in listing else f"{jid}/{stem}.jats"
            try:
                fetch_file(f"{JOSE_RAW}/{jats_rel}", jats_path)
            except OSError:
                pass
        meta = crossref_fields(xml_path)
        extra = jats_fields(jats_path) if jats_path.exists() else {"authors": "", "keywords": "", "n_references": ""}
        authors = meta["authors"] or extra["authors"]
        rows.append({
            "source": "JOSE",
            "source_id": jid,
            "doi": meta["doi"],
            "arxiv_id": "",
            "title": meta["title"],
            "title_status": "from source metadata",
            "authors": authors,
            "year": meta["year"],
            "keywords": extra["keywords"],
            "domain_code": "D99",
            "domain_name": "",
            "domain_group": "",
            "secondary_domain": "",
            "secondary_domain_name": "",
            "domain_confidence": "0.0",
            "license": meta["licence_url"] or "http://creativecommons.org/licenses/by/4.0/",
            "access_status": "Full text PDF permitted (CC BY 4.0)",
            "pdf_url": f"{JOSE_RAW}/{jid}/{stem}.pdf",
            "landing_url": f"https://jose.theoj.org/papers/{meta['doi']}",
            "pdf_collected": "no",
            "pdf_file": "",
            "pdf_sha256": "",
            "pdf_size_kb": "",
            "version_group": "",
            "cited_by_n": "",
            "n_references": str(extra["n_references"]),
            "scirex_split": "",
            "n_words": "",
            "n_relations": "",
            "n_entities": "",
            "benchmark_role": "",
        })
    return rows


def load_scirex_records():
    """Load all 438 SciREX records from the local tar archive and benchmark manifest."""
    manifest = {r["scirex_doc_id"]: r for r in read_csv(BENCHMARK / "scirex" / "scirex_benchmark_manifest.csv")}
    rejected = {r["source_id"]: r for r in read_csv(BENCHMARK / "scirex" / "scirex_rejected_docs.csv")}
    rows = []
    with tarfile.open(BENCHMARK / "scirex" / "release_data.tar.gz") as tar:
        for split in ("train", "dev", "test"):
            member = next(m for m in tar.getmembers() if m.name.endswith(f"{split}.jsonl"))
            for line in tar.extractfile(member):
                doc = json.loads(line)
                doc_id = doc["doc_id"]
                info = manifest.get(doc_id)
                rej = rejected.get(doc_id)
                title = info["title"] if info else (rej["title"] if rej else f"[title pending lookup] {doc_id[:8]}")
                title_status = info["title_status"] if info else "read from document header"
                domain_code = info["domain_code"] if info else "D99"
                opening_text = " ".join(doc["words"][:450])
                rows.append({
                    "record_id": info["record_id"] if info else (rej["record_id"] if rej else ""),
                    "source": "SciREX",
                    "source_id": doc_id,
                    "doi": "",
                    "arxiv_id": "",
                    "title": title,
                    "title_status": title_status,
                    "authors": "",
                    "year": "",
                    "keywords": "",
                    "domain_code": domain_code,
                    "domain_name": "",
                    "domain_group": "",
                    "secondary_domain": "",
                    "secondary_domain_name": "",
                    "domain_confidence": "1.0" if domain_code != "D99" else "0.0",
                    "license": "Annotations: Apache-2.0 (allenai/SciREX); source paper text per original licence",
                    "access_status": "Annotations permitted; source PDF not redistributed",
                    "pdf_url": "",
                    "landing_url": f"https://api.semanticscholar.org/CorpusID:{doc_id}",
                    "pdf_collected": "no",
                    "pdf_file": "",
                    "pdf_sha256": "",
                    "pdf_size_kb": "",
                    "version_group": "",
                    "cited_by_n": "",
                    "n_references": "",
                    "scirex_split": split,
                    "n_words": str(len(doc["words"])),
                    "n_relations": str(len(doc["n_ary_relations"])),
                    "n_entities": str(len(doc.get("coref", {}))),
                    "benchmark_role": "SciREX extraction benchmark" if info else f"Excluded ({rej['gate_fail_reason']})",
                    "_opening_text": opening_text,
                })
    return rows


def clean_latex_title(title):
    """Normalize minor LaTeX formatting wrappers before fuzzy comparison."""
    cleaned = re.sub(r"\\texttt\{([^}]*)\}", r"\1", title or "")
    return norm_title(cleaned)


def apply_domain_classification(rows):
    """Classify D99/new records with domains.py and populate consistent domain names/groups."""
    for row in rows:
        code = row.get("domain_code", "D99") or "D99"
        sec = row.get("secondary_domain", "")
        conf = row.get("domain_confidence", "")
        opening = row.pop("_opening_text", "")
        if code == "D99" or row["source"] == "JOSE":
            p1, p2, c = classify_record(row["title"], row.get("keywords", ""), opening, row["source"])
            if p1 != "D99":
                code, sec, conf = p1, p2, str(c)
        name, group = domain_meta(code)
        row["domain_code"] = code
        row["domain_name"] = name
        row["domain_group"] = group
        row["secondary_domain"] = sec
        row["secondary_domain_name"] = domain_meta(sec)[0] if sec else ""
        row["domain_confidence"] = conf or "0.0"


def dedupe_cross_source(records):
    """Remove arXiv metadata entries that duplicate JOSS, JOSE, or SciREX records."""
    primary = [r for r in records if r["source"] in ("JOSS", "JOSE", "SciREX")]
    arxiv = [r for r in records if r["source"] in ("arXiv-cited", "arXiv-listing")]

    by_title = {}
    for rec in primary:
        nt = clean_latex_title(rec["title"])
        if nt and nt not in by_title:
            by_title[nt] = rec

    kept_arxiv, removed_log = [], []
    seen_arxiv_ids = set()
    primary_list = [(clean_latex_title(r["title"]), r) for r in primary if clean_latex_title(r["title"])]
    primary_titles = [t for t, _ in primary_list]
    arxiv_titles = [clean_latex_title(r["title"]) for r in arxiv]
    sim_matrix = process.cdist(arxiv_titles, primary_titles, scorer=fuzz.ratio, score_cutoff=94, workers=-1)

    for idx, rec in enumerate(arxiv):
        aid = rec["arxiv_id"] or rec["source_id"]
        if aid in seen_arxiv_ids:
            continue
        nt = arxiv_titles[idx]
        matched, rule = None, ""
        if nt in by_title:
            matched = by_title[nt]
            rule = "R3 identical normalised title"
        elif nt:
            row_scores = sim_matrix[idx]
            if row_scores.any():
                j = int(row_scores.argmax())
                matched = primary_list[j][1]
                rule = f"R4 near identical title (ratio {round(float(row_scores[j]))})"

        if matched:
            removed_log.append({
                "removed_record_id": rec.get("record_id", ""),
                "removed_source": rec["source"],
                "removed_source_id": rec["source_id"],
                "removed_title": rec["title"],
                "kept_record_id": matched["record_id"],
                "kept_source": matched["source"],
                "kept_source_id": matched["source_id"],
                "kept_title": matched["title"],
                "dedup_rule": rule,
            })
        else:
            seen_arxiv_ids.add(aid)
            kept_arxiv.append(rec)

    return primary + kept_arxiv, removed_log


def detect_joss_version_pairs(open_records):
    """Detect JOSS version pairs (same normalised title or >=95 fuzzy title similarity)."""
    joss = [r for r in open_records if r["source"] == "JOSS"]
    by_norm = defaultdict(list)
    for r in joss:
        by_norm[norm_title(r["title"])].append(r)

    pairs = []
    seen_ids = set()
    for nt, group in by_norm.items():
        if nt and len(group) > 1:
            pairs.append(group)
            seen_ids.update(r["source_id"] for r in group)

    titles = [norm_title(r["title"]) for r in joss]
    scores = process.cdist(titles, titles, scorer=fuzz.ratio, score_cutoff=95, workers=-1)
    for i, j in zip(*scores.nonzero()):
        if i >= j:
            continue
        r1, r2 = joss[i], joss[j]
        if r1["source_id"] in seen_ids or r2["source_id"] in seen_ids:
            continue
        pairs.append([r1, r2])
        seen_ids.update([r1["source_id"], r2["source_id"]])

    version_rows = []
    for grp in sorted(pairs, key=lambda g: g[0]["source_id"]):
        vg_id = "VG-" + hashlib.md5(grp[0]["source_id"].encode()).hexdigest()[:6]
        for r in sorted(grp, key=lambda x: x["source_id"]):
            r["version_group"] = vg_id
            version_rows.append({
                "version_group": vg_id,
                "record_id": r["record_id"],
                "source_id": r["source_id"],
                "doi": r["doi"],
                "title": r["title"],
                "year": r["year"],
            })
    return version_rows, seen_ids


def build_selection(inventory_rows, excluded_joss_ids):
    """Build balanced, idempotent 720-paper selection (60 per domain across D01-D12)."""
    by_source_id = {r["source_id"]: r for r in inventory_rows if r["source"] in ("JOSS", "JOSE")}

    # Mandatory seeds: 115 Drive JOSS gold benchmark + all 98 JOSE papers
    gold_ids = set()
    gold_jsonl = BENCHMARK / "joss" / "joss_header_gold.jsonl"
    if gold_jsonl.exists():
        for line in gold_jsonl.read_text(encoding="utf-8").splitlines():
            if line.strip():
                gold_ids.add(json.loads(line)["source_id"])

    jose_ids = {r["source_id"] for r in inventory_rows if r["source"] == "JOSE"}
    mandatory_ids = gold_ids | jose_ids

    # Prefer PDFs already present on disk when topping up each domain to MAX_CORPUS_PER_DOMAIN
    existing_on_disk = {
        p.stem.replace("10.21105.", "")
        for p in (DATA / "pdfs").rglob("*.pdf")
    }

    oversized_gold = {
        r["source_id"] for r in read_csv(BENCHMARK / "joss" / "joss_sampled_but_left_out.csv")
    } if (BENCHMARK / "joss" / "joss_sampled_but_left_out.csv").exists() else set()

    rng = random.Random(42)
    selected_by_domain = defaultdict(list)
    used_ids = set()

    for sid in sorted(mandatory_ids):
        rec = by_source_id.get(sid)
        if not rec or sid in excluded_joss_ids or rec["domain_code"] == "D99":
            continue
        selected_by_domain[rec["domain_code"]].append(rec)
        used_ids.add(sid)

    domains = [f"D{i:02d}" for i in range(1, 13)]
    for dom in domains:
        # First keep already-downloaded PDFs up to MAX_CORPUS_PER_DOMAIN
        on_disk_dom = [
            r for r in inventory_rows
            if r["source"] == "JOSS"
            and r["domain_code"] == dom
            and r["source_id"] in existing_on_disk
            and r["source_id"] not in used_ids
            and r["source_id"] not in excluded_joss_ids
        ]
        for rec in sorted(on_disk_dom, key=lambda r: r["source_id"]):
            if len(selected_by_domain[dom]) >= MAX_CORPUS_PER_DOMAIN:
                break
            selected_by_domain[dom].append(rec)
            used_ids.add(rec["source_id"])

        if len(selected_by_domain[dom]) >= MAX_CORPUS_PER_DOMAIN:
            continue

        candidates = [
            r for r in inventory_rows
            if r["source"] == "JOSS"
            and r["domain_code"] == dom
            and r["source_id"] not in used_ids
            and r["source_id"] not in excluded_joss_ids
            and r["source_id"] not in oversized_gold
        ]
        by_year = defaultdict(list)
        for c in candidates:
            by_year[c["year"]].append(c)
        for yr_list in by_year.values():
            yr_list.sort(key=lambda r: (0 if r["keywords"] else 1, r["source_id"]))
            rng.shuffle(yr_list)
        years = sorted(by_year.keys(), reverse=True)
        idx = 0
        while len(selected_by_domain[dom]) < MAX_CORPUS_PER_DOMAIN and any(by_year.values()):
            yr = years[idx % len(years)]
            if by_year[yr]:
                pick = by_year[yr].pop(0)
                selected_by_domain[dom].append(pick)
                used_ids.add(pick["source_id"])
            idx += 1
            if idx > 10000:
                break

    selection_rows = []
    for dom in domains:
        for rec in sorted(selected_by_domain[dom], key=lambda r: (r["source"], r["source_id"])):
            selection_rows.append({
                "source": rec["source"],
                "source_id": rec["source_id"],
                "doi": rec["doi"],
                "domain_code": dom,
            })
    return selection_rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true", help="Refresh JOSS/JOSE metadata from GitHub")
    parser.add_argument("--keep-selection", action="store_true", help="Preserve existing config/selection.csv")
    args = parser.parse_args()

    joss_rows = load_joss_records(fetch=args.fetch)
    jose_rows = load_jose_records(fetch=args.fetch)
    scirex_rows = load_scirex_records()
    arxiv_rows = read_csv(DATA / "sources" / "arxiv_metadata_pool.csv")

    # Reset PDF collection status cleanly before matching on-disk files
    all_rows = joss_rows + jose_rows + scirex_rows + arxiv_rows
    for r in all_rows:
        r["pdf_collected"] = "no"
        r["pdf_file"] = ""
        r["pdf_sha256"] = ""
        r["pdf_size_kb"] = ""

    apply_domain_classification(all_rows)

    # Preserve canonical Drive record_ids (BB-W01-00001..05598) and assign new sequential IDs
    max_num = max(
        int(r["record_id"].split("-")[-1])
        for r in all_rows
        if r.get("record_id") and r["record_id"].startswith("BB-W01-")
    )
    for r in all_rows:
        if not r.get("record_id"):
            max_num += 1
            r["record_id"] = f"BB-W01-{max_num:05d}"

    version_rows, version_ids = detect_joss_version_pairs(joss_rows + jose_rows)
    deduped_rows, removed_log = dedupe_cross_source(joss_rows + jose_rows + scirex_rows + arxiv_rows)

    # Merge baseline pre-filtered Drive duplicate removals + any newly detected cross-source overlaps
    by_source_id = {r["source_id"]: r["record_id"] for r in deduped_rows}
    baseline_dups_path = DATA / "sources" / "drive_duplicates_removed_log.csv"
    combined_dups = read_csv(baseline_dups_path) if baseline_dups_path.exists() else []
    for dl in combined_dups:
        dl["kept_record_id"] = by_source_id.get(dl["kept_source_id"], dl["kept_record_id"])
    seen_removed = {dl["removed_source_id"] for dl in combined_dups}
    for dl in removed_log:
        dl["kept_record_id"] = by_source_id.get(dl["kept_source_id"], dl["kept_record_id"])
        if dl["removed_source_id"] not in seen_removed:
            combined_dups.append(dl)

    # Attach benchmark_role tags cleanly
    gold_ids = {
        json.loads(l)["source_id"]
        for l in (BENCHMARK / "joss" / "joss_header_gold.jsonl").read_text(encoding="utf-8").splitlines()
        if l.strip()
    }
    for r in deduped_rows:
        if r["source"] == "JOSS" and r["source_id"] in gold_ids:
            r["benchmark_role"] = "JOSS header benchmark"

    # Write unified pool & master inventory
    pool_rows = [{
        "source": r["source"],
        "source_id": r["source_id"],
        "doi": r["doi"],
        "title": r["title"],
        "year": r["year"],
        "authors": r["authors"],
        "keywords": r["keywords"],
        "domain_code": r["domain_code"],
        "secondary_domain": r["secondary_domain"],
        "domain_confidence": r["domain_confidence"],
        "licence": "CC BY 4.0",
        "pdf_url": r["pdf_url"],
        "landing_url": r["landing_url"],
    } for r in deduped_rows if r["source"] in ("JOSS", "JOSE")]

    write_csv(DATA / "pool_metadata.csv", pool_rows, POOL_FIELDS)
    write_csv(DATA / "paper_inventory.csv", deduped_rows, INVENTORY_FIELDS)
    write_csv(RESULTS / "joss_version_pairs_kept.csv", version_rows,
              ["version_group", "record_id", "source_id", "doi", "title", "year"])
    write_csv(RESULTS / "duplicates_removed_log.csv", combined_dups,
              ["removed_record_id", "removed_source", "removed_source_id", "removed_title",
               "kept_record_id", "kept_source", "kept_source_id", "kept_title", "dedup_rule"])

    if not args.keep_selection:
        excluded_for_selection = set(version_ids)
        selection_rows = build_selection(deduped_rows, excluded_for_selection)
        write_csv(CONFIG / "selection.csv", selection_rows, ["source", "source_id", "doi", "domain_code"])

    # Update domain taxonomy counts
    _, domains_cfg = load_taxonomy()
    inv_counts = Counter(r["domain_code"] for r in deduped_rows)
    tax_rows = []
    for code, cfg in domains_cfg.items():
        tax_rows.append({
            "domain_code": code,
            "domain_name": cfg["name"],
            "domain_group": cfg["group"],
            "scope_note": cfg["include"],
            "records_in_inventory": inv_counts[code],
        })
    write_csv(CONFIG / "domain_taxonomy.csv", tax_rows)

    print(
        f"pool={len(pool_rows)} (JOSS={len(joss_rows)}, JOSE={len(jose_rows)}), "
        f"unified_inventory={len(deduped_rows)}, "
        f"cross_source_dups_removed={len(combined_dups)}, "
        f"version_pairs={len(version_rows)//2}, "
        f"D99_remaining={inv_counts['D99']}"
    )


if __name__ == "__main__":
    main()
