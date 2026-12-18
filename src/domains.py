"""Domain taxonomy loader, rule-based classifier, and human-review evaluator."""
import re
from functools import lru_cache

from common import CONFIG, read_csv, read_json


@lru_cache(maxsize=1)
def load_taxonomy():
    """Load the 12-domain taxonomy and compiled regex patterns from config/domains.json."""
    raw = read_json(CONFIG / "domains.json")
    compiled = {}
    for code, cfg in raw["domains"].items():
        pattern = re.compile(cfg["keywords_regex"], re.I) if cfg.get("keywords_regex") else None
        compiled[code] = {**cfg, "pattern": pattern}
    return raw, compiled


def domain_meta(code):
    """Return (domain_name, domain_group) for a domain code."""
    _, domains = load_taxonomy()
    cfg = domains.get(code, domains["D99"])
    return cfg["name"], cfg["group"]


def classify_record(title, keywords="", text="", source=""):
    """Classify a record into primary and secondary D01-D12 domain codes (D99 fallback).

    Uses weighted regex matches: 3x for title and keywords, 1x for opening text
    (first 2,500 chars), plus a +1 educational-journal prior for JOSE on D12.
    """
    _, domains = load_taxonomy()
    header = f"{title or ''} {keywords or ''}".strip()
    snippet = (text or "")[:2500]
    scores = {}
    for code, cfg in domains.items():
        pat = cfg["pattern"]
        if not pat:
            continue
        score = 3 * len(pat.findall(header)) + (len(pat.findall(snippet)) if snippet else 0)
        if code == "D12" and source == "JOSE":
            score += 1
        if score > 0:
            scores[code] = score

    if not scores:
        return "D99", "", 0.0

    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    primary, top_score = ranked[0]
    secondary = ranked[1][0] if len(ranked) > 1 else ""
    confidence = round(top_score / sum(scores.values()), 2)
    return primary, secondary, confidence


def evaluate_against_review(review_csv, inventory_by_id):
    """Compute baseline (stored) vs rule-classifier agreement on the human review log."""
    rows = read_csv(review_csv)
    rounds = {}
    overall = {"n": 0, "baseline_primary": 0, "baseline_any": 0, "rule_primary": 0, "rule_top2": 0}
    for row in rows:
        rnd = row["round"]
        bucket = rounds.setdefault(rnd, {"n": 0, "baseline_primary": 0, "baseline_any": 0, "rule_primary": 0, "rule_top2": 0})
        rec = inventory_by_id.get(row["record_id"], {})
        pred1, pred2, _ = classify_record(
            rec.get("title", row["title"]),
            rec.get("keywords", ""),
            "",
            rec.get("source", row["source"]),
        )
        gold = row["reviewer_domain"]
        b_prim = int(row["primary_match"] == "True")
        b_any = int(row["any_match"] == "True")
        r_prim = int(pred1 == gold)
        r_top2 = int(gold in (pred1, pred2))
        for target in (bucket, overall):
            target["n"] += 1
            target["baseline_primary"] += b_prim
            target["baseline_any"] += b_any
            target["rule_primary"] += r_prim
            target["rule_top2"] += r_top2
    return {"overall": overall, "by_round": rounds}
