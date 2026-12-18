"""Automated checks for deduplication rules, domain taxonomy, SciREX scorer, and corpus integrity."""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from benchmark import evaluate, tag
from common import BENCHMARK, CONFIG, DATA, REPORT, RESULTS, ROOT, VALIDATION, norm_doi, norm_title, read_csv, read_json, sha256
from dedupe import exact_jaccard_candidates, find_duplicates, jaccard
from domains import classify_record, load_taxonomy

PAPER = {"id": "a", "doi": "10.21105/joss.00001", "title": "A toolkit for river flow modelling"}
TEXT = " ".join(f"word{i}" for i in range(300))


def signals(second):
    return {h["signal"] for h in find_duplicates([PAPER, {"id": "b", **second}])}


def test_doi_is_compared_without_prefix_or_case():
    copy = {"doi": "https://doi.org/10.21105/JOSS.00001", "title": "Something else entirely"}
    assert "doi" in signals(copy)


def test_title_ignores_case_and_punctuation():
    copy = {"doi": "10.1/x", "title": "A Toolkit for River-Flow Modelling."}
    assert "title" in signals(copy)


def test_small_title_change_goes_to_review():
    hits = find_duplicates([
        PAPER,
        {"id": "b", "doi": "10.1/x", "title": "A toolkit for river flow modeling"},
    ])
    assert [h["verdict"] for h in hits] == ["review"]


def test_same_body_text_is_caught_even_with_new_doi_and_title():
    first = {**PAPER, "text": TEXT}
    second = {"id": "b", "doi": "10.1/x", "title": "Renamed preprint", "text": TEXT + " extra"}
    assert any(
        h["signal"] == "text_overlap" and h["verdict"] == "duplicate"
        for h in find_duplicates([first, second])
    )


def test_unrelated_papers_pass():
    assert signals({"doi": "10.1/x", "title": "Galaxy morphology with neural networks"}) == set()


def test_exact_jaccard_candidates_matches_brute_force():
    docs = {
        "d1": set(range(0, 20)),
        "d2": set(range(10, 30)),  # overlap 10 / 30 = 0.333
        "d3": set(range(0, 18)),   # overlap with d1 = 18 / 20 = 0.90
        "d4": set(range(100, 120)),
    }
    fast = {(a, b): round(s, 4) for a, b, s in exact_jaccard_candidates(docs, 0.20)}
    brute = {
        (a, b): round(jaccard(docs[a], docs[b]), 4)
        for a in sorted(docs) for b in sorted(docs) if a < b and jaccard(docs[a], docs[b]) >= 0.20
    }
    assert fast == brute


def test_scorer_needs_exact_span_and_type():
    docs = [{"ner": [[0, 1, "Method"], [2, 4, "Task"]]}]
    result = evaluate(docs, [{(0, 1, "Method"), (2, 3, "Task")}])
    assert result["micro"] == {"precision": 0.5, "recall": 0.5, "f1": 0.5}


def test_tagger_prefers_longest_match():
    lexicon = {("neural",): ("Method", 1.0), ("neural", "network"): ("Method", 1.0)}
    assert tag(["A", "Neural", "Network"], lexicon, 0.5) == {(1, 3, "Method")}


def test_domain_taxonomy_and_classifier():
    _, domains = load_taxonomy()
    active = [c for c in domains if c != "D99"]
    assert active == [f"D{i:02d}" for i in range(1, 13)]
    dom, _, _ = classify_record("WordTokenizers.jl: Basic tools for tokenizing natural language", "NLP; tokenization")
    assert dom == "D01"


def test_inventory_matches_files_on_disk():
    rows = read_csv(DATA / "corpus_inventory.csv")
    assert len(rows) == 720
    assert {r["source"] for r in rows} == {"JOSS", "JOSE"}
    assert len({norm_doi(r["doi"]) for r in rows}) == 720
    assert len({norm_title(r["title"]) for r in rows}) == 720
    dom_counts = Counter(r["domain_code"] for r in rows)
    assert all(dom_counts[f"D{i:02d}"] == 60 for i in range(1, 13))
    for row in rows:
        assert all(row[k] for k in ("doi", "title", "year", "domain_code"))
        assert row["licence"] == "CC BY 4.0"
        assert row["licence_on_pdf"] == "yes"
        assert sha256(ROOT / row["file"]) == row["sha256"]
    assert len(list((DATA / "pdfs").rglob("*.pdf"))) == 720


def test_unified_inventory_and_compliance():
    inv = read_csv(DATA / "paper_inventory.csv")
    assert len(inv) >= 5600
    collected_sources = {r["source"] for r in inv if r["pdf_collected"] == "yes"}
    assert collected_sources == {"JOSS", "JOSE"}
    dup_summary = read_json(RESULTS / "duplicate_summary.json")
    assert dup_summary["corpus_duplicates"] == 0
    manifest = read_csv(BENCHMARK / "joss" / "joss_benchmark_manifest.csv")
    assert len(manifest) == 115
    for row in manifest:
        pdf_path = ROOT / row["pdf_file"]
        assert pdf_path.exists()
        assert sha256(pdf_path) == row["pdf_sha256"]
    assert (REPORT / "Corpus_Report_720_Patel_Hetkumar.pdf").exists()
    assert (REPORT / "Master_Inventory_Report_5696_Patel_Hetkumar.pdf").exists()
    assert len(list((REPORT / "figures").glob("*.png"))) == 4


def test_readme_has_no_em_dash_or_task_labels():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "\u2014" not in readme
    assert "\u2013" not in readme
    lower = readme.lower()
    assert "task 1" not in lower
    assert "week 01" not in lower
    assert "week 1" not in lower
    protocol = (VALIDATION / "REVIEW_PROTOCOL.md").read_text(encoding="utf-8")
    assert "[date]" not in protocol and "[name" not in protocol

