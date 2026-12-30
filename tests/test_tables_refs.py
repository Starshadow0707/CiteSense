"""Week 3: parsing rules on small inputs, and integrity of the committed outputs."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from common import read_csv  # noqa: E402
from page_structure import repair_math  # noqa: E402
from references import join_entry, parse_entry, sentences, split_authors  # noqa: E402
from scoring_tables import compare_pair, triples  # noqa: E402
from tables import associations, document_tables, join_text  # noqa: E402

CORPUS = read_csv(ROOT / "data" / "corpus_inventory.csv")


# ---------------------------------------------------------------- tables

def word(x0, x1, top, text):
    return (x0, x1, top, top + 10, 10.0, "Serif", text)


def page(words, rules):
    return {"width": 600.0, "height": 800.0, "words": words, "hrules": rules,
            "vrules": [], "links": [], "drawings": []}


def booktabs(body, top=100.0):
    """A two column booktabs table; body is [(y, label or None, text)]."""
    words = [word(100, 130, top + 4, "Tool"), word(250, 300, top + 4, "Purpose")]
    for y, label, text in body:
        if label:
            words.append(word(100, 100 + 6 * len(label), y, label))
        x = 250
        for part in text.split():
            words.append(word(x, x + 6 * len(part), y, part))
            x += 6 * len(part) + 3
    bottom = body[-1][0] + 14
    return page(words, [(95.0, 420.0, top, 0.8), (95.0, 420.0, top + 18, 0.5), (95.0, 420.0, bottom, 0.8)])


def test_wrapped_cell_stays_in_its_row():
    body = [(125, "alpha", "reads every file in the"), (137, None, "directory"), (149, "beta", "writes")]
    table = document_tables([booktabs(body)])[0]
    assert (table["n_rows"], table["n_cols"], table["n_header_rows"]) == (3, 2, 1)
    assert table["grid"][1] == ["alpha", "reads every file in the directory"]
    assert table["grid"][2] == ["beta", "writes"]


def test_each_value_keeps_its_row_label_and_column_header():
    body = [(125, "alpha", "reads"), (137, "beta", "writes")]
    links = associations(document_tables([booktabs(body)])[0])
    assert [(a["row_label"], a["column_header"], a["value"]) for a in links] == \
        [("alpha", "Purpose", "reads"), ("beta", "Purpose", "writes")]


def test_region_full_of_curves_is_a_figure_not_a_table():
    figure = booktabs([(125, "alpha", "reads"), (137, "beta", "writes")])
    figure["drawings"] = [(150, 120, 200, 130)] * 20
    assert document_tables([figure]) == []


def test_caption_and_page_reference_are_recorded():
    sheet = booktabs([(125, "alpha", "reads"), (137, "beta", "writes")])
    sheet["words"] += [word(100, 130, 80, "Table"), word(133, 145, 80, "4:"), word(148, 200, 80, "Tools.")]
    table = document_tables([sheet])[0]
    assert table["label"] == "4" and table["page"] == 1
    assert all(cell["page"] == 1 and len(cell["bbox"]) == 4 for cell in table["cells"])


def test_wrap_repair_inside_cells():
    assert join_text("stan-", "dard") == "standard"
    assert join_text("Partial_", "Blink") == "Partial_Blink"
    assert join_text("block-wise", "solver") == "block-wise solver"


def test_table_scoring_separates_content_from_association():
    xml = {"grid": [["k", "a", "b"], ["x", "1", "2"]], "n_header_rows": 1}
    swapped = {"grid": [["k", "a", "b"], ["x", "2", "1"]], "n_header_rows": 1, "n_rows": 2, "n_cols": 3}
    result = compare_pair(xml, swapped)
    assert result["content_hits"] == result["ref_cells"] == 6
    assert result["link_hits"] == 0 and sum(triples(xml["grid"], 1).values()) == 2


def test_math_font_characters_are_repaired():
    chars = [{"text": "(cid:25)", "fontname": "AB+CMMI10"}, {"text": "=", "fontname": "AB+CMMI10"},
             {"text": "4", "fontname": "AB+CMR10"}]
    assert repair_math("\u03c0=4", chars) == "\u03c0/4"
    assert repair_math("a=4", [{"text": c, "fontname": "CMR10"} for c in "a=4"]) == "a=4"


# ---------------------------------------------------------------- references

def test_apa_entry_with_italic_journal():
    raw = ("Butler, K. T., Davies, D. W., & Walsh, A. (2018). Machine learning for materials science. "
           "Nature, 559(7715), 547-555. https://doi.org/10.1038/s41586-018-0337-2")
    ref = parse_entry(raw, ["Nature", "559"], ["https://doi.org/10.1038/s41586-018-0337-2"])
    assert ref["authors"] == ["Butler", "Davies", "Walsh"]
    assert (ref["year"], ref["title"]) == ("2018", "Machine learning for materials science")
    assert (ref["container"], ref["volume"], ref["issue"]) == ("Nature", "559", "7715")
    assert (ref["first_page"], ref["last_page"], ref["doi_source"]) == ("547", "555", "link")


def test_chicago_entry_with_quoted_title():
    raw = ("Ackermann, Marko, and Antonie J. van den Bogert. 2010. \u201cOptimality Principles for Gait.\u201d "
           "Journal of Biomechanics 43 (6):1055-60. doi:10.1016/j.jbiomech.2009.12.012.")
    ref = parse_entry(raw, ["Journal of Biomechanics"])
    assert ref["authors"] == ["Ackermann", "van den Bogert"]
    assert ref["title"] == "Optimality Principles for Gait"
    assert (ref["volume"], ref["issue"], ref["first_page"], ref["last_page"]) == ("43", "6", "1055", "1060")


def test_two_column_proceedings_entry_with_year_last():
    raw = ("Freund, Y. and Schapire, R. E. A decision-theoretic generalization of on-line learning. "
           "Journal of Computer and System Sciences, 55(1):119-139, 1997. 3, 7")
    ref = parse_entry(raw, ["Journal of Computer and System Sciences"])
    assert ref["authors"] == ["Freund", "Schapire"] and ref["year"] == "1997"
    assert ref["title"] == "A decision-theoretic generalization of on-line learning"
    assert (ref["volume"], ref["first_page"], ref["last_page"]) == ("55", "119", "139")


def test_organisation_author_is_kept_whole():
    assert split_authors("The pandas development team") == ["The pandas development team"]
    assert split_authors("Di Tommaso, P., & Notredame, C.") == ["Di Tommaso", "Notredame"]


def test_initials_do_not_end_a_sentence():
    assert sentences("J. C. Butcher. The numerical analysis. Wiley, 1987.")[:2] == \
        ["J. C. Butcher", "The numerical analysis"]


def test_wrapped_doi_is_joined_without_a_space():
    lines = [{"text": "Togo, A. (2018). Title. doi:10.1088/1742-6596/371/"}, {"text": "1/012062"}]
    assert join_entry(lines).endswith("doi:10.1088/1742-6596/371/1/012062")


# ---------------------------------------------------------------- committed outputs

def parsed(paper):
    return json.loads((ROOT / "data" / "parsed" / paper["domain_code"] / f"{paper['paper_id']}.json")
                      .read_text(encoding="utf-8"))


def test_one_parsed_file_per_paper_with_matching_checksum():
    for paper in CORPUS:
        record = parsed(paper)
        assert record["paper_id"] == paper["paper_id"] and record["pdf_sha256"] == paper["sha256"]


def test_every_table_grid_agrees_with_its_cells():
    for paper in CORPUS:
        for table in parsed(paper)["tables"]:
            assert len(table["grid"]) == table["n_rows"]
            assert all(len(line) == table["n_cols"] for line in table["grid"])
            for cell in table["cells"]:
                assert table["grid"][cell["row"]][cell["col"]] == cell["text"]


def test_reference_spans_point_into_the_week_2_page_text():
    for paper in CORPUS[::24]:
        pages = json.loads((ROOT / "data" / "extracted" / paper["domain_code"] / f"{paper['paper_id']}.json")
                           .read_text(encoding="utf-8"))["pages"]
        for ref in parsed(paper)["references"]:
            span = ref["spans"][0]
            passage = pages[span["page"] - 1]["text"][span["start"]:span["end"]]
            assert ref["raw"].split()[0] in passage, (paper["paper_id"], ref["index"])


def test_csv_totals_match_the_evaluation_file():
    evaluation = json.loads((ROOT / "results" / "tables_references_evaluation.json").read_text(encoding="utf-8"))
    counts = evaluation["corpus"]
    assert counts["papers"] == len(CORPUS) == 720
    assert counts["tables"] == len(read_csv(ROOT / "results" / "tables_index.csv"))
    assert counts["references"] == len(read_csv(ROOT / "results" / "references.csv"))


@pytest.mark.parametrize("name", ["week03_table_values_review.csv", "week03_references_review.csv"])
def test_every_sampled_item_has_a_verdict_and_an_image(name):
    for row in read_csv(ROOT / "validation" / name):
        assert row["verdict"] in {"correct", "wrong"}, row
        assert (ROOT / "validation" / row["crop"]).exists()


def test_no_long_dash_in_week_3_files():
    folders = ["src", "tests", "docs", "results", "validation", "data/parsed", "notebooks"]
    suffixes = {".py", ".md", ".csv", ".json", ".html", ".ipynb"}
    bad = [str(p) for f in folders for p in (ROOT / f).rglob("*")
           if p.suffix in suffixes and "\u2014" in p.read_text(encoding="utf-8", errors="ignore")]
    assert not bad, bad
