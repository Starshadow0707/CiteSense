"""Download publisher JATS XML for the collected papers from the pinned commits.

The XML is the independent reference for reading order. It is cached under
.cache/jats/ and listed with checksums in benchmark/jats/jats_manifest.csv.
57 papers have no XML upstream; they are listed with status "not published".

Usage: python src/fetch_jats.py
"""
import hashlib
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from common import BENCHMARK, CACHE, DATA, read_csv, write_csv

MANIFEST = BENCHMARK / "jats" / "jats_manifest.csv"


def download(url, attempts=3):
    """Return the body, or None on 404. Other errors are retried, then raised."""
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            if attempt == attempts - 1:
                raise
        except urllib.error.URLError:
            if attempt == attempts - 1:
                raise
        time.sleep(2 * (attempt + 1))


def fetch_one(paper, pinned):
    base, name = paper["source_url"].rsplit("/", 1)
    stem = name[: -len(".pdf")]
    target = CACHE / "jats" / f"{paper['paper_id']}.jats"
    row = {"paper_id": paper["paper_id"], "status": "not published", "url": "", "sha256": ""}
    urls = [pinned["url"]] if pinned and pinned["url"] else [f"{base}/{stem}.jats", f"{base}/paper.jats/{stem}.jats"]
    if pinned and pinned["status"] == "not published":
        return row
    body = target.read_bytes() if target.exists() else None
    for url in urls:
        if body is None or not pinned:
            body = download(url)
        if body is not None:
            digest = hashlib.sha256(body).hexdigest()
            if pinned and pinned["sha256"] != digest:
                raise ValueError(f"{paper['paper_id']}: XML checksum differs from the manifest")
            target.write_bytes(body)
            return {**row, "status": "ok", "url": url, "sha256": digest}
    return row


def main():
    (CACHE / "jats").mkdir(parents=True, exist_ok=True)
    pinned = {r["paper_id"]: r for r in read_csv(MANIFEST)} if MANIFEST.exists() else {}
    corpus = read_csv(DATA / "corpus_inventory.csv")
    with ThreadPoolExecutor(max_workers=12) as pool:
        rows = list(pool.map(lambda p: fetch_one(p, pinned.get(p["paper_id"])), corpus))
    write_csv(MANIFEST, rows)
    print(f"XML available for {sum(r['status'] == 'ok' for r in rows)} of {len(rows)} papers")


if __name__ == "__main__":
    main()
