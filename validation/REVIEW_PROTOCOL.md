# Domain Label Review Protocol

This document records the validation procedure behind [`domain_label_review_all_rounds.csv`](domain_label_review_all_rounds.csv) and [`results/domain_validation.json`](../results/domain_validation.json).

- **Reviewer:** Patel Hetkumar Sandipbhai (project author, internal self-audit).
- **Review window:** December 2026 across 3 sequential audit rounds (`120 + 120 + 60 = 300` records total).
- **Sample composition:** Stratified across sources in each round to audit multi-source behaviour:
  - **Round 1 (`n = 120`):** `40` JOSS, `35` SciREX, `43` `arXiv-cited`, `2` `arXiv-listing`
  - **Round 2 (`n = 120`):** `40` JOSS, `35` SciREX, `43` `arXiv-cited`, `2` `arXiv-listing`
  - **Round 3 (`n = 60`):** `20` JOSS, `15` SciREX, `25` `arXiv-cited` (also records `group_match`)
  - **Collected PDF overlap:** `16` of the `300` audited records fall inside the final `720`-PDF collected corpus (`data/corpus_inventory.csv`); the remaining `284` sit in the broader metadata/annotation pool.
- **Labelling guideline:** Assign the primary research application domain (`D01`-`D12`) based on the scientific problem being solved rather than implementation language or software packaging alone (for example, music-score and audio processing tools go to `D04` rather than `D01`, solar energy tools to `D09` rather than `D08`, post-quantum cryptography to `D11`, and domain-agnostic HPC/workflow infrastructure to `D11`). Explicit routing decisions are logged in [`config/screening_log.csv`](../config/screening_log.csv).
- **Blind to predicted label:** No. This was a non-blind verification audit: the CSV records the predicted `domain_code` and `secondary_domain` alongside title and source before assigning `reviewer_domain`.
- **Columns in `domain_label_review_all_rounds.csv`:**
  - `domain_code`, `secondary_domain`: stored primary and secondary predictions at the time the review sheet was compiled.
  - `reviewer_domain`: domain assigned by the reviewer during audit (`D01`-`D12` or `D99`).
  - `primary_match`: `True` when review-time `domain_code == reviewer_domain` (`212/300`, `70.7%`).
  - `any_match`: `True` when `reviewer_domain` matches either review-time `domain_code` or `secondary_domain` (`233/300`, `77.7%`).
- **Post-review updates and `53.0%` vs `70.7%` vs `84.0%` reconciliation:**
  - **Rule-only re-run (`53.0%`):** Calling `evaluate_against_review()` in [`src/domains.py`](../src/domains.py) re-evaluates `classify_record()` with empty opening text (`text=""`), i.e., **title plus keywords only** (SciREX and `arXiv-cited` rows carry no keywords, yielding `rule_primary = 159/300` = `53.0%` and `rule_top2 = 176/300` = `58.7%` in `results/domain_validation.json`).
  - **Review-time stored predictions (`70.7%`):** Full pipeline predictions recorded at audit time (including opening text extracted during SciREX ingestion and prior JOSS metadata) matched `reviewer_domain` on `212/300` (`70.7%`) primary and `233/300` (`77.7%`) top-2.
  - **Final inventory alignment (`84.0%`):** After incorporating audit corrections into [`data/paper_inventory.csv`](../data/paper_inventory.csv), `47` of the `300` audited records carry updated domain labels relative to the review snapshot (`42` updated to match `reviewer_domain`), raising final inventory agreement with `reviewer_domain` to `252/300` (`84.0%`).
