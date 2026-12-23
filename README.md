<div align="center">

<a href="https://github.com/Starshadow0707/CiteSense#gh-dark-mode-only"><img src="assets/logos/citesense-logo-dark.png#gh-dark-mode-only" alt="CiteSense - Intelligent Research Paper Platform" width="480" /></a>
<a href="https://github.com/Starshadow0707/CiteSense#gh-light-mode-only"><img src="assets/logos/citesense-logo-light.png#gh-light-mode-only" alt="CiteSense - Intelligent Research Paper Platform" width="480" /></a>

<a href="https://github.com/Starshadow0707/CiteSense">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=500&size=18&duration=2800&pause=1100&color=0EA5C6&center=true&vCenter=true&width=860&height=44&lines=720+CC+BY+4.0+scholarly+PDFs+across+12+research+domains;5%2C696+deduplicated+records%3A+JOSS%2C+JOSE%2C+SciREX+%26+arXiv;100.0%25+DOI+%26+99.95%25+author+recall+header+extraction;Zero+corpus+duplicates+%7C+SciREX+benchmark+%7C+24+pytest+checks" alt="720 CC BY 4.0 scholarly PDFs across 12 research domains. 5,696 deduplicated records: JOSS, JOSE, SciREX and arXiv. 100.0% DOI and 99.95% author recall header extraction." />
</a>

</div>

# CiteSense - Intelligent Research Paper Analysis, Summarization and Semantic Recommendation Platform

**App Name:** CiteSense | **Author:** Patel Hetkumar Sandipbhai | **Organization:** BrainyBeam Info-Tech Pvt. Ltd.

An end-to-end research intelligence data foundation that collects legally permitted scholarly PDFs, normalizes multi-source metadata into a unified inventory, classifies records across 12 research domains, detects duplicates across metadata pools and full-text PDFs, and establishes validated extraction benchmarks and header parsing baselines.

**Reports:**
- **[Permitted Full-Text PDF Corpus Report (720 Papers)](report/Corpus_Report_720_Patel_Hetkumar.pdf)** - Complete analytics, figures, database links, benchmarks, and the full 720-paper catalog with clickable DOI and PDF source links.
- **[Unified Master Inventory Report (5,696 Records)](report/Master_Inventory_Report_5696_Patel_Hetkumar.pdf)** - Complete 5,696-record multi-source inventory catalog across JOSS, JOSE, SciREX, and arXiv with all 720 collected CC BY 4.0 PDFs highlighted.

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
| **PDF Header & Section Baseline** | `100.0%` DOI, `99.58%` embedded title, `97.78%` layout title, `99.95%` author surname recall, `98.61%` References | [`results/header_extraction_summary.json`](results/header_extraction_summary.json) |
| **JOSS Metadata Reference Subset** | `115/115` publisher-metadata reference papers (`100.0%` DOI, `93.91%` year, `98.26%` layout title, `100.0%` author recall) | [`results/joss_gold_baseline_summary.json`](results/joss_gold_baseline_summary.json) |
| **Text & Section Extraction** | `3,009` pages, `4,604` headings with page offsets; heading F1 `0.978` and `97.6%` publisher text intact on test papers | [`docs/EXTRACTION.md`](docs/EXTRACTION.md), [`results/extraction_evaluation.json`](results/extraction_evaluation.json) |
| **Automated Test Pipeline** | `24` unit & data-integrity checks across deduplication, taxonomy, SciREX F1 scorer, 720-PDF disk compliance, layout analysis and page offsets | [`tests/`](tests/) |

---

## 2. Source Databases, Repositories & Access Policy

We enforce a strict separation between **redistributable CC BY 4.0 PDFs** stored on disk and **annotation-only or metadata-only sources**:

| Database / Source | Repository / URL | Pinned Snapshot / Paper | Licence & Redistribution Policy | How It Is Used in This Project |
|---|---|---|---|---|
| **JOSS** (Journal of Open Source Software) | [github.com/openjournals/joss-papers](https://github.com/openjournals/joss-papers) | Commit `71b7e40c0f155ba8c76013f323a6120537c21913` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (Full-text PDF + XML permitted) | Supplies `3,833` pool records, `622` collected PDFs across `D01`-`D12`, Crossref/JATS metadata, and the `115`-paper header metadata reference set. |
| **JOSE** (Journal of Open Source Education) | [github.com/openjournals/jose-papers](https://github.com/openjournals/jose-papers) | Commit `c3ee90c0e91a4fdfe84de52dd53281f028f41eda` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (Full-text PDF + XML permitted) | Supplies all `98` open-access educational and computational courseware papers, all `98` downloaded as PDFs with Crossref/JATS metadata. |
| **SciREX** (Allen Institute for AI) | [github.com/allenai/SciREX/tree/master/scirex_dataset](https://github.com/allenai/SciREX/tree/master/scirex_dataset) | Commit `7daad660fe` / [ACL 2020 Paper](https://doi.org/10.18653/v1/2020.acl-main.670) | [Apache-2.0](benchmark/scirex/LICENSE) (Annotations only; source PDFs not redistributed) | Provides `438` manually verified full-text ML/AI papers (`train`/`dev`/`test`) with `Method`, `Task`, `Metric`, and `Material` entity spans, coreference, and n-ary relations. |
| **arXiv Cited & Listing Pool** | [arxiv.org](https://arxiv.org/) / [arXiv Metadata Docs](https://info.arxiv.org/help/api/index.html) | Bibliographic reference & listing snapshot | CC0 metadata (`Licence to be checked per paper before PDF storage`) | Provides `1,277` `arXiv-cited` and `50` `arXiv-listing` records (`1,327` after removing `20` cross-source duplicates) for citation coverage and deduplication testing; zero unverified arXiv PDFs are stored. |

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

The automated verification suite in [`tests/test_pipeline.py`](tests/test_pipeline.py) (`12` checks via `pytest`) tests DOI prefix/case canonicalization, title accent/punctuation normalization, fuzzy review routing, 5-gram body-text overlap, exact AllPairs Jaccard candidate generation against brute force, SciREX exact-span scoring, domain taxonomy classification, disk SHA-256 checksums, page-1 DOI and CC BY 4.0 licence confirmation across all `720` PDFs, `5,696`-record inventory compliance, and README hygiene.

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
| **Full Collected Corpus** | 720 | 100.0% | 92.5% | 99.58% | 97.78% | 99.95% | 92.92% | 69.86% | 98.61% |
| **JOSS Subset** | 622 | 100.0% | 91.48% | 99.52% | 97.91% | 99.91% | 93.57% | 65.11% | 99.04% |
| **JOSE Subset** | 98 | 100.0% | 98.98% | 100.0% | 96.94% | 99.87% | 88.78% | 100.0% | 95.92% |
| **JOSS Metadata Reference Subset** | 115 | 100.0% | 93.91% | 99.13% | 98.26% | 100.0% | 92.17% | 60.00% | 100.0% |

*Note on year and title misses:* `53` of the `54` year misses are 2016-2017 JOSS PDFs that omit the `"Published: DD Month YYYY"` header line (using Crossref XML resolves `100%` of years); layout title misses occur primarily when titles embed inline LaTeX math symbols (`\gamma`, `\Phi`, `^3^`).

### 6.3 Full-Text and Section Extraction ([`src/extract_text.py`](src/extract_text.py))

All `720` PDFs (`3,009` pages) are extracted to page text plus `4,604` section headings. Each heading keeps its page number, character offset in the page and in the document, and bounding box. Method, schema and failure codes: [`docs/EXTRACTION.md`](docs/EXTRACTION.md). Full report: [`report/Extraction_Report_720_Patel_Hetkumar.pdf`](report/Extraction_Report_720_Patel_Hetkumar.pdf) (Git LFS).

Rules were tuned on a fixed dev split (20% of papers). The numbers below are from the test split.

| Reading order method | Corpus: publisher text intact (524 papers) | Two-column: headings intact | Two-column: prose lines wrongly joined |
| :--- | ---: | ---: | ---: |
| File order (PDFium) | 97.3% | 98.4% | 0.44% |
| Top-to-bottom (pdfplumber default) | 77.8% | 54.1% | 26.51% |
| **Column-aware (this repo)** | **97.6%** | **98.4%** | **0.36%** |

| Section headings against PDF bookmarks | Precision | Recall | F1 |
| :--- | ---: | ---: | ---: |
| Corpus test split (568 papers) | 0.967 | 0.989 | 0.978 |
| Two-column test split (31 ICML and AISTATS papers) | 0.759 | 0.931 | 0.837 |

- On two-column LaTeX papers this method and plain file order are close to equal. Both are far ahead of the top-to-bottom default.
- `96.4%` of matched headings have the same page as the bookmark. In `157` cases the bookmark points to a page that does not contain the heading.
- `587` entries are logged for manual review in [`results/extraction_failures.csv`](results/extraction_failures.csv). A sample of `56` was checked against the PDFs: `24` confirmed, `26` false alarms, `6` repaired. The check was AI-assisted and author sign-off is pending.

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

### Configuration, Benchmarks, Validation & Results Files
- **Configuration:** [`config/domains.json`](config/domains.json), [`config/domain_taxonomy.csv`](config/domain_taxonomy.csv), [`config/selection.csv`](config/selection.csv), [`config/screening_log.csv`](config/screening_log.csv)
- **Benchmarks:** [`benchmark/scirex/SOURCE.txt`](benchmark/scirex/SOURCE.txt), [`benchmark/scirex/LICENSE`](benchmark/scirex/LICENSE), [`benchmark/scirex/scirex_benchmark_manifest.csv`](benchmark/scirex/scirex_benchmark_manifest.csv), [`benchmark/scirex/scirex_rejected_docs.csv`](benchmark/scirex/scirex_rejected_docs.csv), [`benchmark/joss/joss_header_gold.jsonl`](benchmark/joss/joss_header_gold.jsonl), [`benchmark/joss/joss_benchmark_manifest.csv`](benchmark/joss/joss_benchmark_manifest.csv), [`benchmark/joss/joss_sampled_but_left_out.csv`](benchmark/joss/joss_sampled_but_left_out.csv)
- **Validation:** [`validation/domain_label_review_all_rounds.csv`](validation/domain_label_review_all_rounds.csv), [`validation/REVIEW_PROTOCOL.md`](validation/REVIEW_PROTOCOL.md), [`validation/arxiv_ids_without_title_excluded.csv`](validation/arxiv_ids_without_title_excluded.csv)
- **Results:** [`results/duplicate_log.csv`](results/duplicate_log.csv), [`results/duplicate_summary.json`](results/duplicate_summary.json), [`results/duplicates_removed_log.csv`](results/duplicates_removed_log.csv), [`results/joss_version_pairs_kept.csv`](results/joss_version_pairs_kept.csv), [`results/benchmark_report.json`](results/benchmark_report.json), [`results/benchmark_split_manifest.csv`](results/benchmark_split_manifest.csv), [`results/domain_validation.json`](results/domain_validation.json), [`results/header_extraction.csv`](results/header_extraction.csv), [`results/header_extraction_summary.json`](results/header_extraction_summary.json), [`results/joss_gold_baseline_per_paper.csv`](results/joss_gold_baseline_per_paper.csv), [`results/joss_gold_baseline_summary.json`](results/joss_gold_baseline_summary.json)
- **Tests:** [`tests/test_pipeline.py`](tests/test_pipeline.py) (`12` unit and full-corpus verification tests)

---

## 8. Folder Structure

<div align="center">

<a href="assets/logos/citesense-tree-dark.svg#gh-dark-mode-only"><img src="assets/logos/citesense-tree-dark.svg#gh-dark-mode-only" alt="CiteSense repository folder structure" width="100%" /></a>
<a href="assets/logos/citesense-tree-light.svg#gh-light-mode-only"><img src="assets/logos/citesense-tree-light.svg#gh-light-mode-only" alt="CiteSense repository folder structure" width="100%" /></a>

</div>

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
python src/make_report.py      # Regenerate figures and the PDF reports (720 & 5,696)
python src/fetch_jats.py        # Publisher XML used as the reading-order reference (pinned, checksummed)
python src/extract_text.py      # Page text + section headings with page offsets
python src/evaluate_extraction.py  # Heading, page and reading-order scores + failure log
python src/multicolumn.py       # 40 two-column PMLR papers (downloaded from pinned commits)
python src/make_report_extraction.py  # Extraction report (needs Edge or Chrome)
pytest -v tests                # Run 24 unit & end-to-end verification tests (needs LFS files)
```

Pass `--fetch` to [`src/pool.py`](src/pool.py) to re-clone and parse upstream XML metadata from the pinned `joss-papers` and `jose-papers` commits.