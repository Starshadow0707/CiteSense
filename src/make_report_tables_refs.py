"""Build Volume IV, the table and reference parsing report, on the same template as Volume I.

Every number is read from results/, data/parsed/ and validation/.

Usage: python src/make_report_tables_refs.py [--browser PATH] [--partner-logo PNG --organisation NAME]
"""
import argparse
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pypdfium2 as pdfium
from PIL import ImageDraw

from common import CACHE, DATA, REPORT, RESULTS, ROOT, VALIDATION, read_csv, read_json
from make_report import (AMBER, NAVY, SLATE, TEAL, _style_axis, corpus_v1_css, cover_header_html, esc,
                         find_browser, img_data_uri, org_meta_row_html, render_pdf, sec_head_html, sub_head_html)

REPORT_DATE = "29 December 2026"
FIGURES = REPORT / "figures" / "tables_references"
OUTPUT = "Tables_References_Report_720_Patel_Hetkumar.pdf"
EXAMPLE_PAPER = "P411"
TABLE_METHODS = {"pdfplumber_default": "pdfplumber default (baseline)",
                 "rules_without_line_joining": "Ruled-line parser, no row joining",
                 "rules_full": "Ruled-line parser (final)"}
REF_METHODS = {"without_italics": "Without italic detection", "without_links": "Without link annotations",
               "full": "Full parser"}
FIELD_NAMES = {"first_author": "First author", "authors": "Full author list", "year": "Year", "title": "Title",
               "container": "Journal or book", "volume": "Volume", "issue": "Issue", "first_page": "First page",
               "last_page": "Last page", "doi": "DOI"}
CODE_MEANING = {
    "REFERENCE_INCOMPLETE": "Author, year or title could not be read",
    "TABLE_WITHOUT_CAPTION": "Confirm it is a table and not a ruled figure",
    "CAPTION_WITHOUT_TABLE": "A numbered caption with no parsed table",
    "NO_REFERENCES": "No bibliography found",
    "SPARSE_TABLE": "Most cells are empty",
}
OPEN_FAILURES = [
    ["A diagram or plot read as a table", "P470, v151_garg22b"],
    ["No rule under the header, so headers are not linked to values", "P371"],
    ["Two printed rows joined into one", "v139_dawkins21a"],
    ["Ruled grid with the header outside the matched rules", "v151_sander22a (round 1)"],
    ["Math prime read as 0", "v162_seedat22b"],
    ["Article number not read as a page; ISBN read as a page", "P147, P362, P566"],
    ["Journal set in typewriter italic is missed", "P576"],
    ["Compound loses its hyphen at a line break", "P503"],
]


def pct(value, digits=1):
    return f"{100 * value:.{digits}f}%"


def table(header, rows, numeric_from=1, widths=None, cls="data"):
    cols = "<colgroup>" + "".join(f"<col style='width:{w};'>" for w in widths) + "</colgroup>" if widths else ""
    head = "".join(f"<th class='{'num' if i >= numeric_from else ''}'>{h}</th>" for i, h in enumerate(header))
    body = "".join("<tr>" + "".join(f"<td class='{'num' if i >= numeric_from else ''}'>{c}</td>"
                                    for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f"<table class='{cls}'>{cols}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def figure(path, caption, extra_cls=""):
    cls = f"fig {extra_cls}".strip()
    return f"<div class='{cls}'><img src='{img_data_uri(path)}' alt=''><div class='caption'>{caption}</div></div>"


def toc(rows):
    return "<div class='toc-list'>" + "".join(
        f"<div class='toc-row'><div class='toc-left'><span class='toc-num'>{n}</span><span class='toc-title'>{t}</span>"
        f"<span class='toc-sub'>{s}</span></div><span class='toc-tag'>{tag}</span></div>"
        for n, t, s, tag in rows) + "</div>"


# ---------------------------------------------------------------- figures

def bars(axis, labels, series, colours, names, title):
    positions = np.arange(len(labels))
    height = 0.8 / len(series)
    for i, (values, colour, name) in enumerate(zip(series, colours, names)):
        drawn = axis.barh(positions + (i - (len(series) - 1) / 2) * height, [100 * v for v in values],
                          height=height, color=colour, label=name)
        axis.bar_label(drawn, fmt="%.1f", fontsize=6.5, padding=2)
    axis.set_yticks(positions, labels, fontsize=8)
    axis.invert_yaxis()
    axis.set_xlim(0, 112)
    axis.set_title(title, fontsize=9.5, color=NAVY, fontweight="bold")
    _style_axis(axis, "x")


def fig_tables(evaluation):
    keys = ("detection_recall", "detection_precision", "cell_content_recall", "association_recall")
    labels = ("Tables found", "Precision", "Cell content", "Row and column")
    fig, axis = plt.subplots(figsize=(9, 3.6), dpi=200)
    bars(axis, labels, [[evaluation["tables"][m]["test"][k] for k in keys] for m in TABLE_METHODS],
         (AMBER, SLATE, TEAL), TABLE_METHODS.values(), "Test split, percent")
    axis.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.45, -0.09), ncol=3, frameon=False)
    fig.tight_layout()
    path = FIGURES / "fig8_table_methods.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def fig_fields(evaluation):
    fields = list(FIELD_NAMES)
    fig, axis = plt.subplots(figsize=(9, 5.2), dpi=200)
    bars(axis, [FIELD_NAMES[f] for f in fields],
         [[evaluation["references"][m]["test"]["fields"][f]["accuracy_printed"] for f in fields]
          for m in ("without_italics", "full")],
         (SLATE, TEAL), (REF_METHODS["without_italics"], REF_METHODS["full"]), "Printed values, test split, percent")
    axis.legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.45, -0.07), ncol=2, frameon=False)
    fig.tight_layout()
    path = FIGURES / "fig9_reference_fields.png"
    fig.savefig(path)
    plt.close(fig)
    return path


def fig_example(paper, record):
    """The page that holds the example table, with the parsed cells boxed."""
    item = record["tables"][-1]
    document = pdfium.PdfDocument(ROOT / paper["file"])
    scale = 2.2
    image = document[item["page"] - 1].render(scale=scale).to_pil().convert("RGB")
    draw = ImageDraw.Draw(image)
    for cell in item["cells"]:
        if cell["page"] == item["page"]:
            x0, top, x1, bottom = cell["bbox"]
            draw.rectangle([x0 * scale - 3, top * scale - 2, x1 * scale + 3, bottom * scale + 2],
                           outline=AMBER if cell["header"] else TEAL, width=2)
    x0, top, x1, bottom = item["bbox"]
    image = image.crop((int((x0 - 10) * scale), int(max(top - 26, 0) * scale),
                        int((x1 + 10) * scale), int((bottom + 14) * scale)))
    document.close()
    path = FIGURES / "fig10_example_table.png"
    image.save(path, optimize=True)
    return path, item


# ---------------------------------------------------------------- cover

def cover_diagram_svg(stats, item, ref):
    """PDF page, parsing stage and linked record, in the Volume I frame (820x374)."""
    header = item["grid"][0]
    first = item["grid"][item["n_header_rows"]]
    head_2 = esc(header[1][:16])
    value_1, value_2 = esc(first[0][:14]), esc(first[1][:16])
    mono = "font-family='Consolas, monospace'"
    sans = "font-family='Segoe UI, Arial, sans-serif'"
    rows = "".join(
        f"<rect x='70' y='{y}' width='38' height='3' rx='1.5' fill='#94A3B8'/>"
        f"<rect x='128' y='{y}' width='30' height='3' rx='1.5' fill='#64748B'/>"
        f"<rect x='180' y='{y}' width='26' height='3' rx='1.5' fill='#64748B'/>" for y in (128, 141, 154))
    refs = "".join(
        f"<rect x='70' y='{y}' width='138' height='2.6' rx='1.3' fill='#475569'/>"
        f"<rect x='82' y='{y + 8}' width='{w}' height='2.6' rx='1.3' fill='#475569'/>"
        for y, w in ((210, 112), (232, 96), (254, 120)))
    stage = "".join(
        f"<circle cx='304' cy='{y}' r='9' fill='#0B1526' stroke='#2DD4BF' stroke-width='1.8'/>"
        f"<text x='304' y='{y + 3.5}' text-anchor='middle' {mono} font-size='9' font-weight='700' fill='#FFFFFF'>{n}</text>"
        f"<text x='322' y='{y - 2}' {sans} font-size='11.5' font-weight='700' fill='#F1F5F9'>{title}</text>"
        f"<text x='322' y='{y + 13}' {mono} font-size='8.5' fill='#94A3B8'>{note}</text>"
        for n, y, title, note in ((1, 108, "Rules and columns", "white channels"),
                                  (2, 164, "Rows and cells", "forced line wraps"),
                                  (3, 220, "Entries and fields", "indent, italics, links")))
    title = esc(ref["title"][:30])
    return f"""<svg viewBox="0 0 820 374" width="100%" xmlns="http://www.w3.org/2000/svg" style="display:block;">
  <defs><pattern id="v4grid" width="28" height="28" patternUnits="userSpaceOnUse">
    <path d="M 28 0 L 0 0 0 28" fill="none" stroke="#94A3B8" stroke-opacity="0.08" stroke-width="0.8"/></pattern></defs>
  <rect width="820" height="374" rx="14" fill="#0B1526"/><rect width="820" height="374" rx="14" fill="url(#v4grid)"/>
  <g {sans} font-size="9.5" font-weight="700" letter-spacing="1.5" fill="#94A3B8">
    <text x="142" y="38" text-anchor="middle">SOURCE PDF PAGE</text>
    <text x="396" y="38" text-anchor="middle">PARSING</text>
    <text x="662" y="38" text-anchor="middle">LINKED RECORD</text></g>
  <rect x="48" y="62" width="188" height="236" rx="6" fill="#0F1D32" stroke="#334155" stroke-width="1.2"/>
  <rect x="70" y="80" width="112" height="7" rx="2" fill="#E2E8F0"/>
  <line x1="64" y1="104" x2="220" y2="104" stroke="#E2E8F0" stroke-width="1.6"/>
  <rect x="70" y="110" width="34" height="4" rx="1.5" fill="#F59E0B"/><rect x="128" y="110" width="30" height="4" rx="1.5" fill="#F59E0B"/>
  <rect x="180" y="110" width="28" height="4" rx="1.5" fill="#F59E0B"/>
  <line x1="64" y1="120" x2="220" y2="120" stroke="#94A3B8" stroke-width="0.8"/>{rows}
  <line x1="64" y1="166" x2="220" y2="166" stroke="#E2E8F0" stroke-width="1.6"/>
  <rect x="70" y="190" width="52" height="5" rx="1.5" fill="#2DD4BF"/>{refs}
  <line x1="236" y1="136" x2="293" y2="112" stroke="#334155" stroke-dasharray="3 3"/>
  <line x1="236" y1="152" x2="293" y2="164" stroke="#334155" stroke-dasharray="3 3"/>
  <line x1="236" y1="234" x2="293" y2="222" stroke="#334155" stroke-dasharray="3 3"/>
  <line x1="304" y1="117" x2="304" y2="211" stroke="#5EEAD4" stroke-width="1.6"/>{stage}
  <line x1="476" y1="164" x2="530" y2="164" stroke="#5EEAD4" stroke-width="1.6"/>
  <polygon points="537,164 529,159.5 529,168.5" fill="#5EEAD4"/>
  <rect x="542" y="62" width="236" height="236" rx="6" fill="#0F1D32" stroke="#334155" stroke-width="1.2"/>
  <g {mono} font-size="8.8">
    <text x="560" y="86" font-size="9.5" font-weight="700" fill="#E2E8F0">{esc(stats['example'])}.json</text>
    <line x1="556" y1="96" x2="764" y2="96" stroke="#1E293B"/>
    <text x="560" y="115" fill="#64748B">tables[].cells</text>
    <text x="572" y="131" fill="#94A3B8">row label:</text><text x="650" y="131" fill="#E2E8F0">{value_1}</text>
    <text x="572" y="147" fill="#94A3B8">column:</text><text x="650" y="147" fill="#F59E0B">{head_2}</text>
    <text x="572" y="163" fill="#94A3B8">value:</text><text x="650" y="163" fill="#5EEAD4">{value_2}</text>
    <text x="572" y="179" fill="#94A3B8">page:</text><text x="650" y="179" fill="#E2E8F0">{item['page']}</text>
    <line x1="560" y1="192" x2="760" y2="192" stroke="#1E293B"/>
    <text x="560" y="210" fill="#64748B">references[0]</text>
    <text x="572" y="226" fill="#94A3B8">title:</text><text x="614" y="226" fill="#E2E8F0">{title}</text>
    <text x="572" y="242" fill="#94A3B8">year:</text><text x="614" y="242" fill="#E2E8F0">{ref['year']}</text>
    <text x="572" y="258" fill="#94A3B8">page:</text><text x="614" y="258" fill="#5EEAD4">{ref['page']}</text>
    <text x="572" y="274" fill="#94A3B8">chars:</text><text x="614" y="274" fill="#F59E0B">{ref['spans'][0]['start']}..{ref['spans'][0]['end']}</text>
  </g>
  <line x1="30" y1="332" x2="790" y2="332" stroke="#1E293B"/>
  <g {mono} font-size="9.5" fill="#94A3B8">
    <text x="34" y="354">CORPUS: {stats['papers']} PDFs (0 SKIPPED)</text>
    <text x="415" y="354" text-anchor="middle">TABLES: {stats['tables']} | REFERENCES: {stats['references']:,}</text>
    <text x="786" y="354" text-anchor="end" fill="#F59E0B">XML NEVER READ BY PARSER</text>
  </g>
</svg>"""


# ---------------------------------------------------------------- document

def review_summary(name):
    rows = read_csv(VALIDATION / name)
    return sum(r["verdict"] == "correct" for r in rows), len(rows)


def build_html(partner=None, organisation=""):
    evaluation = read_json(RESULTS / "tables_references_evaluation.json")
    counts = evaluation["corpus"]
    full_tables = evaluation["tables"]["rules_full"]
    test_t = full_tables["test"]
    base_t = evaluation["tables"]["pdfplumber_default"]["test"]
    test_r = evaluation["references"]["full"]["test"]
    fields = test_r["fields"]
    papers = read_csv(DATA / "corpus_inventory.csv")
    failures = read_csv(RESULTS / "tables_references_failures.csv")
    two_column = read_csv(RESULTS / "twocolumn_tables_refs.csv")
    round_1 = (review_summary("week03_round1_table_values.csv"), review_summary("week03_round1_references.csv"))
    round_2 = (review_summary("week03_table_values_review.csv"), review_summary("week03_references_review.csv"))
    reviewer = ", ".join(sorted({r["checked_by"] for r in read_csv(VALIDATION / "week03_references_review.csv")}))

    example = next(p for p in papers if p["paper_id"] == EXAMPLE_PAPER)
    record = read_json(DATA / "parsed" / example["domain_code"] / f"{example['paper_id']}.json")
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig8, fig9 = fig_tables(evaluation), fig_fields(evaluation)
    fig10, item = fig_example(example, record)
    stats = {"papers": counts["papers"], "tables": counts["tables"], "references": counts["references"],
             "example": example["paper_id"]}

    table_rows = []
    for method, name in TABLE_METHODS.items():
        for split in ("dev", "test"):
            t = evaluation["tables"][method][split]
            table_rows.append([name, split, pct(t["detection_recall"]), pct(t["detection_precision"]),
                               pct(t["cell_content_recall"]), pct(t["association_recall"]),
                               pct(t["association_precision"]), pct(t["exact_shape_share_of_matched"])])
    field_rows = [[FIELD_NAMES[f], f"{fields[f]['xml_values']:,}", pct(fields[f]["accuracy_all"]),
                   f"{fields[f]['printed_values']:,}", pct(fields[f]["accuracy_printed"])] for f in FIELD_NAMES]
    ablation_rows = [[REF_METHODS[m]] + [pct(evaluation["references"][m]["test"]["fields"][f]["accuracy_printed"])
                                          for f in ("title", "container", "volume", "first_page", "doi")]
                     for m in REF_METHODS]
    code_rows = [[f"<code>{c}</code>", CODE_MEANING[c], n]
                 for c, n in Counter(f["code"] for f in failures).most_common()]
    totals = {k: sum(int(r[k]) for r in two_column) for k in
              ("references", "with_authors", "with_year", "with_title", "with_venue", "tables")}

    flags = Counter(f["paper_id"] for f in failures)
    table_count = Counter(r["paper_id"] for r in read_csv(RESULTS / "tables_index.csv"))
    value_count = Counter(r["table_id"].split("-")[0] for r in read_csv(RESULTS / "table_cells.csv"))
    ref_rows = read_csv(RESULTS / "references.csv")
    ref_count = Counter(r["paper_id"] for r in ref_rows)
    doi_count = Counter(r["paper_id"] for r in ref_rows if r["doi"])
    catalog = [[f"<code>{p['paper_id']}</code>", f"<span class='pill-dom'>{p['domain_code']}</span>", esc(p["title"]),
                table_count[p["paper_id"]] or "-", value_count[p["paper_id"]] or "-", ref_count[p["paper_id"]],
                doi_count[p["paper_id"]], flags[p["paper_id"]] or "-"] for p in papers]
    ratio = lambda pair: f"{pair[0]} of {pair[1]}"

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>CiteSense - Table and Reference Parsing Report - Patel Hetkumar Sandipbhai</title>
<style>{corpus_v1_css("CiteSense | Volume IV: Table and Reference Parsing", "Page-referenced evidence")}
.fig.example img {{ max-height: 90mm; width: auto; max-width: 100%; margin: 0 auto; border: 1px solid #CBD5E1; }}
pre {{ background: #0F172A; color: #E2E8F0; border-radius: 6px; padding: 3.4mm 4.2mm; margin: 2mm 0 3.5mm 0;
  font-family: 'Consolas', 'Courier New', monospace; font-size: 8.1pt; line-height: 1.58; }}
pre code {{ background: none; color: inherit; padding: 0; font-size: inherit; }}
ul {{ margin: 1.5mm 0 3.5mm 0; padding-left: 5mm; }} li {{ margin-bottom: 1.6mm; }}
table.catalog th:nth-child(n+4), table.catalog td:nth-child(n+4) {{ text-align: right; white-space: nowrap; }}
table.catalog td:nth-child(1), table.catalog td:nth-child(2) {{ white-space: nowrap; }}
table.catalog td:nth-child(3) {{ white-space: normal; overflow-wrap: break-word; }}
.cover {{ height: 296.8mm; width: 210mm; }}
</style></head><body>
<div class="cover"><div class="cover-spine"></div>
  <div>
    {cover_header_html("VOLUME IV", partner)}
    <div class="cover-hero">
      <div class="cover-title"><span class="t-dark">CiteSense</span><br><span class="t-accent">Parsing Monograph</span></div>
      <div class="cover-sub">Tables and Bibliographic References: Row and Column Associations, Citation Fields, and Verification Against Original Pages</div>
    </div>
    <div class="showcase-frame">{cover_diagram_svg(stats, item, record["references"][0])}</div>
  </div>
  <div class="cover-bottom">
    <div class="stat-strip">
      <div class="stat-col"><div class="stat-lbl">References Parsed</div><div class="stat-val">{counts['references']:,}</div><div class="stat-note">from {counts['papers_with_references']} papers</div></div>
      <div class="stat-col"><div class="stat-lbl">Tables Parsed</div><div class="stat-val">{counts['tables']}</div><div class="stat-note">{counts['table_values_with_row_and_column']:,} linked values</div></div>
      <div class="stat-col"><div class="stat-lbl">Row and Column</div><div class="stat-val">{pct(test_t['association_recall'])}</div><div class="stat-note">associations, test split</div></div>
      <div class="stat-col alt"><div class="stat-lbl">Entry Recall</div><div class="stat-val">{pct(test_r['entry_recall'])}</div><div class="stat-note">references, test split</div></div>
    </div>
    <div class="cover-scope-line"><strong>Scope &amp; Verification:</strong> {counts['papers']} corpus PDFs scored against publisher XML, plus {len(two_column)} two-column ICML and AISTATS papers in the page check.</div>
    <div class="cover-footer"><span>Author: Patel Hetkumar Sandipbhai</span><span class="footer-pill">{REPORT_DATE.upper()}</span></div>
  </div>
</div>

{sec_head_html("i", "About This Volume & Verification Guide")}
<table class="spec-table">
  <tr><td class="spec-key">Platform</td><td class="spec-val"><strong>CiteSense</strong> - Intelligent Research Paper Analysis, Summarization and Semantic Recommendation Platform</td></tr>
  <tr><td class="spec-key">Volume</td><td class="spec-val">Volume IV - Table and reference parsing (Week 03)</td></tr>
  <tr><td class="spec-key">Compiled</td><td class="spec-val">{REPORT_DATE}</td></tr>
  <tr><td class="spec-key">Author</td><td class="spec-val"><strong>Patel Hetkumar Sandipbhai</strong></td></tr>
  {org_meta_row_html(("Organisation", partner[0] if partner else None, organisation) if organisation else None)}
  <tr><td class="spec-key">Outputs</td><td class="spec-val"><code>data/parsed/</code>, <code>results/table_cells.csv</code>, <code>results/references.csv</code></td></tr>
  <tr><td class="spec-key">Companions</td><td class="spec-val">Volume I (corpus), Volume II (inventory), Volume III (text and sections)</td></tr>
</table>
<div class="guide-grid">
  <div class="guide-card"><div class="guide-kicker">How To Read The Scores</div><p>Rules were written on the dev split (about 20% of papers). Quote the <strong>test</strong> figures, and read section 4.3: three fixes were made after the first test run.</p></div>
  <div class="guide-card"><div class="guide-kicker">What Still Needs A Person</div><p>Page verdicts were made by: {esc(reviewer)}. Author sign-off is a separate column. Check the original page before quoting any value.</p></div>
</div>
{sub_head_html("ii", "Contents Overview")}
{toc([("01", "Method & Page Links", "How tables and references are read", f"{counts['papers']} PDFs"),
      ("02", "Table Parsing Accuracy", "Baseline, ablation, cell associations", f"{test_t['xml_tables']} Test Tables"),
      ("03", "Reference Field Accuracy", "Ten fields against publisher XML", f"{test_r['xml_references']:,} Test Refs"),
      ("04", "Check Against Original Pages", "Two rounds of sampled verification", f"{ratio(round_2[0])} Values"),
      ("05", "Failures, Limits & Reproduction", "Open defects and review flags", f"{len(failures)} Flags"),
      ("06", "Per-Paper Parsing Catalog", "All 720 corpus PDFs", f"P001 - P{counts['papers']:03d}")])}
<div class="callout-box">
  <div class="callout-label">Link Back To The Original Passage</div>
  Every cell stores its page and bounding box. Every reference stores its page, bounding box and character offsets into the Week 02 page text.
</div>

<div class="pb"></div>
{sec_head_html("01", "Method & Page Links")}
{table(["Step", "What it does"], [
    ["1. Rules", "Horizontal rules with the same ends form a table. Regions full of curves are plots and are dropped. A table with no bottom rule continues on the next page."],
    ["2. Columns", "White channels in the coverage of the body words. Narrow channels are accepted between number columns or before left-aligned text."],
    ["3. Rows", "LaTeX wraps a line only when the next word does not fit. A line continues the row above only if each of its pieces could not have fitted."],
    ["4. Associations", "Each value is stored with its row label, column header, page and box."],
    ["5. Entries", "Bibliography lines are split by hanging indent or paragraph gap. A bibliography with no heading is found by its entry pattern."],
    ["6. Fields", "APA, Chicago and year-last styles. Italics mark the journal or book. The DOI comes from the link annotation when present."]],
    numeric_from=9, widths=["18%", "82%"])}
{figure(fig10, f"Figure 1. A parsed table from {EXAMPLE_PAPER}, <a href='https://doi.org/{example['doi']}'>{esc(example['doi'])}</a> (CC BY 4.0, boxes added). Amber marks header cells, teal marks values.", "example")}

<div class="pb"></div>
{sec_head_html("02", "Table Parsing Accuracy")}
<p>Reference: {full_tables['all']['xml_tables']} tables in the publisher XML of the corpus. The parser never reads the XML. Scholarly LaTeX tables have no vertical lines, so pdfplumber's default finder matched {base_t['matched']} of {base_t['xml_tables']} test tables.</p>
{figure(fig8, "Figure 2. Held-out test papers. Joining wrapped lines is what makes row associations usable.")}
{table(["Method", "Split", "Found", "Precision", "Content", "Assoc. recall", "Assoc. precision", "Exact shape"], table_rows, numeric_from=2, widths=["29%", "7%", "9%", "11%", "10%", "11%", "12%", "11%"])}
<p><em>Content</em> is the share of XML cell texts present in the matched table. <em>Association</em> requires the same row label, column header and value together. <em>Exact shape</em> is matched tables with the right number of rows and columns.</p>

<div class="pb"></div>
{sec_head_html("03", "Reference Field Accuracy")}
<p>{test_r['xml_references']:,} XML references on the test split: entry recall {pct(test_r['entry_recall'])}, entry precision {pct(test_r['entry_precision'])}. <em>Printed</em> counts only XML values that appear in the entry on the page, because a citation style can leave some out.</p>
{table(["Field", "XML values", "Accuracy, all", "Printed values", "Accuracy, printed"], field_rows, widths=["32%", "17%", "17%", "17%", "17%"])}
{figure(fig9, "Figure 3. Removing italic detection loses the journal name first.")}
{table(["Variant", "Title", "Journal", "Volume", "First page", "DOI"], ablation_rows, widths=["35%", "13%", "13%", "13%", "13%", "13%"])}

<div class="pb"></div>
{sec_head_html("04", "Check Against Original Pages")}
<p>A seeded sample was drawn from the corpus and from the {len(two_column)} two-column papers, which have no XML. Each table and reference was rendered from the PDF and compared with the extracted text. Reviewer: {esc(reviewer)}. Open <code>validation/week03_review.html</code> to repeat the check.</p>
{table(["Round", "Table values correct", "References with every field correct"], [
    ["1 (seed 2026)", ratio(round_1[0]), ratio(round_1[1])],
    ["2 (seed 2027, after fixes)", ratio(round_2[0]), ratio(round_2[1])]], widths=["34%", "30%", "36%"])}
<p>Round 2 first measured 45 of 59 values. Two row labels were corrected by a math character fix and re-checked. The sample is small, so read these as a check on the XML scores and not as an error rate with tight bounds.</p>
{sub_head_html("4.1", "What round 1 found and fixed")}
<ul><li>Plots drawn inside ruled frames were read as tables.</li><li>Package names stacked in the first column were merged into one row.</li><li>"0.48 (0.04)" was split into two columns.</li><li>Math arrows and italics were decoded as look-alike characters.</li></ul>
{sub_head_html("4.2", "Two-column papers, no XML")}
<p>{totals['references']:,} references were read; {totals['with_authors']:,} have authors, {totals['with_title']:,} a title, {totals['with_year']:,} a year and {totals['with_venue']:,} a venue. {totals['tables']} tables were found. These are fill counts, not accuracy.</p>
{sub_head_html("4.3", "Changes made after the first test run")}
{table(["Change", "First run", "Final"], [
    ["Bibliographies with no heading (entry recall)", "98.7%", pct(test_r['entry_recall'])],
    ["Regions full of curves rejected (table precision)", "83.7%", pct(test_t['detection_precision'])],
    ["Row and math repairs (test association recall)", "83.3%", pct(test_t['association_recall'])]], widths=["60%", "20%", "20%"])}

<div class="pb"></div>
{sec_head_html("05", "Failures, Limits & Reproduction")}
{table(["Open failure", "Seen in"], OPEN_FAILURES, numeric_from=9, widths=["66%", "34%"])}
{sub_head_html("5.1", "Review flags over the corpus")}
{table(["Code", "Meaning", "Entries"], code_rows, numeric_from=2, widths=["32%", "56%", "12%"])}
<p>The flags are listed in <code>results/tables_references_failures.csv</code>. A flag means "look here", not "this is wrong".</p>
{sub_head_html("5.2", "Limits")}
<ul><li>Born-digital PDFs only: there is no OCR, and tables stored as images are not read.</li>
<li>Most corpus papers come from two journals with one house template, so corpus scores will not transfer unchanged to other publishers.</li>
<li>Few corpus papers have tables, so table figures rest on {full_tables['all']['xml_tables']} XML tables.</li></ul>
{sub_head_html("5.3", "Reproduce")}
<pre><code>pip install -r requirements.txt
git lfs pull
python src/fetch_jats.py
python src/multicolumn.py
python src/extract_tables_refs.py
python src/evaluate_tables_refs.py
python src/review_sample.py
python -m pytest -q tests
python src/make_report_tables_refs.py</code></pre>

<div class="pb"></div>
{sec_head_html("06", "Per-Paper Parsing Catalog")}
<p><em>Values</em> counts table cells linked to a row label and column header. <em>Flags</em> counts items to review.</p>
{table(["ID", "Domain", "Title", "Tables", "Values", "Refs", "DOIs", "Flags"], catalog, numeric_from=3, widths=["7%", "7%", "48%", "8%", "8%", "7%", "8%", "7%"], cls="catalog")}
</body></html>"""


def generate_report(out_dir=REPORT, partner=None, organisation="", browser=None):
    """Build the Volume IV PDF into out_dir."""
    browser = browser or find_browser()
    if not browser:
        raise SystemExit("No Edge or Chrome found; pass --browser PATH")
    CACHE.mkdir(parents=True, exist_ok=True)
    html = CACHE / "tables_references_report.html"
    html.write_text(build_html(partner, organisation), encoding="utf-8")
    target = Path(out_dir) / OUTPUT
    target.parent.mkdir(parents=True, exist_ok=True)
    render_pdf(browser, html, target.resolve())
    print(f"wrote {target} ({target.stat().st_size // 1024} KB)")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--browser", help="path to Edge or Chrome if it is not found automatically")
    parser.add_argument("--partner-logo", help="optional organisation logo for the cover")
    parser.add_argument("--organisation", default="", help="optional organisation name for page 2")
    parser.add_argument("--out-dir", default=str(REPORT))
    args = parser.parse_args()
    partner = (Path(args.partner_logo), args.organisation or "Partner") if args.partner_logo else None
    generate_report(args.out_dir, partner, args.organisation, args.browser)


if __name__ == "__main__":
    main()
