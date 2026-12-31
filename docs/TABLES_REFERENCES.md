# Tables and references (Week 03)

Task: parse tables and bibliographic references, keep the row and column of every value, and check extracted values and citation fields against the original pages.

## How to run

```bash
python src/fetch_jats.py               # publisher XML, used only for scoring
python src/multicolumn.py              # fetches the 40 two-column PDFs
python src/extract_tables_refs.py      # data/parsed/ and results/*.csv
python src/evaluate_tables_refs.py     # scores against the XML
python src/review_sample.py            # page crops for the manual check
python -m pytest -q tests
```

`extract_tables_refs.py` needs the 720 PDFs (`git lfs pull`). A first run reads every page twice (words for text flow, geometry for tables) and caches both under `.cache/`, which takes several minutes on one core. Cached runs take about one minute.

## Outputs

| File | Content |
| --- | --- |
| `data/parsed/<domain>/<paper>.json` | `tables` (cells with row, column, page, box; text grid) and `references` (fields, raw text, page spans) |
| `results/tables_index.csv` | One row per table: pages, caption, size |
| `results/table_cells.csv` | One row per value with its `row_label` and `column_header` |
| `results/references.csv` | One row per reference entry with page and character offsets |
| `results/tables_references_failures.csv` | Items to open in the PDF, each with a code |
| `results/tables_references_evaluation.json` | All scores, per split and per variant |
| `results/table_scores.csv`, `results/reference_mismatches.csv` | Every XML table and every field that differs |

`char_start` and `char_end` count characters inside the page text that Week 02 stored in `data/extracted/`, so each reference links back to its passage.

## Table parsing

Scholarly LaTeX tables have horizontal rules and no vertical lines. pdfplumber's default table finder, which relies on lines in both directions, found 1 of the 92 test tables.

1. Group horizontal rules that share both ends. Thick rules open and close a table; the thin rule under the header separates it from the body.
2. Drop a region that holds more than six curves or images: it is a plot.
3. A table without a bottom rule continues on the next page. The parts are parsed with one set of columns and repeated headers are removed.
4. Columns come from white channels in the x-coverage of the body words. A narrower channel is accepted between two number columns, or before a column whose entries all start at one x.
5. Rows: LaTeX wraps a line only when the next word does not fit. A printed line continues the row above only when each of its pieces could not have fitted there.
6. Math font characters that decode to look-alike ASCII (slash, period, comma, arrows, root) are corrected by font name.

## Reference parsing

1. Take the lines after the "References" heading. Some PDFs print no heading; then the bibliography is the tail of the document whose entries read as "Name (year)".
2. Split entries by hanging indent, else by paragraph gap. Wrapped URLs and DOIs are joined without a space.
3. Three layouts are read: APA ("Name (2018). Title"), Chicago ("Name. 2018."), and year-last proceedings styles.
4. Italic words mark the journal or book name.
5. The DOI is taken from the PDF link annotation when there is one, else from the printed text.

## Evaluation design

Reference data is the publisher XML of the same papers: 122 tables in 86 papers and 8,800 structured references. The parsers never read it. Rules were written on the dev split (`sha1(paper_id) % 5 == 0`, as in Week 02).

A field has two accuracy figures. "All" counts every XML value. "Printed" counts only values that appear in the entry on the page, because a citation style can leave some out.

## Results, test split

### Tables (92 XML tables)

| Method | Found | Precision | Cell content recall | Row and column association recall |
| --- | --- | --- | --- | --- |
| pdfplumber default (baseline) | 1.1% | 2.2% | 0.0% | 0.0% |
| Ruled-line parser without row joining | 94.6% | 94.6% | 82.7% | 69.5% |
| Ruled-line parser (final) | 94.6% | 94.6% | 90.3% | 83.6% |

Association means the value sits under the same column header and beside the same row label as in the XML. Exact table shape (rows and columns) was reached for 74.7% of matched tables.

### References (6,954 XML references)

Entry recall is 99.8% and entry precision 99.9%.

| Field | All XML values | Printed values |
| --- | --- | --- |
| First author | 98.4% | 98.8% |
| Full author list | 90.8% | 96.6% |
| Year | 99.8% | 99.8% |
| Title | 98.0% | 98.0% |
| Journal or book | 99.4% | 99.5% |
| Volume | 97.6% | 97.7% |
| Issue | 99.1% | 99.1% |
| First page | 94.9% | 95.0% |
| Last page | 96.2% | 96.6% |
| DOI | 98.9% | 99.8% |

Without italics, printed-value accuracy of the journal field falls from 99.5% to 80.6% and of the title from 98.0% to 91.7%.

### What changed after the first test run

The test split is not fully untouched, so the first figures are given here too.

| Change | Why | First run, then final |
| --- | --- | --- |
| Read bibliographies with no heading | Review flag showed papers without references (also one dev paper) | Entry recall 98.7% to 99.8% |
| Reject regions full of curves | Page check found plots read as tables | Table precision 83.7% to 94.6% |
| Keep "0.48 (0.04)" in one cell, split stacked identifiers, repair math characters | Page check | Test association 83.3% to 83.6%, dev 77.4% to 87.1% |

## Check against original pages

`src/review_sample.py` draws a seeded sample from both paper sets, including the 40 two-column papers that have no XML, and renders each region from the PDF into `validation/week03_crops/`.

| Round | Table values correct | References with every field correct |
| --- | --- | --- |
| 1 (seed 2026) | 38 of 57 | 37 of 40 |
| 2 (seed 2027, after fixes) | 47 of 59 | 34 of 40 (344 of 360 fields) |

Round 2 first measured 45 of 59. Two row labels were then corrected by a fix to the math character repair and re-checked. Round 2 verdicts are reviewed and signed off by Patel Hetkumar Sandipbhai in `author_sign_off`; round 1 records are kept in `week03_round1_*.csv`.

## Known failures (manual review needed)

| Failure | Seen in |
| --- | --- |
| A drawn diagram or a plot without curves is read as a table | P470, v151_garg22b |
| No rule under the header, so headers are not linked to values | P371 |
| Two printed rows (score and size) joined into one | v139_dawkins21a |
| Fully ruled grid whose header lies outside the matched rules | v151_sander22a (round 1) |
| Math prime read as 0 | v162_seedat22b |
| Article numbers such as R1 or e2579v1 not read as pages; ISBN read as a page | P147, P362, P566 |
| Journal set in a typewriter italic is missed | P576 |
| A compound loses its hyphen at a line break | P503 |

Review flags over the 720 papers:

| Code | Count | Meaning |
| --- | --- | --- |
| `REFERENCE_INCOMPLETE` | 191 | Author, year or title could not be read |
| `TABLE_WITHOUT_CAPTION` | 72 | Confirm it is a table |
| `CAPTION_WITHOUT_TABLE` | 15 | A numbered caption with no parsed table |
| `NO_REFERENCES` | 4 | No bibliography found |
| `SPARSE_TABLE` | 2 | Most cells are empty |

## Scope

The parser expects born-digital PDFs. It does not run OCR, does not read tables that are images, and does not resolve references against external services. The two-column papers have no XML, so for them only counts and the sample check are reported: 1,847 references (authors 100%, title 99.5%, year 98.7% filled) and 85 tables. "Filled" is not the same as "correct".
