<div align="center">

<a href="https://github.com/Starshadow0707/CiteSense#gh-dark-mode-only"><img src="assets/logos/citesense-logo-dark.png#gh-dark-mode-only" alt="CiteSense - Intelligent Research Paper Platform" width="480" /></a>
<a href="https://github.com/Starshadow0707/CiteSense#gh-light-mode-only"><img src="assets/logos/citesense-logo-light.png#gh-light-mode-only" alt="CiteSense - Intelligent Research Paper Platform" width="480" /></a>

<a href="https://github.com/Starshadow0707/CiteSense">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=500&size=18&duration=2800&pause=1100&color=0EA5C6&center=true&vCenter=true&width=860&height=44&lines=720+CC+BY+4.0+scholarly+PDFs+across+12+research+domains;5%2C696+deduplicated+records%3A+JOSS%2C+JOSE%2C+SciREX+%26+arXiv;3%2C009+pages+%7C+4%2C517+headings+with+page+offsets+%28F1+0.990%29;9%2C349+references+%26+145+tables+parsed+with+page+links+%7C+48+pytest+checks" alt="720 CC BY 4.0 scholarly PDFs across 12 research domains. 5,696 deduplicated records: JOSS, JOSE, SciREX and arXiv. 3,009 pages and 4,517 headings with page offsets (F1 0.990). 9,349 references and 145 tables parsed with page links, 48 pytest checks." />
</a>

</div>

# CiteSense - Intelligent Research Paper Analysis, Summarization and Semantic Recommendation Platform

**App Name:** CiteSense | **Author:** Patel Hetkumar Sandipbhai | **Organization:** BrainyBeam Info-Tech Pvt. Ltd.

An end-to-end research intelligence data foundation that collects legally permitted scholarly PDFs, normalizes multi-source metadata into a unified inventory, classifies records across 12 research domains, detects duplicates across metadata pools and full-text PDFs, establishes validated extraction benchmarks and header baselines, and extracts page-referenced full text and section headings with multi-column reading-order evaluation and failure logging, then parses tables (with the row and column of every value) and bibliographic references, scored against publisher XML and checked against page images.

**Reports:**
- **[Permitted Full-Text PDF Corpus Report (720 Papers)](report/Corpus_Report_720_Patel_Hetkumar.pdf)** - Complete analytics, figures, database links, benchmarks, and the full 720-paper catalog with clickable DOI and PDF source links.
- **[Unified Master Inventory Report (5,696 Records)](report/Master_Inventory_Report_5696_Patel_Hetkumar.pdf)** - Complete 5,696-record multi-source inventory catalog across JOSS, JOSE, SciREX, and arXiv with all 720 collected CC BY 4.0 PDFs highlighted.
- **[Text & Section Extraction Report (720 Papers)](report/Extraction_Report_720_Patel_Hetkumar.pdf)** - Column-aware layout analysis, reading-order evaluation against publisher XML and PMLR two-column papers, heading ablation, failure log, manual review verdicts, and the full `P001`-`P720` extraction catalog.
- **[Table & Reference Parsing Report (720 Papers)](report/Tables_References_Report_720_Patel_Hetkumar.pdf)** - Table and bibliography parsing, scores against publisher XML with baselines, two rounds of page checks, known failures, and the `P001`-`P720` parsing catalog.

> **Interactive Full-Paper Showcase (Weeks 01 -> 02 -> 03):** Open **[`notebooks/week03_tables_and_references.ipynb` (Section 8)](notebooks/week03_tables_and_references.ipynb#8-complete-paper-showcase-weeks-01---02---03-end-to-end)** to see a complete live extraction on **`P668`** (*evolved*, 6 pages) - horizontal gallery of all PDF pages, full un-truncated section-by-section text with separated sidebar notes, formatted HTML tables (including multi-page `Table 2` with preserved row/column associations), and all 14 references with clickable DOI/URL links. Change only `PAPER_ID` (`'P001'`-`'P720'`) to inspect any paper in the corpus.

> **Note on Git LFS large files:** The 720 corpus PDFs (`~301 MB`), the PDF reports, and the SciREX archive are stored via Git LFS (`.gitattributes`). GitHub's "Download ZIP" button and plain `git clone` without Git LFS download `131`-byte pointer files instead of actual binaries (causing checksum checks to fail). Run `git lfs install` before cloning and `git lfs pull` after cloning (see Section 9), or click **Download** on individual files on GitHub. Every PDF's SHA-256 checksum is recorded in [`data/corpus_inventory.csv`](data/corpus_inventory.csv).

---

## 1. Results & Verification Summary

| Component | Verified Output | Primary Artifact |
|---|---|---|
| **Unified Multi-Source Inventory** | `5,696` unique records (`3,833` JOSS, `98` JOSE, `438` SciREX, `1,277` `arXiv-cited`, `50` `arXiv-listing`) | [`data/paper_inventory.csv`](data/paper_inventory.csv) |
| **Open Journals Pool** | `3,931` CC BY 4.0 records (`3,833` JOSS + `98` JOSE) from pinned Git snapshots | [`data/pool_metadata.csv`](data/pool_metadata.csv) |
| **Permitted PDF Corpus** | `720` CC BY 4.0 PDFs (`622` JOSS + `98` JOSE; `3,009` pages; `300.9 MB`); page-1 licence & DOI confirmed `720/720` | [`data/corpus_inventory.csv`](data/corpus_inventory.csv) |
| **Research Domain Taxonomy** | `12` domains (`D01`-`D12`, `60` PDFs each) + `D99` fallback (`181` metadata-only records) | [`config/domains.json`](config/domains.json) |
| **Human Domain Audit** | `300` reviewed papers across 3 rounds: `212/300` (`70.7%`) primary match, `233/300` (`77.7%`) top-2 match | [`results/domain_validation.json`](results/domain_validation.json) |
| **Cross-Source Deduplication** | `20` arXiv duplicates removed; `5` JOSS version pairs (`10` records) linked; `0` duplicates in `720` PDFs | [`results/duplicate_summary.json`](results/duplicate_summary.json) |
| **Manually Annotated Extraction Benchmark (SciREX)** | `438` full papers (`156,931` mentions); `1` train/test leak excluded; `2` `<1500`-word docs flagged; floor `Macro F1 = 0.4704` | [`results/benchmark_report.json`](results/benchmark_report.json) |
| **PDF Header & Section Baseline** | `100.0%` DOI, `100.0%` year, `99.58%` embedded title, `97.78%` exact / `98.47%` fuzzy-95 layout title, `99.95%` author surname recall, `98.61%` References | [`results/header_extraction_summary.json`](results/header_extraction_summary.json) |
| **JOSS Metadata Reference Subset** | `115/115` publisher-metadata reference papers (`100.0%` DOI, `100.0%` year, `98.26%` exact / `99.13%` fuzzy-95 layout title, `100.0%` author recall) | [`results/joss_gold_baseline_summary.json`](results/joss_gold_baseline_summary.json) |
| **Text & Section Extraction** | `3,009` pages, `4,517` headings with page offsets & bboxes; test heading F1 `0.990` (`0.991` all); `97.6%` publisher text intact; `500` logged audit entries (`157` bookmark offsets, `151` table pages, `56` reviewed verdicts) | [`docs/EXTRACTION.md`](docs/EXTRACTION.md), [`results/extraction_evaluation.json`](results/extraction_evaluation.json), [`results/extraction_failures.csv`](results/extraction_failures.csv) |
| **Multi-Column Layout Evaluation (PMLR)** | `40` two-column papers (`818` pages, `467` two-column); test split (`31`): `98.4%` headings intact, `0.36%` prose lines joined (vs `26.51%` naive), heading F1 `0.832` | [`benchmark/multicolumn/multicolumn_manifest.csv`](benchmark/multicolumn/multicolumn_manifest.csv), [`results/multicolumn_evaluation.json`](results/multicolumn_evaluation.json) |
| **Table Parsing** | `145` tables in `94` papers (`3,447` values with row label and column header); test split: detection `94.6%` (precision `94.6%`), row and column association `83.6%` (pdfplumber default: `0.0%`) | [`docs/TABLES_REFERENCES.md`](docs/TABLES_REFERENCES.md), [`results/table_cells.csv`](results/table_cells.csv) |
| **Reference Parsing** | `9,349` entries from `716` papers with page and character offsets; test split: entry recall `99.8%`, title `98.0%`, journal `99.5%`, first page `95.6%`, DOI `99.8%` of printed values | [`results/references.csv`](results/references.csv), [`results/tables_references_evaluation.json`](results/tables_references_evaluation.json) |
| **Check Against Original Pages** | Round 2: `47/59` table values and `37/40` references correct after ISBN/article-number fix (`34/40` pre-fix snapshot); signed off by Patel Hetkumar Sandipbhai | [`validation/week03_table_values_review.csv`](validation/week03_table_values_review.csv), [`validation/week03_references_review.csv`](validation/week03_references_review.csv) |
| **Single-PDF Analyzer CLI** | Runs full Weeks 01-03 pipeline on any born-digital PDF (`paper.json`, `text.md`, `sections.csv`, `references.csv`, `tables/*.csv`, `warnings[]`) | [`src/analyze_paper.py`](src/analyze_paper.py) |
| **Automated Test Pipeline** | `48` unit & data-integrity checks across deduplication, taxonomy, SciREX F1 scorer, 720-PDF disk compliance, layout analysis, page offsets, table/reference parsing, `analyze_paper.py` CLI, and `LICENSE` | [`tests/`](tests/) |

---

## 2. Source Databases, Repositories & Access Policy

We enforce a strict separation between **redistributable CC BY 4.0 PDFs** stored on disk and **annotation-only or metadata-only sources**:

| Database / Source | Repository / URL | Pinned Snapshot / Paper | Licence & Redistribution Policy | How It Is Used in This Project |
|---|---|---|---|---|
| **JOSS** (Journal of Open Source Software) | [github.com/openjournals/joss-papers](https://github.com/openjournals/joss-papers) | Commit `71b7e40c0f155ba8c76013f323a6120537c21913` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (Full-text PDF + XML permitted) | Supplies `3,833` pool records, `622` collected PDFs across `D01`-`D12`, Crossref/JATS metadata, and the `115`-paper header metadata reference set. |
| **JOSE** (Journal of Open Source Education) | [github.com/openjournals/jose-papers](https://github.com/openjournals/jose-papers) | Commit `c3ee90c0e91a4fdfe84de52dd53281f028f41eda` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (Full-text PDF + XML permitted) | Supplies all `98` open-access educational and computational courseware papers, all `98` downloaded as PDFs with Crossref/JATS metadata. |
| **SciREX** (Allen Institute for AI) | [github.com/allenai/SciREX/tree/master/scirex_dataset](https://github.com/allenai/SciREX/tree/master/scirex_dataset) | Commit `7daad660fe` / [ACL 2020 Paper](https://doi.org/10.18653/v1/2020.acl-main.670) | [Apache-2.0](benchmark/scirex/LICENSE) (Annotations only; source PDFs not redistributed) | Provides `438` manually verified full-text ML/AI papers (`train`/`dev`/`test`) with `Method`, `Task`, `Metric`, and `Material` entity spans, coreference, and n-ary relations. |
| **arXiv Cited & Listing Pool** | [arxiv.org](https://arxiv.org/) / [arXiv Metadata Docs](https://info.arxiv.org/help/api/index.html) | Bibliographic reference & listing snapshot | CC0 metadata (`Licence to be checked per paper before PDF storage`) | Provides `1,277` `arXiv-cited` and `50` `arXiv-listing` records (`1,327` after removing `20` cross-source duplicates) for citation coverage and deduplication testing; zero unverified arXiv PDFs are stored. |
| **PMLR Two-Column Papers** | [proceedings.mlr.press](https://proceedings.mlr.press/) (ICML 2021, AISTATS 2022, ICML 2022) | Pinned commits & SHA-256 in [`benchmark/multicolumn/multicolumn_manifest.csv`](benchmark/multicolumn/multicolumn_manifest.csv) | CC BY 4.0 (PMLR publication agreement; fetched on demand, not committed) | Supplies `40` two-column ML papers (`14` ICML 2021, `13` AISTATS 2022, `13` ICML 2022; `818` pages) to benchmark reading order and heading detection on multi-column layouts. |

*Publisher XML reference:* Open Journals JATS XML files (`663/720` available, `57` not published) are pinned by URL and SHA-256 in [`benchmark/jats/jats_manifest.csv`](benchmark/jats/jats_manifest.csv) and fetched locally into `.cache/jats/` by [`src/fetch_jats.py`](src/fetch_jats.py) solely to score reading-order text recall.

**Why these sources:** JOSS and JOSE publish uniformly under CC BY 4.0, permitting direct storage and redistribution of all `720` PDFs alongside XML metadata. Because JOSS and JOSE articles are concise software and educational notes (median `4` pages, `3,009` pages across `720` PDFs), they support layout, header, licence, and duplicate testing rather than full experimental findings/limitations extraction. Full-length research extraction is therefore benchmarked on **SciREX** (`438` papers, Apache-2.0 annotations-only, disjoint from the `720` local PDFs); evaluating extraction on permitted full-length research PDFs follows in subsequent stages.

---

## 3. Pool Summary: Included vs. Metadata-Only vs. Removed Records

1. **Raw Multi-Source Pool (`5,848` initial records):**
   - `3,833` JOSS records + `98` JOSE records + `438` SciREX records + `1,479` raw arXiv references (`1,347` titled + `132` titleless).
2. **Excluded / Removed Before Final Inventory (`152` records removed + `10` linked version records guarded):**
   - **Titleless arXiv citations (`132` removed):** References lacking any title string are excluded and logged in [`validation/arxiv_ids_without_title_excluded.csv`](validation/arxiv_ids_without_title_excluded.csv).
   - **Cross-source arXiv duplicates (`20` removed):** arXiv entries matching canonical JOSS or SciREX records (`R3` normalized title or `R4` fuzzy ratio `>= 94`, including *U-Net*, *ResNet*, *Attention Is All You Need*, *Bag of Tricks*, *Mask R-CNN*, *PyVBMC*, *Raphtory*, *BraWl*, etc.) are removed and logged in [`results/duplicates_removed_log.csv`](results/duplicates_removed_log.csv).
   - **JOSS version pairs (`5` pairs / `10` records linked, excluded from single-copy PDF corpus):** `joss.00140`/`joss.07482` (*pyuvdata*), `joss.00501`/`joss.10645` (*Category Encoders*), `joss.01082`/`joss.07492` (*ssdtools*), `joss.02828`/`joss.09265` (*PySensors*), and `joss.04142`/`joss.05495` (*PyAMG*) are linked via `version_group` in [`results/joss_version_pairs_kept.csv`](results/joss_version_pairs_kept.csv).
   - **SciREX quality gates:** `2` short documents under `1,500` words are flagged in [`benchmark/scirex/scirex_rejected_docs.csv`](benchmark/scirex/scirex_rejected_docs.csv), and `1` leaked training document (`16cd5031...`, `0.321` 8-gram overlap with test `2f97ee95...`) is excluded from training in [`results/benchmark_split_manifest.csv`](results/benchmark_split_manifest.csv).
   - **Reference-set size filter & keyword false-positive routing:** `35` JOSS PDFs `>= 600 KB` skipped during metadata reference sampling are recorded in [`benchmark/joss/joss_sampled_but_left_out.csv`](benchmark/joss/joss_sampled_but_left_out.csv), and keyword disambiguation notes (`solar` water heating, `corpus` music parsing, `quantum` cryptography) are recorded in [`config/screening_log.csv`](config/screening_log.csv).
3. **Final Delivered Corpus (`720` CC BY 4.0 PDFs on Disk):**
   - Balanced at exactly **60 PDFs per domain** across `D01`-`D12` (`622` JOSS + `98` JOSE; `3,009` total pages; `300.9 MB`), guaranteed to include all `115` JOSS metadata reference papers and all `98` JOSE papers.

---

## 4. Research Domain Taxonomy & Classification

Domain rules are defined in [`config/domains.json`](config/domains.json) and executed by [`src/domains.py`](src/domains.py). Scoring weights title and keyword regex hits at `3x` relative to opening text (first `2,500` characters), with a `+1` educational-journal prior on `D12` for JOSE and `D99` reserved for metadata-only records where no keyword rule fires.

| Code | Domain Name | Group | Master Inventory | Collected PDFs |
|---|---|---|---:|---:|
| `D01` | Natural Language Processing | AI and Data Science | 330 | 60 |
| `D02` | Computer Vision and Image Analysis | AI and Data Science | 633 | 60 |
| `D03` | Machine Learning and Deep Learning Methods | AI and Data Science | 822 | 60 |
| `D04` | Speech, Audio and Signal Processing | AI and Data Science | 100 | 60 |
| `D05` | Information Retrieval, Recommender and Knowledge Systems | AI and Data Science | 138 | 60 |
| `D06` | Reinforcement Learning, Robotics and Control | AI and Data Science | 179 | 60 |
| `D07` | Biomedical, Health and Life Sciences | Natural and Applied Sciences | 583 | 60 |
| `D08` | Physics, Astronomy and Earth Sciences | Natural and Applied Sciences | 940 | 60 |
| `D09` | Chemistry, Materials and Engineering | Natural and Applied Sciences | 459 | 60 |
| `D10` | Mathematics, Statistics and Numerical Computing | Mathematics and Statistics | 729 | 60 |
| `D11` | Research Software, Data Infrastructure and Tools (domain-agnostic) | Research Software and Tools | 400 | 60 |
| `D12` | Social Science, Economics, Education and Humanities | Social Sciences and Humanities | 202 | 60 |
| `D99` | Unclassified / General (metadata fallback; `0` in JOSE, `0` in SciREX, `8` in JOSS) | Unclassified | 181 | 0 |
| **Total** | **12 Active Research Domains (+ D99 fallback)** | **5 Groups** | **5,696** | **720** |

**Human Review Audit ([`validation/domain_label_review_all_rounds.csv`](validation/domain_label_review_all_rounds.csv), protocol in [`validation/REVIEW_PROTOCOL.md`](validation/REVIEW_PROTOCOL.md)):**
- **Round 1 (`n=120`):** `88/120` (`73.3%`) review-time match, `97/120` (`80.8%`) top-2 match (`103/120` / `85.8%` in final inventory).
- **Round 2 (`n=120`):** `81/120` (`67.5%`) review-time match, `90/120` (`75.0%`) top-2 match (`104/120` / `86.7%` in final inventory).
- **Round 3 (`n=60`):** `43/60` (`71.7%`) review-time match, `46/60` (`76.7%`) top-2 match (`45/60` / `75.0%` in final inventory).
- **Reconciliation (`53.0%` vs `70.7%` vs `84.0%`):** Stored review-time predictions (`domain_code`) agreed with `reviewer_domain` on **`212/300` (`70.7%`)** primary and **`233/300` (`77.7%`)** top-2. Re-running [`src/domains.py`](src/domains.py) via `evaluate_against_review()` passes empty body text (`text=""`), testing **title + keywords only** (missing keywords on SciREX/`arXiv-cited` gives `rule_primary = 159/300` = **`53.0%`** and `rule_top2 = 176/300` = **`58.7%`** in [`results/domain_validation.json`](results/domain_validation.json)). After incorporating post-review corrections, `47` of the `300` rows differ from the review snapshot (`42` updated to match `reviewer_domain`), raising final [`data/paper_inventory.csv`](data/paper_inventory.csv) agreement to **`252/300` (`84.0%`)**. `16` of the `300` audited records fall inside the `720`-PDF corpus (`284` in the broader pool).

---

## 5. Multi-Scope Deduplication & Verification

Implemented in [`src/dedupe.py`](src/dedupe.py) using four escalating signals:
1. Normalized DOI equality (`doi`, verdict `duplicate`).
2. Byte-identical file hash (`file_hash` via SHA-256, verdict `duplicate`).
3. Normalized ASCII-folded, punctuation-stripped title equality (`title`, verdict `duplicate`).
4. Near-match signals (`similar_title` with RapidFuzz ratio `>= 92` -> `review`; `text_overlap` using exact AllPairs prefix-filtered 5-word shingle Jaccard `>= 0.50` -> `duplicate`, `0.20-0.50` -> `review`).

| Scope | Records Checked | Exact Duplicates | Review Flags | Summary |
|---|---:|---:|---:|---|
| **Open Journals Pool** ([`data/pool_metadata.csv`](data/pool_metadata.csv)) | 3,931 | 2 | 3 | Flags the 2 exact-title and 3 near-title JOSS version pairs |
| **Master Inventory** ([`data/paper_inventory.csv`](data/paper_inventory.csv)) | 5,696 | 2 | 3 | Retains 2 linked exact-title JOSS version pairs (`PyAMG`, `Category Encoders`) + `20` arXiv overlaps removed upfront |
| **Collected PDF Corpus** ([`data/corpus_inventory.csv`](data/corpus_inventory.csv)) | 720 | 0 | 1 | `0` duplicate PDFs; flags 1 companion-system pair (`P212` *Panako* and `P221` *Olaf* by Joren Six, 5-gram Jaccard `0.2416`) |

The automated verification suite (`48` checks via `pytest`) splits across [`tests/test_pipeline.py`](tests/test_pipeline.py) (`12` checks: DOI prefix/case canonicalization, title accent/punctuation normalization, fuzzy review routing, 5-gram body-text overlap, exact AllPairs Jaccard candidate generation against brute force, SciREX exact-span scoring, domain taxonomy classification, disk SHA-256 checksums, page-1 DOI and CC BY 4.0 licence confirmation across all `720` PDFs, `5,696`-record inventory compliance, and README hygiene), [`tests/test_extraction.py`](tests/test_extraction.py) (`12` checks: column reading order, wide-table protection, sidebar separation, footer removal and hyphenation repair, heading levels and offsets, text helpers, reading-order interleaving metric, per-PDF SHA-256 links, exact character-offset checks across all `4,517` headings, summary consistency, manual review verdict agreement, and zero em-dashes across project files), [`tests/test_tables_refs.py`](tests/test_tables_refs.py) (`20` checks: table rows, columns and associations, figure rejection, citation styles, DOI joining, math characters, page spans and output integrity), and [`tests/test_analyze_paper.py`](tests/test_analyze_paper.py) (`4` checks: end-to-end single-PDF `analyze_paper.py` output schema, early-JOSS citation-block year fallback, ISBN/article-number reference parsing, and `LICENSE` compliance).

---

## 6. Extraction Benchmarks & Header Parsing Baselines

**Which benchmark is manually annotated?** Only **SciREX** (`438` full papers in `benchmark/scirex/`) is manually annotated by humans (`Method`, `Task`, `Metric`, and `Material` entity spans, coreference clusters, and n-ary relations; Jain et al., ACL 2020). The `115`-paper JOSS set in [`benchmark/joss/joss_header_gold.jsonl`](benchmark/joss/joss_header_gold.jsonl) is a **publisher-metadata reference** extracted from Crossref and JATS XML (`title`, `authors`, `year`, `doi`, `keywords`); scores against it check agreement with publisher XML metadata rather than independent human annotation.

### 6.1 SciREX Full-Paper Benchmark ([`src/benchmark.py`](src/benchmark.py))
- **Archive integrity:** [`benchmark/scirex/release_data.tar.gz`](benchmark/scirex/release_data.tar.gz) verified against SHA-256 `05165985c20a969609b9a088039d2a4b0c5a78d20d3635800210b78d42116839`.
- **Splits & mentions:** `train` (`306` docs, `107,997` mentions), `dev` (`66` docs, `23,365` mentions), `test` (`66` docs, `25,569` mentions) across `Method`, `Task`, `Metric`, and `Material` (dataset).
- **Dictionary floor baseline (threshold `0.2` tuned on dev):**
  - **Macro F1:** **`0.4704`** | **Micro F1:** **`0.4760`** (`Precision = 0.5241`, `Recall = 0.4360`)
  - Per-type Test F1: `Method = 0.4888`, `Task = 0.4159`, `Metric = 0.5507`, `Material = 0.4262`

### 6.2 PDF Header & Section Parsing Baseline ([`src/extract_baseline.py`](src/extract_baseline.py))
Evaluated on all `720` collected PDFs (`pypdfium2` + `pdfplumber` page-1 layout + `pypdf` embedded metadata) and checked against the `115`-paper JOSS publisher-metadata reference subset ([`benchmark/joss/joss_header_gold.jsonl`](benchmark/joss/joss_header_gold.jsonl)):

| Evaluation Slice | PDFs | DOI | Year | Title (Embedded) | Title (Layout) | Author Recall | Summary | Statement of Need | References |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Full Collected Corpus** | 720 | 100.0% | 100.0% | 99.58% | 97.78% | 99.95% | 92.92% | 69.86% | 98.61% |
| **JOSS Subset** | 622 | 100.0% | 100.0% | 99.52% | 97.91% | 99.91% | 93.57% | 65.11% | 99.04% |
| **JOSE Subset** | 98 | 100.0% | 100.0% | 100.0% | 96.94% | 99.87% | 88.78% | 100.0% | 95.92% |
| **JOSS Metadata Reference Subset** | 115 | 100.0% | 100.0% | 99.13% | 98.26% | 100.0% | 92.17% | 60.00% | 100.0% |

*Note on year and title metrics:* Adding the early-JOSS sidebar citation-block fallback (`Author, (YYYY). ... Open Source`) lifted printed-year recovery from `92.5%` (`666/720`) to **`100.0%` (`720/720`)**. Under fuzzy `>= 95` matching alongside strict exact equality, layout title accuracy is **`98.47%` (`709/720`)** (`99.13%` on the 115-paper reference subset). Exact layout title misses occur primarily when titles embed inline LaTeX math symbols (`\gamma`, `\Phi`, `^3^`).

### 6.3 Full-Text and Section Extraction ([`src/extract_text.py`](src/extract_text.py))

All `720` PDFs (`3,009` pages: `2,281` `single`, `725` `margin_column`, `3` `two_column`) are extracted into [`data/extracted/`](data/extracted/) as per-paper JSON files containing page-level text, separated sidebar `margin_text`, and `4,517` section headings with page number, page character offset, document character offset, `heading_end`, `section_end`, and bounding box (`bbox`). Method, schema, and failure codes are documented in [`docs/EXTRACTION.md`](docs/EXTRACTION.md); the full visual report is in [`report/Extraction_Report_720_Patel_Hetkumar.pdf`](report/Extraction_Report_720_Patel_Hetkumar.pdf) (Git LFS).

Rules were tuned on a fixed dev split (`sha1(paper_id) % 5 == 0`: `152` corpus papers / `9` PMLR papers). The numbers below are from the held-out test split (`568` corpus papers, `524` with publisher JATS XML; `31` PMLR two-column papers).

| Reading order method | Corpus: publisher text intact (`524` test papers) | Two-column: headings intact (`31` test papers) | Two-column: prose lines wrongly joined |
| :--- | ---: | ---: | ---: |
| File order (PDFium) | 97.3% | 98.4% | 0.44% |
| `pdfplumber` default (`naive`) | 77.8% | 54.1% | 26.51% |
| **Column-aware (this repo)** | **97.6%** | **98.4%** | **0.36%** |

| Section headings against PDF bookmarks | Precision | Recall | F1 |
| :--- | ---: | ---: | ---: |
| Corpus test split (`568` papers) | 0.991 | 0.989 | 0.990 |
| Two-column test split (`31` ICML and AISTATS papers) | 0.758 | 0.922 | 0.832 |

- On the full corpus (`720` papers), `full_rules` achieves heading `F1 = 0.9908` (`P = 0.9909`, `R = 0.9907`, `98.5%` level accuracy), outperforming `size_only` (`0.8305`) and `size_or_bold` (`0.8202`).
- On two-column LaTeX papers (`40` PMLR papers total: `818` pages, `467` two-column pages), this column-aware method and plain file order are close to equal and far ahead of the top-to-bottom default (`26.51%` prose lines wrongly joined, `54.1%` headings intact).
- Every extracted heading is verified inside raw page text (`100.0%`). Against PDF bookmarks, `96.4%` (`0.9638`) share the bookmark's page; in `157` cases the bookmark itself points to a page that does not contain the heading (`BOOKMARK_ANCHOR_OFF`).
- **Failure logging & manual review:** `500` entries across `298` papers (down from `609` in [`results/frozen_rules_run/`](results/frozen_rules_run/) and `587` prior to the word-cloud/author-superscript/code-token fixes in [`src/headings.py`](src/headings.py)) are logged in [`results/extraction_failures.csv`](results/extraction_failures.csv): `BOOKMARK_ANCHOR_OFF` `157` (publisher bookmark offset), `TABLE_REGION` `151` (`107` pages parsed in Week 03), `LOW_TEXT_PAGE` `51`, `HEADING_MISSED` `42`, `HEADING_EXTRA` `41` (down from `128`), `ROTATED_TEXT` `39`, `ENCODING` `6` (embedded font subsets lacking `ToUnicode` CMap), `TEXT_LOSS` `5` (all `false_alarm`), `HEADING_WRONG_PAGE` `5` (all `false_alarm`), `COLUMN_UNCERTAIN` `3` (down from `15`). A companion log for the two-column set lives in [`results/multicolumn_failures.csv`](results/multicolumn_failures.csv) (`313` entries: `251` `HEADING_EXTRA`, `62` `HEADING_MISSED`).
- **Review status & pre-fix comparison:** `56` sampled entries in [`validation/extraction_manual_review.csv`](validation/extraction_manual_review.csv) were inspected against rendered PDF pages (`23` confirmed, `26` false alarms, `7` fixed; **reviewed and signed off by Patel Hetkumar Sandipbhai**). Those verdicts propagate to `27` confirmed and `27` false-alarm rows in `results/extraction_failures.csv` (`446` low/medium automated flags remain `open`; all `11` high-severity flags are reviewed). Pre-fix scores are preserved in [`results/frozen_rules_run/`](results/frozen_rules_run/).

### 6.4 Table and Reference Parsing ([`src/extract_tables_refs.py`](src/extract_tables_refs.py))

Tables are read from horizontal rules (scholarly tables have no vertical lines), and every value keeps its row label, column header, page and box. Each reference is split from the bibliography and parsed into authors, year, title, journal or book, volume, issue, pages, DOI and URL, with page and character offsets into the Week 02 page text. Method and limits: [`docs/TABLES_REFERENCES.md`](docs/TABLES_REFERENCES.md).

Scored against publisher XML (the parsers never read it). Test split: `92` tables and `6,954` references.

| Tables | Detection recall | Detection precision | Cell content recall | Row and column association recall |
| :--- | ---: | ---: | ---: | ---: |
| pdfplumber default (baseline) | 1.1% | 2.2% | 0.0% | 0.0% |
| This parser without wrapped-row joining | 94.6% | 94.6% | 82.7% | 69.5% |
| **This parser** | **94.6%** | **94.6%** | **90.3%** | **83.6%** |

| Reference field (printed values) | Title | Journal or book | Year | Full authors | Volume | First page | DOI |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Without italic detection | 91.7% | 80.6% | 99.8% | 96.6% | 87.9% | 86.8% | 99.8% |
| **This parser** | **98.0%** | **99.5%** | **99.8%** | **96.6%** | **97.7%** | **95.6%** | **99.8%** |

Entry recall is `99.8%` and precision `99.9%`. Three fixes were made after the first test run (headingless bibliographies, plots read as tables, math characters), so the test split is not fully untouched; the first figures are listed in the method document.

**Page check:** a seeded sample was compared with rendered page crops in two rounds. Round 2 found `47/59` table values (`45/59` before a math-character fix) and `37/40` references fully correct after the ISBN/article-number fix (`34/40` pre-fix snapshot); all entries are reviewed and signed off by Patel Hetkumar Sandipbhai. Open failures (drawn diagrams read as tables, headers without a rule, stacked two-line rows) are listed in the method document, and `284` items are flagged in [`results/tables_references_failures.csv`](results/tables_references_failures.csv).

---

## 7. Dataset Files & Attribute Dictionary

### [`data/paper_inventory.csv`](data/paper_inventory.csv) (`5,696` rows, `32` attributes)
| Attribute | Description |
|---|---|
| `record_id` | Canonical unique identifier (`BB-W01-00001` up to `BB-W01-05716`; non-contiguous across `5,696` rows due to the `20` removed arXiv duplicates) |
| `source`, `source_id` | Origin (`JOSS`, `JOSE`, `SciREX`, `arXiv-cited`, `arXiv-listing`) and native ID |
| `doi`, `arxiv_id` | Normalized Crossref/arXiv DOI and arXiv identifier (where assigned) |
| `title`, `title_status` | Record title and provenance (`from source metadata`, `read from document header`, `pending lookup`) |
| `authors`, `year`, `keywords` | Author list (`;` delimited), Crossref publication year, and JATS keywords |
| `domain_code`, `domain_name`, `domain_group` | Primary domain code (`D01`-`D12` or `D99`), label, and high-level group |
| `secondary_domain`, `secondary_domain_name`, `domain_confidence` | Runner-up domain code/name and normalized score confidence (`0.0`-`1.0`) |
| `license`, `access_status` | Explicit licence URL/terms and redistribution status |
| `pdf_url`, `landing_url` | Upstream pinned PDF URL (CC BY / arXiv) and canonical landing page URL |
| `pdf_collected`, `pdf_file`, `pdf_sha256`, `pdf_size_kb` | On-disk PDF status (`yes`/`no`), relative file path, SHA-256 checksum, and size in KB |
| `version_group` | Linked version cluster ID (`VG-xxxxxx`) for multi-version JOSS tools |
| `cited_by_n`, `n_references` | Citation frequency within arXiv references and JATS reference count |
| `scirex_split`, `n_words`, `n_relations`, `n_entities` | SciREX split (`train`/`dev`/`test`), word count, relation count, and entity cluster count |
| `benchmark_role` | Benchmark role tag (`JOSS header benchmark`, `SciREX extraction benchmark`, or exclusion note) |

*Metadata-only field scope:* In `data/paper_inventory.csv`, the `1,277` `arXiv-cited` rows carry empty `authors` (`14` also omit `doi`), and the `438` `SciREX` rows carry empty `doi` (`32` titles remain `pending lookup by Semantic Scholar id`). All `720` permitted PDF rows in [`data/corpus_inventory.csv`](data/corpus_inventory.csv) have complete `doi`, `title`, `year`, and `domain_code` metadata.

### [`data/corpus_inventory.csv`](data/corpus_inventory.csv) (`720` rows, `21` attributes)
`paper_id` (`P001`-`P720`), `record_id`, `source`, `source_id`, `doi`, `title`, `year`, `domain_code`, `domain_name`, `authors`, `keywords`, `licence`, `licence_url`, `licence_on_pdf` (`yes`/`no`), `doi_on_pdf` (`yes`/`no`), `jats_year`, `pages`, `size_kb`, `sha256`, `file`, `source_url`.

### [`data/pool_metadata.csv`](data/pool_metadata.csv) (`3,931` rows, `13` attributes)
`source`, `source_id`, `doi`, `title`, `year`, `authors`, `keywords`, `domain_code`, `secondary_domain`, `domain_confidence`, `licence`, `pdf_url`, `landing_url`.

### `data/extracted/<domain>/<paper_id>.json` (`720` JSON files)
- **Top-level fields:** `schema_version`, `paper_id`, `doi`, `title`, `pdf_file`, `pdf_sha256`, `licence`, `body_font_size`, `page_separator`, `n_pages`, `pages[]`, `sections[]`.
- **`pages[]`:** `page`, `width`, `height`, `layout` (`single` / `margin_column` / `two_column`), `gutter`, `char_start`, `char_end`, `text`, `margin_text`.
- **`sections[]`:** `heading`, `number`, `level`, `page`, `page_offset`, `doc_offset`, `heading_end`, `section_end`, `bbox` (`x0`, `top`, `x1`, `bottom`).

### `data/parsed/<domain>/<paper_id>.json` (`720` JSON files)
- **Top-level fields:** `schema_version`, `paper_id`, `doi`, `pdf_file`, `pdf_sha256`, `tables[]`, `references[]`.
- **`tables[]`:** `index`, `label`, `caption`, `page`, `pages`, `bbox`, `n_rows`, `n_cols`, `n_header_rows`, `cells[]` (`row`, `col`, `colspan`, `header`, `page`, `text`, `bbox`), `grid`.
- **`references[]`:** `index`, `page`, `spans[]` (`page`, `start`, `end`, `bbox`), `raw`, `authors`, `year`, `title`, `container`, `volume`, `issue`, `first_page`, `last_page`, `doi`, `doi_source`, `url`, `style`.

### Configuration, Benchmarks, Validation, Results, Docs & Notebooks
- **Configuration:** [`config/domains.json`](config/domains.json), [`config/domain_taxonomy.csv`](config/domain_taxonomy.csv), [`config/selection.csv`](config/selection.csv), [`config/screening_log.csv`](config/screening_log.csv)
- **Documentation:** [`docs/EXTRACTION.md`](docs/EXTRACTION.md), [`docs/TABLES_REFERENCES.md`](docs/TABLES_REFERENCES.md), [`LICENSE`](LICENSE)
- **Notebooks:** [`notebooks/week01_corpus_and_benchmark.ipynb`](notebooks/week01_corpus_and_benchmark.ipynb), [`notebooks/week02_text_and_section_extraction.ipynb`](notebooks/week02_text_and_section_extraction.ipynb), [`notebooks/week03_tables_and_references.ipynb`](notebooks/week03_tables_and_references.ipynb), [`notebooks/requirements.txt`](notebooks/requirements.txt) - step-by-step weekly walkthroughs with pipeline maps, executed tables/charts, Round 2 sign-off checks, and a live `analyze_paper.py` demo.
- **Benchmarks:** [`benchmark/scirex/SOURCE.txt`](benchmark/scirex/SOURCE.txt), [`benchmark/scirex/LICENSE`](benchmark/scirex/LICENSE), [`benchmark/scirex/scirex_benchmark_manifest.csv`](benchmark/scirex/scirex_benchmark_manifest.csv), [`benchmark/scirex/scirex_rejected_docs.csv`](benchmark/scirex/scirex_rejected_docs.csv), [`benchmark/joss/joss_header_gold.jsonl`](benchmark/joss/joss_header_gold.jsonl), [`benchmark/joss/joss_benchmark_manifest.csv`](benchmark/joss/joss_benchmark_manifest.csv), [`benchmark/joss/joss_sampled_but_left_out.csv`](benchmark/joss/joss_sampled_but_left_out.csv), [`benchmark/jats/jats_manifest.csv`](benchmark/jats/jats_manifest.csv), [`benchmark/multicolumn/multicolumn_manifest.csv`](benchmark/multicolumn/multicolumn_manifest.csv)
- **Validation:** [`validation/domain_label_review_all_rounds.csv`](validation/domain_label_review_all_rounds.csv), [`validation/REVIEW_PROTOCOL.md`](validation/REVIEW_PROTOCOL.md), [`validation/arxiv_ids_without_title_excluded.csv`](validation/arxiv_ids_without_title_excluded.csv), [`validation/extraction_manual_review.csv`](validation/extraction_manual_review.csv)
- **Results (Inventory, Dedupe, Domains & Header Baseline):** [`results/duplicate_log.csv`](results/duplicate_log.csv), [`results/duplicate_summary.json`](results/duplicate_summary.json), [`results/duplicates_removed_log.csv`](results/duplicates_removed_log.csv), [`results/joss_version_pairs_kept.csv`](results/joss_version_pairs_kept.csv), [`results/benchmark_report.json`](results/benchmark_report.json), [`results/benchmark_split_manifest.csv`](results/benchmark_split_manifest.csv), [`results/domain_validation.json`](results/domain_validation.json), [`results/header_extraction.csv`](results/header_extraction.csv), [`results/header_extraction_summary.json`](results/header_extraction_summary.json), [`results/joss_gold_baseline_per_paper.csv`](results/joss_gold_baseline_per_paper.csv), [`results/joss_gold_baseline_summary.json`](results/joss_gold_baseline_summary.json)
- **Results (Full-Text Extraction & Multi-Column Evaluation):** [`results/extraction_evaluation.json`](results/extraction_evaluation.json), [`results/extraction_per_paper.csv`](results/extraction_per_paper.csv), [`results/extraction_failures.csv`](results/extraction_failures.csv), [`results/section_headings.csv`](results/section_headings.csv), [`results/page_layout.csv`](results/page_layout.csv), [`results/multicolumn_evaluation.json`](results/multicolumn_evaluation.json), [`results/multicolumn_per_paper.csv`](results/multicolumn_per_paper.csv), [`results/multicolumn_failures.csv`](results/multicolumn_failures.csv), [`results/frozen_rules_run/`](results/frozen_rules_run/)
- **Results (Tables & References):** [`results/tables_references_evaluation.json`](results/tables_references_evaluation.json), [`results/tables_index.csv`](results/tables_index.csv), [`results/table_cells.csv`](results/table_cells.csv), [`results/references.csv`](results/references.csv), [`results/table_scores.csv`](results/table_scores.csv), [`results/reference_mismatches.csv`](results/reference_mismatches.csv), [`results/twocolumn_tables_refs.csv`](results/twocolumn_tables_refs.csv), [`results/tables_references_failures.csv`](results/tables_references_failures.csv)
- **Page check (Week 03):** [`validation/week03_table_values_review.csv`](validation/week03_table_values_review.csv), [`validation/week03_references_review.csv`](validation/week03_references_review.csv), [`validation/week03_round1_table_values.csv`](validation/week03_round1_table_values.csv), [`validation/week03_round1_references.csv`](validation/week03_round1_references.csv)
- **Reports & Figures:** [`report/Corpus_Report_720_Patel_Hetkumar.pdf`](report/Corpus_Report_720_Patel_Hetkumar.pdf), [`report/Master_Inventory_Report_5696_Patel_Hetkumar.pdf`](report/Master_Inventory_Report_5696_Patel_Hetkumar.pdf), [`report/Extraction_Report_720_Patel_Hetkumar.pdf`](report/Extraction_Report_720_Patel_Hetkumar.pdf), [`report/Tables_References_Report_720_Patel_Hetkumar.pdf`](report/Tables_References_Report_720_Patel_Hetkumar.pdf), [`report/figures/`](report/figures/) (`fig1`-`fig4`), [`report/figures/extraction/`](report/figures/extraction/) (`fig5`-`fig7`), [`report/figures/tables_references/`](report/figures/tables_references/) (`fig8`-`fig10`)
- **Source Scripts (`src/`):** `pool.py`, `collect.py`, `domains.py`, `dedupe.py`, `benchmark.py`, `extract_baseline.py`, `metadata_xml.py`, `common.py`, `make_report.py`, `fetch_jats.py`, `pdf_layout.py`, `headings.py`, `extract_text.py`, `scoring.py`, `evaluate_extraction.py`, `multicolumn.py`, `make_report_extraction.py`, `page_structure.py`, `tables.py`, `references.py`, `extract_tables_refs.py`, `jats_truth.py`, `scoring_tables.py`, `scoring_refs.py`, `evaluate_tables_refs.py`, `review_sample.py`, `make_report_tables_refs.py`, `analyze_paper.py`
- **Tests:** [`tests/test_pipeline.py`](tests/test_pipeline.py) (`12` tests), [`tests/test_extraction.py`](tests/test_extraction.py) (`12` tests), [`tests/test_tables_refs.py`](tests/test_tables_refs.py) (`20` tests), and [`tests/test_analyze_paper.py`](tests/test_analyze_paper.py) (`4` tests) = `48` verification checks

---

## 8. Folder Structure

<div align="center">

<a href="assets/logos/citesense-tree-dark(after Extract).svg#gh-dark-mode-only"><img src="assets/logos/citesense-tree-dark(after Extract).svg#gh-dark-mode-only" alt="CiteSense repository folder structure" width="100%" /></a>
<a href="assets/logos/citesense-tree-light(after Extract).svg#gh-light-mode-only"><img src="assets/logos/citesense-tree-light(after Extract).svg#gh-light-mode-only" alt="CiteSense repository folder structure" width="100%" /></a>

</div>

**Additional extraction & documentation paths alongside the core tree above:**
- `data/extracted/D01..D12/` - `720` extracted JSON records with page offsets, section headings, and bounding boxes
- `benchmark/jats/` & `benchmark/multicolumn/` - Pinned JATS XML (`720` entries) and PMLR two-column (`40` papers) manifests
- `docs/EXTRACTION.md` - Extraction pipeline, JSON schema, evaluation method, and failure codes
- `notebooks/` - Walkthrough notebooks (`week01_corpus_and_benchmark.ipynb`, `week02_text_and_section_extraction.ipynb`, `week03_tables_and_references.ipynb`)
- `report/Extraction_Report_720_Patel_Hetkumar.pdf` & `report/figures/extraction/` - Full-text extraction report (Git LFS) and `fig5`-`fig7`
- `results/` - Additional extraction outputs (`extraction_*`, `multicolumn_*`, `section_headings.csv`, `page_layout.csv`, `frozen_rules_run/`)
- `src/` - Additional layout/extraction modules (`fetch_jats.py`, `pdf_layout.py`, `headings.py`, `extract_text.py`, `scoring.py`, `evaluate_extraction.py`, `multicolumn.py`, `make_report_extraction.py`, `analyze_paper.py`)
- `tests/test_extraction.py`, `tests/test_analyze_paper.py`, & `validation/extraction_manual_review.csv` - `12` extraction tests, `4` CLI/license/ref tests, and `56` manual review verdicts
- `LICENSE` - MIT license with third-party data attribution

*Note on the tree SVG above:* it reflects the 27-script layout prior to adding `LICENSE`, `src/analyze_paper.py`, and `tests/test_analyze_paper.py` (`28` scripts and `48` tests total).

**Week 03 paths:**
- `data/parsed/D01..D12/` - `720` JSON records with tables and references
- `docs/TABLES_REFERENCES.md`, `notebooks/week03_tables_and_references.ipynb`
- `report/Tables_References_Report_720_Patel_Hetkumar.pdf` (Git LFS) and `report/figures/tables_references/`
- `validation/week03_*` - page-check samples, verdicts and crops
- `src/` and `tests/test_tables_refs.py` - parsers, scoring, evaluation, page check and report

---

## 9. How to Reproduce

Clone with [Git LFS](https://git-lfs.com/) enabled (corpus PDFs, report PDFs, and the SciREX archive are stored in Git LFS via [`.gitattributes`](.gitattributes)):

```bash
git lfs install
git clone https://github.com/Starshadow0707/CiteSense.git
cd CiteSense
git lfs pull                   # Fetch the 720 PDFs, SciREX tarball, and PDF reports
pip install -r requirements.txt
python src/pool.py             # Build 3,931 Open Journals pool & 5,696 unified inventory
python src/collect.py          # Verify/download 720 CC BY 4.0 PDFs into data/pdfs/D01..D12/
python src/dedupe.py           # Run multi-scope duplicate detection across pool, inventory, PDFs
python src/benchmark.py        # Validate SciREX benchmark, floor score & 300-paper domain audit
python src/extract_baseline.py # Run 720-PDF header/section check & 115-paper reference check
python src/make_report.py             # Regenerate figures and the PDF reports (720 & 5,696)
python src/fetch_jats.py              # Publisher XML used as reading-order reference (pinned, checksummed)
python src/extract_text.py            # Page text + section headings with page offsets
python src/evaluate_extraction.py     # Heading, page and reading-order scores + failure log
python src/multicolumn.py             # 40 two-column PMLR papers (downloaded from pinned commits)
python src/make_report_extraction.py  # Extraction report (needs Edge or Chrome)
python src/extract_tables_refs.py     # Tables and references with page links
python src/evaluate_tables_refs.py    # Scores against publisher XML, with baselines
python src/review_sample.py           # Page crops for the manual check (keeps entered verdicts)
python src/make_report_tables_refs.py # Table and reference report (needs Edge or Chrome)
python src/analyze_paper.py path/to/paper.pdf --out output  # Analyze any single born-digital PDF
pytest -v tests                       # Run 48 unit & end-to-end verification tests (needs LFS files)
```

Pass `--fetch` to [`src/pool.py`](src/pool.py) to re-clone and parse upstream XML metadata from the pinned `joss-papers` and `jose-papers` commits. Interactive step-by-step weekly walkthrough notebooks are stored in [`notebooks/`](notebooks/) (`pip install -r notebooks/requirements.txt`).

## 10. Future Roadmap

Upcoming stages extend CiteSense from its validated rule-based baseline (`JOSS`, `JOSE`, `PMLR`, `SciREX`, `arXiv`) to arbitrary user-uploaded research papers, literature reviews, and scanned PDFs by integrating optional pretrained offline extraction models (**GROBID**, **Nougat**, **Marker**) alongside OCR fallback, summarization, semantic similarity search, and exportable literature review matrices.

## 11. License

Original CiteSense code, scripts, notebooks, and documentation are released under the [MIT License](LICENSE). Third-party scholarly datasets retain their respective licences (JOSS/JOSE: CC BY 4.0; SciREX annotations: Apache-2.0; PMLR papers: CC BY 4.0; arXiv metadata: CC0).
