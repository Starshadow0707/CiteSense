"""Step 3: validate SciREX benchmark, compute dictionary floor, and check domain review.

Does five things:
  * verifies the SciREX archive checksum
  * validates annotations, relations, and min-word quality gates per split
  * checks for documents repeated inside or across splits
  * scores a longest-match dictionary floor baseline on SciREX test
  * evaluates domain classification against the 300-paper human review log

Usage: python src/benchmark.py
"""
import json
import tarfile
from collections import Counter, defaultdict
from itertools import combinations

from common import (
    BENCHMARK, DATA, RESULTS, VALIDATION, read_csv, sha256,
    write_csv, write_json,
)
from dedupe import jaccard
from domains import evaluate_against_review

ARCHIVE = BENCHMARK / "scirex" / "release_data.tar.gz"
EXPECTED_SHA = "05165985c20a969609b9a088039d2a4b0c5a78d20d3635800210b78d42116839"
TYPES = ("Method", "Task", "Metric", "Material")  # Material means dataset
SPLITS = ("train", "dev", "test")
MAX_LEN = 8


def load():
    """Verify checksum and load SciREX train, dev, and test JSONL splits."""
    if sha256(ARCHIVE) != EXPECTED_SHA:
        raise SystemExit("benchmark archive does not match the recorded checksum")
    data = {}
    with tarfile.open(ARCHIVE) as tar:
        for split in SPLITS:
            member = next(m for m in tar.getmembers() if m.name.endswith(f"{split}.jsonl"))
            data[split] = [json.loads(line) for line in tar.extractfile(member)]
    return data


def validate(docs):
    """Count annotation issues that would break or distort evaluation."""
    issues = Counter()
    for doc in docs:
        length = len(doc["words"])
        seen = set()
        for start, end, label in doc["ner"]:
            if not (0 <= start < end <= length):
                issues["span_out_of_range"] += 1
            if label not in TYPES:
                issues["unknown_type"] += 1
            if (start, end) in seen:
                issues["span_labelled_twice"] += 1
            seen.add((start, end))
        for relation in doc["n_ary_relations"]:
            issues["relations"] += 1
            if any(not doc["coref"].get(relation[t]) for t in TYPES):
                issues["relations_with_unmentioned_entity"] += 1
    return issues


def stats(docs):
    """Aggregate document, word, and mention counts by entity type."""
    types = Counter(label for d in docs for _, _, label in d["ner"])
    return {
        "documents": len(docs),
        "words": sum(len(d["words"]) for d in docs),
        "mentions": sum(types.values()),
        **{f"mentions_{t.lower()}": types[t] for t in TYPES},
    }


def split_overlap(data):
    """Detect repeated doc_ids and 8-word shingle overlaps >= 0.20 across splits."""
    ids = [d["doc_id"] for s in SPLITS for d in data[s]]
    sets = []
    for split in SPLITS:
        for doc in data[split]:
            words = [w.lower() for w in doc["words"]]
            sets.append((
                split,
                doc["doc_id"],
                {hash(tuple(words[i:i + 8])) for i in range(max(len(words) - 7, 0))},
            ))
    close = []
    for (s1, a, x), (s2, b, y) in combinations(sets, 2):
        score = jaccard(x, y)
        if score >= 0.20:
            close.append({
                "split_a": s1,
                "doc_a": a,
                "split_b": s2,
                "doc_b": b,
                "overlap": round(score, 3),
            })
    return len(ids) - len(set(ids)), close


def build_lexicon(docs):
    """Build surface-form dictionary: ngram -> (dominant_type, annotated_share)."""
    labelled = defaultdict(Counter)
    for doc in docs:
        words = [w.lower() for w in doc["words"]]
        for start, end, label in doc["ner"]:
            if end - start <= MAX_LEN:
                labelled[tuple(words[start:end])][label] += 1

    occurrences = Counter()
    for doc in docs:
        words = [w.lower() for w in doc["words"]]
        for size in range(1, MAX_LEN + 1):
            for i in range(len(words) - size + 1):
                gram = tuple(words[i:i + size])
                if gram in labelled:
                    occurrences[gram] += 1

    return {
        gram: (c.most_common(1)[0][0], sum(c.values()) / occurrences[gram])
        for gram, c in labelled.items()
    }


def tag(words, lexicon, threshold):
    """Longest-match dictionary tagger over tokenized words."""
    words = [w.lower() for w in words]
    spans, i = set(), 0
    while i < len(words):
        for size in range(min(MAX_LEN, len(words) - i), 0, -1):
            entry = lexicon.get(tuple(words[i:i + size]))
            if entry and entry[1] >= threshold:
                spans.add((i, i + size, entry[0]))
                i += size
                break
        else:
            i += 1
    return spans


def prf(tp, predicted, gold):
    """Compute precision, recall, and F1."""
    p = tp / predicted if predicted else 0.0
    r = tp / gold if gold else 0.0
    return {
        "precision": round(p, 4),
        "recall": round(r, 4),
        "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0,
    }


def evaluate(docs, predictions):
    """Exact span and type match. Returns per-type, micro, and macro F1."""
    tp, pred, gold = Counter(), Counter(), Counter()
    for doc, guessed in zip(docs, predictions):
        truth = {tuple(m) for m in doc["ner"]}
        for _, _, label in truth:
            gold[label] += 1
        for span in guessed:
            pred[span[2]] += 1
            if span in truth:
                tp[span[2]] += 1
    result = {t: prf(tp[t], pred[t], gold[t]) for t in TYPES}
    result["macro_f1"] = round(sum(result[t]["f1"] for t in TYPES) / len(TYPES), 4)
    result["micro"] = prf(sum(tp.values()), sum(pred.values()), sum(gold.values()))
    return result


def main():
    data = load()
    repeated_ids, close = split_overlap(data)

    rejected_short = {
        r["source_id"]: r["gate_fail_reason"]
        for r in read_csv(BENCHMARK / "scirex" / "scirex_rejected_docs.csv")
    }
    leaked = {p["doc_a"] for p in close if p["split_a"] == "train" and p["split_b"] != "train"}

    train = [d for d in data["train"] if d["doc_id"] not in leaked]
    lexicon = build_lexicon(train)

    sweep = {}
    for threshold in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7):
        guesses = [tag(d["words"], lexicon, threshold) for d in data["dev"]]
        sweep[threshold] = evaluate(data["dev"], guesses)["micro"]["f1"]
    best = max(sweep, key=sweep.get)
    test = evaluate(data["test"], [tag(d["words"], lexicon, best) for d in data["test"]])

    manifest_rows = []
    for split in SPLITS:
        for doc in data[split]:
            did = doc["doc_id"]
            if did in leaked:
                status = "exclude_near_duplicate"
            elif did in rejected_short:
                status = f"exclude_{rejected_short[did]}"
            else:
                status = "keep"
            manifest_rows.append({
                "doc_id": did,
                "split": split,
                "words": len(doc["words"]),
                "use": status,
            })

    write_json(RESULTS / "benchmark_report.json", {
        "splits": {s: stats(data[s]) for s in SPLITS},
        "validation": {s: dict(validate(data[s])) for s in SPLITS},
        "repeated_doc_ids": repeated_ids,
        "near_duplicate_documents": close,
        "train_documents_excluded": sorted(leaked),
        "short_documents_flagged": sorted(rejected_short.keys()),
        "clean_benchmark_documents": sum(1 for r in manifest_rows if r["use"] == "keep"),
        "floor_baseline": {
            "method": "longest-match dictionary built from train",
            "dev_micro_f1_by_threshold": sweep,
            "chosen_threshold": best,
            "test": test,
        },
    })
    write_csv(RESULTS / "benchmark_split_manifest.csv", manifest_rows)

    # Evaluate domain taxonomy & classifier against the 300-paper human review log
    review_csv = VALIDATION / "domain_label_review_all_rounds.csv"
    inv_path = DATA / "paper_inventory.csv"
    if review_csv.exists() and inv_path.exists():
        inv_by_id = {r["record_id"]: r for r in read_csv(inv_path)}
        dom_eval = evaluate_against_review(review_csv, inv_by_id)
        write_json(RESULTS / "domain_validation.json", dom_eval)

    print({s: len(data[s]) for s in SPLITS}, "repeated:", repeated_ids, "close:", len(close), "short:", len(rejected_short))
    print("test micro", test["micro"], "macro F1", test["macro_f1"])


if __name__ == "__main__":
    main()
