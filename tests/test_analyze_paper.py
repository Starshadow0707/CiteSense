"""Tests for the single-PDF analyzer CLI and header year citation fallback."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from analyze_paper import analyze_pdf
from common import read_csv
from extract_baseline import CITATION_YEAR_RE


def test_analyze_paper_end_to_end(tmp_path):
    corpus = {r["paper_id"]: r for r in read_csv(ROOT / "data" / "corpus_inventory.csv")}
    paper = corpus["P411"]
    res = analyze_pdf(ROOT / paper["file"], tmp_path)
    out = Path(res["folder"])

    assert res["n_pages"] == int(paper["pages"])
    assert res["sections"] >= 2
    assert res["references"] >= 5
    assert (out / "paper.json").exists()
    assert (out / "text.md").exists()
    assert (out / "sections.csv").exists()
    assert (out / "references.csv").exists()
    assert (out / "tables").is_dir()

    payload = json.loads((out / "paper.json").read_text(encoding="utf-8"))
    assert payload["metadata"]["doi"] == paper["doi"].lower()
    assert payload["metadata"]["domain_code"].startswith("D")
    assert isinstance(payload["warnings"], list)

    with open(out / "sections.csv", encoding="utf-8") as fh:
        sec_rows = list(csv.DictReader(fh))
    assert len(sec_rows) == len(payload["sections"])
    with open(out / "references.csv", encoding="utf-8") as fh:
        ref_rows = list(csv.DictReader(fh))
    assert len(ref_rows) == len(payload["references"])


def test_citation_year_fallback_matches_early_joss_format():
    sample = (
        "Silge et al., (2016). tidytext: Text Mining and Analysis Using Tidy Data "
        "Principles in R. Journal of Open Source Software, 1(3), 37, doi:10.21105/joss.00037"
    )
    match = CITATION_YEAR_RE.search(sample)
    assert match is not None and match.group(1) == "2016"


def test_license_file_present():
    lic = ROOT / "LICENSE"
    assert lic.exists()
    text = lic.read_text(encoding="utf-8")
    assert "MIT License" in text and "CC BY 4.0" in text


def test_isbn_not_parsed_as_page_and_article_numbers_kept():
    from references import parse_entry
    isbn_ref = parse_entry(
        "Doerr, B., & Neumann, F. (2019). Theory of evolutionary computation. Springer. ISBN: 9783030294144",
        [], [],
    )
    assert isbn_ref["first_page"] == ""
    art_r1 = parse_entry(
        "Hill, D. L. (2001). Medical image registration. Physics in Medicine & Biology, 46(3), R1.",
        ["Physics in Medicine & Biology"], [],
    )
    assert art_r1["first_page"] == "R1"
    art_v1 = parse_entry(
        "Jovanovic, N. (2016). Interactive tree visualization. PeerJ Preprints, 4, e2579v1.",
        ["PeerJ Preprints"], [],
    )
    assert art_v1["first_page"] == "e2579v1"
