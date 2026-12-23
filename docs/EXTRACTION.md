# Text and Section Extraction

Turns each collected PDF into page text and section headings that can be traced back to the original page.

## Run

```bash
pip install -r requirements.txt
git lfs pull
python src/fetch_jats.py
python src/extract_text.py
python src/evaluate_extraction.py
python src/multicolumn.py
python -m pytest -q tests
```

The first run parses every page and takes several minutes on one core. Parsed words are cached in `.cache/words/`. Delete that folder after changing `read_words()`.

## Pipeline

1. **Words** (`pdf_layout.read_words`): pdfplumber words with size and weight. `(cid:N)` glyphs are retried with PDFium, then with TeX symbol slots. Long dashes become `-` and ligatures are expanded.
2. **Furniture**: repeated headers, footers and page numbers are removed.
3. **Gutter**: a white channel is accepted when both sides hold running text, or when the left side is a narrow small-print sidebar. A document with a proven two-column layout applies its gutter to equation-heavy pages.
4. **Order**: left then right, between full-width lines. Sidebar text goes to `margin_text`. Footnotes move to the end of the page.
5. **Headings** (`headings.detect_headings`): size, weight and numbering, with filters for captions, theorem labels, table cells and author blocks. Bookmarks and XML are never read here.

## Output: `data/extracted/<domain>/<paper_id>.json`

| Field | Meaning |
| :--- | :--- |
| `pages[].text` | Body text of the page in reading order |
| `pages[].margin_text` | Sidebar text, outside the document offsets |
| `pages[].layout` | `single`, `margin_column` or `two_column` |
| `pages[].char_start`, `char_end` | Position of the page in the document string |
| `sections[].page`, `page_offset` | Page number (from 1) and offset inside that page |
| `sections[].doc_offset`, `heading_end`, `section_end` | Offsets in the document string |
| `sections[].bbox` | `x0, top, x1, bottom` in PDF points from the top left |

The document string is `page_separator.join(page["text"] for page in pages)`; `extract_text.document_text()` builds it.

```python
import json
from extract_text import document_text      # run from src/
record = json.load(open("data/extracted/D01/P001.json", encoding="utf-8"))
section = record["sections"][0]
print(section["page"], document_text(record)[section["doc_offset"]:section["section_end"]][:300])
```

## Evaluation

- **Split**: `sha1(paper_id) % 5 == 0` is dev. Rules were tuned on dev only.
- **Headings**: one-to-one fuzzy match (90+) against PDF bookmarks. Bookmarks whose text is nowhere in the PDF are dropped and counted.
- **Reading order**: share of publisher five-word sequences found intact, and longest-increasing-subsequence order of unique anchors.
- **Two-column**: bookmarked headings intact and in order, and side-by-side prose lines wrongly joined. Line pairs are found from the page centre, not from our detector.
- `results/frozen_rules_run/` holds scores from before the changes made after manual review.

## Failure codes (`results/extraction_failures.csv`)

| Code | Check |
| :--- | :--- |
| `TEXT_LOSS`, `ORDER_DRIFT` | Compare the paper with its publisher XML |
| `ENCODING` | A glyph is missing from the text |
| `HEADING_MISSED`, `HEADING_EXTRA`, `HEADING_WRONG_PAGE` | Compare sections with the page |
| `BOOKMARK_ANCHOR_OFF`, `BOOKMARK_UNUSABLE` | The reference itself is wrong |
| `TABLE_REGION`, `COLUMN_UNCERTAIN` | Check row and cell order |
| `LOW_TEXT_PAGE`, `ROTATED_TEXT` | Usually figures |
| `METHOD_DISAGREEMENT` | No XML for this paper and two methods differ |
| `COLUMNS_MERGED` | Two-column lines were joined (two-column set only) |

## Recording a manual review

Open the PDF at the listed page, then add or edit a row in `validation/extraction_manual_review.csv` with `verdict` = `confirmed`, `false_alarm` or `fixed`, your name in `reviewer` and a short note. Re-run `evaluate_extraction.py`; the verdicts are carried into the failure log.

## Known limits

No OCR, no table reconstruction, no equation structure. A two-column table or aligned code block can still be read column by column. Corpus papers share one journal template, so expect lower accuracy on other publishers.

## Data sources and licences

- Corpus PDFs and XML: Open Journals (JOSS, JOSE), CC BY 4.0.
- Two-column set: PMLR volumes 139, 151 and 162, CC BY 4.0 under the PMLR publication agreement. PDFs are not committed; `benchmark/multicolumn/multicolumn_manifest.csv` pins commit and SHA-256.
