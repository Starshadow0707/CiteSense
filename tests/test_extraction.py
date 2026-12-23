"""Checks for text and section extraction: layout logic, offsets, outputs and reported numbers."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from common import DATA, RESULTS, ROOT, VALIDATION, read_csv, read_json  # noqa: E402
from extract_text import document_text  # noqa: E402
from headings import detect_headings, strip_number  # noqa: E402
from pdf_layout import analyse_document, clean_text  # noqa: E402
from scoring import longest_increasing, prf, reading_order_scores, split_of, tokens  # noqa: E402

PROSE = "the quick brown fox jumps over the lazy dog near the quiet river bank today"


def line(text, x, top, size=10.0, bold=False, width=None):
    """Words for one printed line, spread evenly from x over the given width."""
    parts = text.split()
    natural = [len(p) * size * 0.45 for p in parts]
    space = size * 0.3
    if width and len(parts) > 1:
        space = (width - sum(natural)) / (len(parts) - 1)
    words = []
    for part, length in zip(parts, natural):
        words.append((x, x + length, top, top + size, size, bold, part))
        x += length + space
    return words


def page(words, width=612.0, height=792.0):
    return {"width": width, "height": height, "rotated": 0, "words": words}


def two_column_page():
    words = line("A Title Across Both Columns Of The Page", 150, 60, 16, True, 310)
    for i in range(24):
        words += line(f"left{i} " + " ".join(PROSE.split()[:8]), 60, 120 + i * 12, width=230)
        words += line(f"right{i} " + " ".join(PROSE.split()[:8]), 322, 126 + i * 12, width=230)
    return page(words)


def test_two_columns_are_read_one_after_the_other():
    _, result = analyse_document([two_column_page()])
    text = result[0]["text"]
    assert result[0]["layout"] == "two_column"
    assert text.index("Title Across") < text.index("left0 ")
    assert text.index("left23 ") < text.index("right0 ")


def test_wide_table_is_not_split_into_columns():
    words = []
    for i in range(20):
        words += line(f"row{i} alpha", 60, 100 + i * 14) + line("12.5", 220, 100 + i * 14)
        words += line(f"cell{i}", 330, 100 + i * 14) + line("0.91", 470, 100 + i * 14)
    _, result = analyse_document([page(words)])
    assert result[0]["layout"] == "single"
    assert result[0]["text"].index("row0 ") < result[0]["text"].index("cell0") < result[0]["text"].index("row1 ")


def test_sidebar_is_kept_out_of_the_article_text():
    words = []
    for i in range(20):
        words += line("licence note text", 40, 200 + i * 10, 7.0, width=105)
        words += line(f"body{i} " + PROSE, 167, 204 + i * 12, width=380)
    _, result = analyse_document([page(words, 595.0, 842.0)])
    assert result[0]["layout"] == "margin_column"
    assert "licence" not in result[0]["text"] and "licence" in result[0]["margin_text"]


def test_running_footer_is_removed_and_hyphenation_repaired():
    pages = []
    for number in range(1, 4):
        words = line("This sentence ends with a hyphen-", 60, 200) + line("ated word here.", 60, 212)
        words += line(f"Journal of Testing volume 7 page {number}", 60, 760)
        pages.append(page(words))
    _, result = analyse_document(pages)
    assert "hyphenated word here." in result[0]["text"]
    assert all("Journal of Testing" not in p["text"] for p in result)


def test_headings_carry_levels_and_exact_offsets():
    words = line("1 Introduction", 60, 100, 14, True) + line(PROSE, 60, 130) + line(PROSE, 60, 142)
    words += line("1.1 Motivation", 60, 170, 12, True) + line(PROSE, 60, 195)
    words += line("Lemma 3.", 60, 230, 10, True) + line(PROSE, 60, 245)
    body, result = analyse_document([page(words)])
    found = detect_headings(result, body)
    assert [(h["text"], h["level"]) for h in found] == [("1 Introduction", 1), ("1.1 Motivation", 2)]
    for heading in found:
        assert result[0]["text"][heading["start"]:heading["end"]] == heading["text"]


def test_text_helpers():
    assert clean_text("a\u2014b \ufb01t") == "a-b fit"
    assert len(clean_text("x\u2014y")) == 3, "dash replacement must not move offsets"
    assert strip_number("2.1 Results") == ("2.1", "Results")
    assert tokens("state-of-the-art\nmodel") == ["state", "of", "the", "art", "model"]


def test_reading_order_metric_punishes_interleaving():
    paragraphs = [PROSE.split(), "a second paragraph about methods and data used in the study".split()]
    good = " ".join(" ".join(p) for p in paragraphs)
    mixed = " ".join(w for pair in zip(*[p for p in paragraphs]) for w in pair)
    assert reading_order_scores(paragraphs, good) == (1.0, 1.0)
    assert reading_order_scores(paragraphs, mixed)[0] < 0.2
    assert longest_increasing([1, 2, 9, 3, 4]) == 4
    assert prf(8, 10, 8) == {"precision": 0.8, "recall": 1.0, "f1": 0.8889}
    assert split_of("P001") == split_of("P001")


@pytest.fixture(scope="module")
def records():
    corpus = read_csv(DATA / "corpus_inventory.csv")
    return [(p, read_json(DATA / "extracted" / p["domain_code"] / f"{p['paper_id']}.json")) for p in corpus]


def test_every_paper_has_a_record_tied_to_its_pdf(records):
    assert len(records) == 720
    for paper, record in records:
        assert record["pdf_sha256"] == paper["sha256"]
        assert record["n_pages"] == len(record["pages"]) >= 1


def test_every_heading_points_to_its_page_and_offset(records):
    checked = 0
    for _, record in records:
        text = document_text(record)
        for p in record["pages"]:
            assert text[p["char_start"]:p["char_end"]] == p["text"]
        previous = -1
        for s in record["sections"]:
            sheet = record["pages"][s["page"] - 1]
            assert sheet["char_start"] + s["page_offset"] == s["doc_offset"] > previous
            assert text[s["doc_offset"]:s["heading_end"]].replace("\n", " ").strip() == s["heading"]
            assert s["heading_end"] <= s["section_end"] <= len(text)
            previous = s["doc_offset"]
            checked += 1
    assert checked == len(read_csv(RESULTS / "section_headings.csv"))


def test_summary_matches_the_per_paper_table():
    summary = read_json(RESULTS / "extraction_evaluation.json")
    rows = read_csv(RESULTS / "extraction_per_paper.csv")
    total = lambda key: sum(int(r[key]) for r in rows)
    assert summary["all"]["papers"] == len(rows) == 720
    assert summary["all"]["headings"]["full_rules"] == prf(total("matched"), total("detected"), total("bookmarks"))
    assert summary["dev"]["papers"] + summary["test"]["papers"] == 720
    assert summary["failures"]["total"] == len(read_csv(RESULTS / "extraction_failures.csv"))


def test_review_verdicts_agree_with_the_failure_log():
    log = {(f["paper_id"], f["page"], f["code"]): f for f in read_csv(RESULTS / "extraction_failures.csv")}
    for r in read_csv(VALIDATION / "extraction_manual_review.csv"):
        key = (r["paper_id"], r["page"], r["code"])
        if r["verdict"] == "fixed":
            assert key not in log, f"{key} is marked fixed but still logged"
        else:
            assert log[key]["review_status"] == r["verdict"]


def test_no_long_dash_in_any_project_file():
    names = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout.split("\n")
    skip = (".pdf", ".png", ".gz", ".jpg")
    bad = [n for n in names if n and not n.endswith(skip) and (ROOT / n).is_file()
           and "\u2014" in (ROOT / n).read_text(encoding="utf-8", errors="ignore")]
    assert not bad, bad[:10]
