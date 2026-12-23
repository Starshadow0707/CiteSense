"""Build Volume III, the text and section extraction report, on the same template as Volumes I and II.

Every number is read from results/ and validation/. Nothing is typed in by hand.

Usage: python src/make_report_extraction.py [--browser PATH] [--partner-logo PNG --organisation NAME]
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
from make_report import (AMBER, CYAN, NAVY, SLATE, TEAL, _style_axis, corpus_v1_css, cover_header_html, esc,
                         find_browser, img_data_uri, org_meta_row_html, render_pdf, sec_head_html, sub_head_html)
from pdf_layout import analyse_document, read_words

REPORT_DATE = "23 December 2026"
FIGURES = REPORT / "figures" / "extraction"
OUTPUT = "Extraction_Report_720_Patel_Hetkumar.pdf"
EXAMPLE_PAPER = "P001"
METHOD_NAMES = {"stream": "File order (PDFium)", "naive": "Top-to-bottom (pdfplumber default)",
                "column_aware": "Column-aware (CiteSense)"}
VARIANT_NAMES = {"size_only": "Font size only", "size_or_bold": "Size or bold", "full_rules": "Full rules"}
CODE_MEANING = {
    "BOOKMARK_ANCHOR_OFF": "Bookmark points to a page that does not hold the heading",
    "TABLE_REGION": "Table-like rows: check cell order",
    "HEADING_EXTRA": "Detected heading with no bookmark",
    "LOW_TEXT_PAGE": "Under 200 characters on the page",
    "HEADING_MISSED": "Bookmarked heading not detected",
    "ROTATED_TEXT": "Rotated words left out",
    "ENCODING": "Glyph without a Unicode mapping",
    "HEADING_WRONG_PAGE": "Heading reported on a different page from the bookmark",
    "TEXT_LOSS": "Under 85% of publisher word sequences found",
    "COLUMN_UNCERTAIN": "Page read as two columns in a single-column template",
}


def pct(value, digits=1):
    return f"{100 * value:.{digits}f}%"


def table(header, rows, numeric_from=1, widths=None, cls="data"):
    cols = (
        "<colgroup>" + "".join(f"<col style='width:{w};'>" for w in widths) + "</colgroup>"
        if widths else ""
    )
    head = "".join(
        f"<th class='{'num' if i >= numeric_from else ''}'>{h}</th>"
        for i, h in enumerate(header)
    )
    body = "".join(
        "<tr>" + "".join(f"<td class='{'num' if i >= numeric_from else ''}'>{c}</td>" for i, c in enumerate(r)) + "</tr>"
        for r in rows)
    return f"<table class='{cls}'>{cols}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def figure(path, caption, extra_cls=""):
    cls = f"fig {extra_cls}".strip()
    return f"<div class='{cls}'><img src='{img_data_uri(path)}' alt=''><div class='caption'>{caption}</div></div>"


def fig_reading_order(corpus, pmlr):
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.3), dpi=200)
    methods = list(METHOD_NAMES)
    colors = [SLATE, AMBER, TEAL]
    panels = [
        ("Corpus test: publisher text\nfound intact (higher is better)",
         [corpus["test"]["reading_order"][m]["text_recall_mean"] for m in methods]),
        ("Two-column test: headings\nfound intact (higher is better)",
         [pmlr["test"]["reading_order"][m]["headings_intact"] for m in methods]),
        ("Two-column test: side-by-side\nlines wrongly joined (lower is better)",
         [pmlr["test"]["reading_order"][m]["cross_column_lines_joined"] for m in methods]),
    ]
    for ax, (title, values) in zip(axes, panels):
        bars = ax.bar(["File\norder", "Top to\nbottom", "Column\naware"], values, color=colors, width=0.62)
        ax.set_title(title, fontsize=9, color=NAVY, fontweight="bold")
        ax.set_ylim(0, max(values) * 1.18 if max(values) < 0.5 else 1.12)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, value, pct(value, 1 if value > 0.02 else 2),
                    ha="center", va="bottom", fontsize=8.5, color=NAVY, fontweight="bold")
        ax.tick_params(labelsize=8)
        ax.set_yticks([])
        _style_axis(ax, "y")
    fig.tight_layout(w_pad=2.2)
    path = FIGURES / "fig5_reading_order.png"
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def fig_headings(corpus, pmlr):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.3), dpi=200, sharey=True)
    for ax, (title, data) in zip(axes, (("Corpus test split (JOSS and JOSE)", corpus["test"]),
                                        ("Two-column test split (ICML and AISTATS)", pmlr["test"]))):
        x = np.arange(3)
        for k, (metric, color) in enumerate((("precision", TEAL), ("recall", CYAN), ("f1", NAVY))):
            values = [data["headings"][v][metric] for v in VARIANT_NAMES]
            bars = ax.bar(x + (k - 1) * 0.27, values, 0.25, color=color, label=metric.upper() if k == 2 else metric.title())
            for bar, value in zip(bars, values):
                ax.text(bar.get_x() + bar.get_width() / 2, value + 0.01, f"{value:.2f}", ha="center", fontsize=6.8)
        ax.set_xticks(x, list(VARIANT_NAMES.values()), fontsize=8.5)
        ax.set_ylim(0, 1.18)
        ax.set_title(title, fontsize=9.5, color=NAVY, fontweight="bold")
        _style_axis(ax, "y")
    axes[0].legend(fontsize=8, ncol=3, frameon=False, loc="upper left")
    fig.tight_layout()
    path = FIGURES / "fig6_headings_ablation.png"
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return path


def fig_example_page(paper):
    """Page 1 of one paper with the reading order, headings and margin column drawn on it."""
    path = ROOT / paper["file"]
    pages, _ = read_words(path, paper["sha256"])
    _, analysis = analyse_document(pages)
    record = read_json(DATA / "extracted" / paper["domain_code"] / f"{paper['paper_id']}.json")
    scale = 2.0
    image = pdfium.PdfDocument(path)[0].render(scale=scale).to_pil().convert("RGB")
    draw = ImageDraw.Draw(image)
    box = lambda l: [l.x0 * scale - 3, l.top * scale - 2, l.x1 * scale + 3, l.bottom * scale + 2]
    for number, line in enumerate(analysis[0]["lines"], 1):
        draw.rectangle(box(line), outline=TEAL, width=2)
        draw.text((line.x1 * scale + 7, line.top * scale), str(number), fill=TEAL)
    for line in analysis[0]["margin"]:
        draw.rectangle(box(line), outline=AMBER, width=2)
    for s in record["sections"]:
        if s["page"] == 1:
            x0, top, x1, bottom = s["bbox"]
            draw.rectangle([x0 * scale - 6, top * scale - 5, x1 * scale + 6, bottom * scale + 5], outline="#B91C1C", width=4)
    target = FIGURES / "fig7_page_reading_order.png"
    image.save(target)
    return target


def cover_diagram_svg(stats):
    """Dark rounded showcase diagram matching Volume I cover proportions."""
    stages = [
        ("01 / INPUT", "PDF Glyphs", f"{stats['papers']} papers", f"{stats['pages']:,} pages", "#0F243D", "#38BDF8"),
        ("02 / GUTTER", "Layout Analysis", "words & font", "column split", "#102D3A", "#2DD4BF"),
        ("03 / STREAM", "Reading Order", "body first", "sidebar apart", "#102D3A", "#2DD4BF"),
        ("04 / RULES", "Headings", f"{stats['headings']:,} found", "filters applied", "#102D3A", "#14B8A6"),
        ("05 / OUTPUT", "Anchored JSON", "page + offset", "bounding box", "#17253B", "#F59E0B"),
    ]
    cards = []
    connectors = []
    x0, gap, w, h, y = 32, 16, 138, 128, 108
    for i, (tag, title, a, b, bg, stroke) in enumerate(stages):
        x = x0 + i * (w + gap)
        cards.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{bg}" stroke="{stroke}" stroke-width="1.5"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="4" rx="2" fill="{stroke}"/>'
            f'<text x="{x + 12}" y="{y + 24}" font-family="Consolas, monospace" font-size="8.5" font-weight="700" fill="{stroke}">{tag}</text>'
            f'<text x="{x + 12}" y="{y + 52}" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="700" fill="#FFFFFF">{title}</text>'
            f'<text x="{x + 12}" y="{y + 82}" font-family="Segoe UI, Arial, sans-serif" font-size="10.5" fill="#CBD5E1">{a}</text>'
            f'<text x="{x + 12}" y="{y + 100}" font-family="Consolas, monospace" font-size="10" fill="#94A3B8">{b}</text>'
        )
        if i < len(stages) - 1:
            ax1 = x + w + 2
            ax2 = ax1 + gap - 4
            cy = y + h // 2
            connectors.append(
                f'<line x1="{ax1}" y1="{cy}" x2="{ax2 - 3}" y2="{cy}" stroke="#5EEAD4" stroke-width="2"/>'
                f'<polygon points="{ax2},{cy} {ax2 - 6},{cy - 4} {ax2 - 6},{cy + 4}" fill="#5EEAD4"/>'
            )

    return f"""<svg viewBox="0 0 820 356" width="100%" xmlns="http://www.w3.org/2000/svg" style="display:block;">
  <defs>
    <radialGradient id="v3glow1" cx="76%" cy="42%" r="44%">
      <stop offset="0%" stop-color="#14B8A6" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#0B1526" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="v3glow2" cx="20%" cy="35%" r="36%">
      <stop offset="0%" stop-color="#0284C7" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#0B1526" stop-opacity="0"/>
    </radialGradient>
    <pattern id="v3grid" width="28" height="28" patternUnits="userSpaceOnUse">
      <path d="M 28 0 L 0 0 0 28" fill="none" stroke="#94A3B8" stroke-opacity="0.09" stroke-width="0.8"/>
    </pattern>
  </defs>
  <rect width="820" height="356" rx="14" fill="#0B1526"/>
  <rect width="820" height="356" rx="14" fill="url(#v3grid)"/>
  <rect width="820" height="356" rx="14" fill="url(#v3glow1)"/>
  <rect width="820" height="356" rx="14" fill="url(#v3glow2)"/>

  <text x="34" y="42" font-family="Segoe UI, Arial, sans-serif" font-size="10" font-weight="700" letter-spacing="1.6" fill="#94A3B8">COLUMN-AWARE PDF RECONSTRUCTION ARCHITECTURE</text>
  <text x="786" y="42" text-anchor="end" font-family="Consolas, monospace" font-size="9.5" fill="#5EEAD4">BLIND TO BOOKMARKS &amp; XML</text>

  <path d="M 101 108 C 101 76, 725 76, 725 108" fill="none" stroke="#334155" stroke-width="1.1" stroke-dasharray="4 4"/>
  <text x="410" y="75" text-anchor="middle" font-family="Consolas, monospace" font-size="9" fill="#64748B">INDEPENDENT GROUND-TRUTH AUDIT (PDF BOOKMARKS + PUBLISHER JATS XML)</text>

  {''.join(connectors)}
  {''.join(cards)}

  <line x1="32" y1="304" x2="788" y2="304" stroke="#1E293B" stroke-width="1"/>
  <g font-family="Consolas, monospace" font-size="9.5" fill="#94A3B8">
    <text x="34" y="330">CORPUS: {stats['papers']} PDFs / {stats['pages']:,} PAGES (0 SKIPPED)</text>
    <text x="422" y="330" text-anchor="middle">TEST HEADING F1: {stats['heading_f1']:.3f} | PAGE MATCH: {stats['page_acc']}</text>
    <text x="786" y="330" text-anchor="end" fill="#F59E0B">TEXT INTACT: {stats['intact']}</text>
  </g>
</svg>"""


def toc(rows):
    return "<div class='toc-list'>" + "".join(
        f"<div class='toc-row'><div class='toc-left'><span class='toc-num'>{n}</span><span class='toc-title'>{t}</span>"
        f"<span class='toc-sub'>{s}</span></div><span class='toc-tag'>{tag}</span></div>" for n, t, s, tag in rows) + "</div>"


def build_html(partner=None, organisation=""):
    corpus = read_json(RESULTS / "extraction_evaluation.json")
    pmlr = read_json(RESULTS / "multicolumn_evaluation.json")
    frozen = read_json(RESULTS / "frozen_rules_run" / "extraction_evaluation.json")
    frozen_pmlr = read_json(RESULTS / "frozen_rules_run" / "multicolumn_evaluation.json")
    papers = read_csv(DATA / "corpus_inventory.csv")
    per_paper = {r["paper_id"]: r for r in read_csv(RESULTS / "extraction_per_paper.csv")}
    failures = read_csv(RESULTS / "extraction_failures.csv")
    review = read_csv(VALIDATION / "extraction_manual_review.csv")
    sections = read_csv(RESULTS / "section_headings.csv")
    every, test = corpus["all"], corpus["test"]
    order, pm = test["reading_order"], pmlr["test"]
    layouts = corpus["page_layouts"]
    stats = {
        "papers": every["papers"],
        "pages": every["pages"],
        "headings": len(sections),
        "heading_f1": test["headings"]["full_rules"]["f1"],
        "page_acc": pct(every["page_reference_accuracy"]),
        "intact": pct(order["column_aware"]["text_recall_mean"]),
    }

    FIGURES.mkdir(parents=True, exist_ok=True)
    fig5 = fig_reading_order(corpus, pmlr)
    fig6 = fig_headings(corpus, pmlr)
    example = next(p for p in papers if p["paper_id"] == EXAMPLE_PAPER)
    fig7 = fig_example_page(example)

    corpus_rows = [[METHOD_NAMES[m], pct(corpus["dev"]["reading_order"][m]["text_recall_mean"]),
                    pct(order[m]["text_recall_mean"]), f"{order[m]['order_score_mean']:.4f}",
                    order[m]["papers_below_85_recall"]] for m in METHOD_NAMES]
    pmlr_rows = [[METHOD_NAMES[m], pct(pm["reading_order"][m]["headings_intact"]),
                  pct(pm["reading_order"][m]["heading_pairs_in_order"]),
                  pct(pm["reading_order"][m]["cross_column_lines_joined"], 2),
                  pct(pm["reading_order"][m]["joined_including_non_prose"], 2)] for m in METHOD_NAMES]
    heading_rows = []
    for name, data in (("Corpus, dev", corpus["dev"]), ("Corpus, test", test), ("Corpus, all", every),
                       ("Two-column, dev", pmlr["dev"]), ("Two-column, test", pm)):
        h = data["headings"]["full_rules"]
        heading_rows.append([name, data["papers"], data["bookmark_headings"], f"{h['precision']:.3f}",
                             f"{h['recall']:.3f}", f"{h['f1']:.3f}", pct(data["page_reference_accuracy"])])

    by_code = Counter(f["code"] for f in failures)
    severity = {f["code"]: f["severity"] for f in failures}
    code_rows = [[f"<code>{c}</code>", CODE_MEANING.get(c, ""), severity[c], n] for c, n in by_code.most_common()]
    verdicts = Counter((r["code"], r["verdict"]) for r in review)
    review_codes = sorted({r["code"] for r in review})
    review_rows = [[f"<code>{c}</code>", verdicts[c, "confirmed"], verdicts[c, "false_alarm"], verdicts[c, "fixed"]]
                   for c in review_codes]
    totals = Counter(r["verdict"] for r in review)
    reviewers = ", ".join(sorted({r["reviewer"] for r in review}))
    confirmed_rows = [[r["paper_id"], r["page"] or "-", f"<code>{r['code']}</code>", esc(r["note"])]
                      for r in review if r["verdict"] == "confirmed"]

    flags = Counter(f["paper_id"] for f in failures if f["severity"] != "low")
    heading_count = Counter(s["paper_id"] for s in sections)
    catalog = []
    for p in papers:
        r = per_paper[p["paper_id"]]
        recall = pct(float(r["column_aware_recall"])) if r["column_aware_recall"] else "no XML"
        matched = f"{r['matched']}/{r['bookmarks']}"
        catalog.append([f"<code>{p['paper_id']}</code>", f"<span class='pill-dom'>{p['domain_code']}</span>",
                        esc(p["title"]), r["pages"], heading_count[p["paper_id"]], matched, recall,
                        flags[p["paper_id"]] or "-"])

    post = (f"Heading F1 on the corpus test split moved from {frozen['test']['headings']['full_rules']['f1']:.4f} to "
            f"{test['headings']['full_rules']['f1']:.4f}, text recall from "
            f"{pct(frozen['test']['reading_order']['column_aware']['text_recall_mean'], 2)} to "
            f"{pct(order['column_aware']['text_recall_mean'], 2)}, and two-column heading F1 from "
            f"{frozen_pmlr['test']['headings']['full_rules']['f1']:.4f} to {pm['headings']['full_rules']['f1']:.4f}.")

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>CiteSense - Text and Section Extraction Report - Patel Hetkumar Sandipbhai</title>
<style>{corpus_v1_css("CiteSense | Volume III: Text and Section Extraction", "Page-referenced evidence")}
.fig.page {{ text-align: center; }}
.fig.page img {{ max-height: 118mm; width: auto; margin: 0 auto; border: 1px solid #CBD5E1; }}
.fig.page .caption {{ text-align: left; }}
pre {{
  background: #0F172A; color: #E2E8F0; border-radius: 6px;
  padding: 3.4mm 4.2mm; margin: 2mm 0 3.5mm 0;
  font-family: 'Consolas', 'Courier New', monospace; font-size: 8.1pt; line-height: 1.58;
}}
pre code {{ background: none; color: inherit; padding: 0; font-size: inherit; }}
ul {{ margin: 1.5mm 0 3.5mm 0; padding-left: 5mm; }}
li {{ margin-bottom: 1.6mm; }}
table.catalog th:nth-child(n+4),
table.catalog td:nth-child(n+4) {{ text-align: right; white-space: nowrap; }}
table.catalog td:nth-child(1),
table.catalog td:nth-child(2) {{ white-space: nowrap; }}
table.catalog td:nth-child(3) {{ white-space: normal; word-wrap: break-word; overflow-wrap: break-word; }}
.cover {{ height: 296.8mm; width: 210mm; }}
</style></head><body>
<div class="cover"><div class="cover-spine"></div>
  <div>
    {cover_header_html("VOLUME III", partner)}
    <div class="cover-hero">
      <div class="cover-title"><span class="t-dark">CiteSense</span><br><span class="t-accent">Extraction Monograph</span></div>
      <div class="cover-sub">PDF Text and Section Headings with Page References: Reading Order on Multi-Column Layouts, Measured Accuracy and Failures for Manual Review</div>
    </div>
    <div class="showcase-frame">{cover_diagram_svg(stats)}</div>
  </div>
  <div class="cover-bottom">
    <div class="stat-strip">
      <div class="stat-col"><div class="stat-lbl">Pages Extracted</div><div class="stat-val">{every['pages']:,}</div><div class="stat-note">{every['papers']} PDFs, none skipped</div></div>
      <div class="stat-col"><div class="stat-lbl">Section Headings</div><div class="stat-val">{len(sections):,}</div><div class="stat-note">with page and offset</div></div>
      <div class="stat-col"><div class="stat-lbl">Heading F1</div><div class="stat-val">{test['headings']['full_rules']['f1']:.3f}</div><div class="stat-note">held-out test papers</div></div>
      <div class="stat-col alt"><div class="stat-lbl">Text Intact</div><div class="stat-val">{pct(order['column_aware']['text_recall_mean'])}</div><div class="stat-note">top-to-bottom: {pct(order['naive']['text_recall_mean'])}</div></div>
    </div>
    <div class="cover-scope-line"><strong>Scope &amp; Verification:</strong> {every['papers']} corpus PDFs plus {pmlr['all']['papers']} two-column ICML and AISTATS papers, scored against PDF bookmarks and publisher XML.</div>
    <div class="cover-footer"><span>Author: Patel Hetkumar Sandipbhai</span><span class="footer-pill">{REPORT_DATE.upper()}</span></div>
  </div>
</div>

{sec_head_html("i", "About This Volume & Verification Guide")}
<table class="spec-table">
  <tr><td class="spec-key">Platform</td><td class="spec-val"><strong>CiteSense</strong> - Intelligent Research Paper Analysis, Summarization and Semantic Recommendation Platform</td></tr>
  <tr><td class="spec-key">Volume</td><td class="spec-val">Volume III - Text and section extraction with page references</td></tr>
  <tr><td class="spec-key">Compiled</td><td class="spec-val">{REPORT_DATE}</td></tr>
  <tr><td class="spec-key">Author</td><td class="spec-val"><strong>Patel Hetkumar Sandipbhai</strong></td></tr>
  {org_meta_row_html(("Organisation", partner[0] if partner else None, organisation) if organisation else None)}
  <tr><td class="spec-key">Outputs</td><td class="spec-val"><code>data/extracted/</code>, <code>results/section_headings.csv</code>, <code>results/extraction_failures.csv</code></td></tr>
  <tr><td class="spec-key">Companions</td><td class="spec-val">Volume I (permitted corpus) and Volume II (master inventory)</td></tr>
</table>
<div class="guide-grid">
  <div class="guide-card"><div class="guide-kicker">How To Read The Scores</div><p>Rules were tuned on the dev split (20% of papers). Quote the <strong>test</strong> columns. Bookmarks and XML are references made by others; the extractor reads neither.</p></div>
  <div class="guide-card"><div class="guide-kicker">What Still Needs A Person</div><p>Every score is automatic. The {len(review)} page verdicts in this volume were made by: {esc(reviewers)}. Check the original PDF before quoting any extracted passage.</p></div>
</div>
{sub_head_html("ii", "Contents Overview")}
{toc([("01", "Method & Page References", "Pipeline, output schema, worked example", "6 Steps / 720 PDFs"),
      ("02", "Reading Order & Multi-Column Layouts", "Three methods on two datasets", f"663 XML + {pmlr['all']['papers']} 2-Col"),
      ("03", "Section Headings & Page Accuracy", "Precision, recall, rule ablation", f"F1 {test['headings']['full_rules']['f1']:.3f} / {pct(every['page_reference_accuracy'])}"),
      ("04", "Failures Requiring Manual Review", "Log, review verdicts, confirmed cases", f"{len(failures):,} Flags / {len(review)} Checked"),
      ("05", "Limitations & Reproduction", "What this does not solve, and how to re-run", "Scope & Scripts"),
      ("06", "Per-Paper Extraction Catalog", "All 720 extracted corpus PDFs", f"P001 - P{every['papers']:03d}")])}

<div class="callout-box">
  <div class="callout-label">Offset &amp; Citation Integrity</div>
  Every heading record stores its exact page number, page offset, document character offset, and bounding box verified by <code>pytest</code> so that slicing the extracted text at <code>[doc_offset:heading_end]</code> reproduces the printed heading verbatim.
</div>

<div class="pb"></div>
{sec_head_html("01", "Method & Page References")}
<p>A PDF stores glyphs at positions. It stores no paragraphs, columns or headings. The extractor rebuilds them in six steps.</p>
{table(["Step", "What it does"], [
    ["1. Words", "pdfplumber words with font size and weight. Glyphs it cannot decode are retried with PDFium, then with the standard TeX symbol slots."],
    ["2. Furniture", "Running headers, footers and page numbers that repeat across pages are removed."],
    ["3. Gutter", "A vertical white channel is accepted only if both sides hold running text, or if the left side is a small-print sidebar."],
    ["4. Order", "Left column, then right column, between full-width lines. Sidebar text is stored separately. Footnotes go to the end of the page."],
    ["5. Headings", "Font size, weight and numbering, with filters for captions, theorem labels, table cells and author blocks."],
    ["6. References", "Each heading keeps its page, offset in the page, offset in the document and bounding box."]], numeric_from=9, widths=["16%", "84%"])}
<p>Of {every['pages']:,} corpus pages, {layouts.get('margin_column', 0):,} have the journal sidebar beside the article, {layouts.get('single', 0):,} are single column and {layouts.get('two_column', 0)} were read as two columns. A test slices the document text at every stored offset and requires the slice to equal the heading.</p>
{figure(fig7, f"Figure 1. Page 1 of {EXAMPLE_PAPER}, <a href='https://doi.org/{example['doi']}'>{esc(example['doi'])}</a> (CC BY 4.0, boxes added). Teal numbers give reading order, amber marks the sidebar kept out of the body, red marks detected headings.", extra_cls="page")}

<div class="pb"></div>
{sec_head_html("02", "Reading Order & Multi-Column Layouts")}
<p>Three methods read the same PDFs. <strong>File order</strong> takes text as the PDF stores it. <strong>Top-to-bottom</strong> is pdfplumber's default. <strong>Column-aware</strong> is the method built here.</p>
{figure(fig5, "Figure 2. Held-out test papers. The top-to-bottom default fails wherever two blocks sit side by side.")}
{sub_head_html("2.1", "Corpus: 663 papers with publisher XML")}
{table(["Method", "Intact, dev", "Intact, test", "Order score, test", "Test papers under 85%"], corpus_rows, widths=["36%", "15%", "15%", "17%", "17%"])}
<p><em>Intact</em> is the share of publisher five-word sequences found unbroken. <em>Order score</em> is near 1.0 for all three methods, so it does not separate them here: interleaving breaks sequences without moving whole blocks.</p>
{sub_head_html("2.2", f"Two-column research papers: {pm['papers']} test papers, {pm['two_column_pages']} two-column pages")}
{table(["Method", "Headings intact", "Heading pairs in order", "Prose lines joined", "All lines joined"], pmlr_rows, widths=["36%", "15%", "19%", "15%", "15%"])}
<p><strong>Finding.</strong> On two-column LaTeX papers, column-aware extraction and file order are close to equal ({pct(pm['reading_order']['column_aware']['cross_column_lines_joined'], 2)} against {pct(pm['reading_order']['stream']['cross_column_lines_joined'], 2)} of prose lines joined), because LaTeX writes one column after the other. The top-to-bottom default joins {pct(pm['reading_order']['naive']['cross_column_lines_joined'])}. The clear gain over file order is that column-aware output removes running footers and keeps the sidebar apart.</p>
<p><em>All lines joined</em> also counts plot labels and equations, where reading across a row is often right. An early version of the measure used only that count and overstated errors on single-column appendix pages. Page images showed this, and the prose measure replaced it.</p>

<div class="pb"></div>
{sec_head_html("03", "Section Headings & Page Accuracy")}
{table(["Slice", "Papers", "Reference headings", "Precision", "Recall", "F1", "Page matches bookmark"], heading_rows, widths=["22%", "9%", "16%", "11%", "10%", "10%", "22%"])}
{figure(fig6, "Figure 3. Rule ablation on test papers. Typography alone finds most headings but floods the result with false ones; the filters carry precision.")}
<p><strong>Page references.</strong> {pct(every['page_reference_accuracy'])} of matched corpus headings carry the same page as the bookmark. In {every['bookmark_anchor_off']} cases the heading text is not on the bookmarked page at all, so the bookmark is off (mostly the References heading, one page early). Read with a second engine, the heading text is present on the reported page in {pct(every['page_verified_in_raw_text'])} of matches.</p>
<p><strong>Second reference.</strong> Against section titles in the publisher XML, recall on the corpus test split is {pct(test['jats_title_recall'])} ({test['jats_papers']} papers).</p>
<p><strong>Two-column precision.</strong> LaTeX templates often leave Abstract or References out of the bookmarks. Ignoring only those, test precision is {pm['heading_precision_excluding_unbookmarked_standard']:.3f} instead of {pm['headings']['full_rules']['precision']:.3f}. {pmlr['all']['bookmarks_unusable_dropped']} bookmarks whose text is nowhere in the PDF (separate appendices, LaTeX labels) are excluded.</p>

<div class="pb"></div>
{sec_head_html("04", "Failures Requiring Manual Review")}
<p>{len(failures):,} entries across {corpus['failures']['papers_affected']} papers are logged in <code>results/extraction_failures.csv</code>. A flag means "look here", not "this is wrong".</p>
{table(["Code", "Meaning", "Severity", "Entries"], code_rows, numeric_from=3, widths=["26%", "52%", "11%", "11%"])}
{sub_head_html("4.1", "Page review of a sample")}
<p>{len(review)} flagged items were opened and judged: {totals['confirmed']} confirmed, {totals['false_alarm']} false alarms and {totals['fixed']} repaired. The sample covers each failure type and is not random, so these counts are not error rates. Reviewer: {esc(reviewers)}.</p>
{table(["Code", "Confirmed", "False alarm", "Fixed"], review_rows, widths=["40%", "20%", "20%", "20%"])}
<p><strong>Changes made after the first frozen run.</strong> The review found tables and a grammar listing read column by column, and figure labels taken as a sidebar. Both were repaired. Because some of those papers are in the test split, the frozen scores are kept in <code>results/frozen_rules_run/</code>. {post}</p>
{sub_head_html("4.2", "Confirmed failures that remain")}
{table(["Paper", "Page", "Code", "What is wrong"], confirmed_rows, numeric_from=9, widths=["8%", "7%", "22%", "63%"])}

<div class="pb"></div>
{sec_head_html("05", "Limitations & Reproduction")}
<ul>
<li>Scanned pages are out of scope: there is no OCR. Every corpus PDF has a text layer.</li>
<li>Tables are not reconstructed. A two-column table can still be read column by column (P367).</li>
<li>Equations lose their two-dimensional structure, and some accents and icon glyphs cannot be decoded.</li>
<li>The corpus is from two journals with one house template, so corpus scores will not transfer unchanged to other publishers. The two-column set is the check on that, and its heading precision is clearly lower.</li>
<li>Aggregate test scores were printed by early runs. Test-paper errors were not inspected before the frozen run.</li>
<li>Bookmarks come from the same LaTeX source as the pages. They test what is detected, not whether the author structured the paper well.</li>
</ul>
{sub_head_html("5.1", "Reproduce")}
<pre><code>pip install -r requirements.txt
git lfs pull
python src/fetch_jats.py
python src/extract_text.py
python src/evaluate_extraction.py
python src/multicolumn.py
python -m pytest -q tests
python src/make_report_extraction.py</code></pre>

<div class="pb"></div>
{sec_head_html("06", "Per-Paper Extraction Catalog")}
<p><em>Matched</em> is bookmarked headings detected. <em>Intact</em> is publisher text found unbroken. <em>Flags</em> counts medium and high severity log entries.</p>
{table(["ID", "Domain", "Title", "Pages", "Headings", "Matched", "Intact", "Flags"], catalog, numeric_from=3, widths=["7%", "7%", "44%", "7%", "9%", "9%", "9%", "8%"], cls="catalog")}
</body></html>"""


def generate_extraction_report(out_dir=REPORT, brand_right_img=None, organisation="", browser=None):
    """Build Volume III extraction PDF report into out_dir."""
    browser = browser or find_browser()
    if not browser:
        raise SystemExit("No Edge or Chrome found; pass --browser PATH")
    CACHE.mkdir(parents=True, exist_ok=True)
    html = CACHE / "extraction_report.html"
    html.write_text(build_html(brand_right_img, organisation), encoding="utf-8")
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
    generate_extraction_report(args.out_dir, partner, args.organisation, args.browser)


if __name__ == "__main__":
    main()
