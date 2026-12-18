"""Shared paths, pinned repository commits, and text/hash helpers."""
import csv
import hashlib
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"
DATA = ROOT / "data"
BENCHMARK = ROOT / "benchmark"
VALIDATION = ROOT / "validation"
RESULTS = ROOT / "results"
REPORT = ROOT / "report"
CACHE = ROOT / ".cache"

# Pinned commits of Open Journals repositories so re-runs reproduce exact files.
JOSS_COMMIT = "71b7e40c0f155ba8c76013f323a6120537c21913"
JOSS_RAW = f"https://raw.githubusercontent.com/openjournals/joss-papers/{JOSS_COMMIT}"

JOSE_COMMIT = "c3ee90c0e91a4fdfe84de52dd53281f028f41eda"
JOSE_RAW = f"https://raw.githubusercontent.com/openjournals/jose-papers/{JOSE_COMMIT}"


def squash(text):
    """Collapse whitespace and normalize en/em dashes to plain hyphens."""
    text = (text or "").replace("\u2014", " - ").replace("\u2013", "-")
    return re.sub(r"\s+", " ", text).strip()


def norm_title(title):
    """Comparison key for titles: ASCII fold, strip punctuation, lower case."""
    title = unicodedata.normalize("NFKD", title or "")
    title = "".join(c for c in title if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", title.lower()))


def norm_doi(doi):
    """Normalize DOI by stripping resolver prefix, trailing dots, and case."""
    doi = (doi or "").strip().lower()
    return re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", doi).rstrip(".")


def sha256(path):
    """Compute SHA-256 hex digest of a file."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path):
    """Read UTF-8 CSV into a list of dicts."""
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields=None):
    """Write rows to UTF-8 CSV with LF line endings."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fields = fields or (list(rows[0].keys()) if rows else [])
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        if fields:
            writer.writeheader()
            writer.writerows(rows)


def read_json(path):
    """Read UTF-8 JSON file."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, payload):
    """Write formatted UTF-8 JSON file."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")
