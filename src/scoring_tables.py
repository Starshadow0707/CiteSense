"""Compare parsed tables with the publisher XML, cell by cell.

Three views, from lenient to strict:
  content      is the cell text present in the matched table
  association  is the value attached to the same row label and column header
  position     is the value at the same (row, column)
"""
import re
import unicodedata
from collections import Counter

MATCH_THRESHOLD = 0.2


def cell_key(text):
    """Comparison form of a cell: line wraps, spacing and dash style do not count."""
    text = unicodedata.normalize("NFKC", text or "").lower()
    text = text.replace("\u2212", "").replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    return re.sub(r"[\s\-\u00ad\u2010\u2011*]+", "", text)


def bag(grid):
    return Counter(k for row in grid for k in map(cell_key, row) if k)


def overlap(a, b):
    union = sum((a | b).values())
    return sum((a & b).values()) / union if union else 0.0


def characters(grid):
    """Character bigrams, so a table still pairs up when its cells were split wrongly."""
    text = "".join(cell_key(c) for row in grid for c in row)
    return Counter(text[i:i + 2] for i in range(len(text) - 1))


def match_tables(reference, found):
    """Greedy one-to-one pairing [(ref_index, found_index, score)]."""
    scored = []
    for i, ref in enumerate(reference):
        grams = characters(ref["grid"])
        for j, item in enumerate(found):
            score = overlap(grams, characters(item["grid"]))
            if score >= MATCH_THRESHOLD:
                scored.append((-score, i, j))
    pairs, used_ref, used_found = [], set(), set()
    for score, i, j in sorted(scored):
        if i not in used_ref and j not in used_found:
            pairs.append((i, j, -score))
            used_ref.add(i)
            used_found.add(j)
    return pairs


def column_headers(grid, n_header):
    width = len(grid[0]) if grid else 0
    return [cell_key(" ".join(grid[r][c] for r in range(n_header))) for c in range(width)]


def triples(grid, n_header):
    """(row label, column header, value) for every value outside the label column."""
    heads = column_headers(grid, n_header)
    return Counter((cell_key(row[0]), heads[c], cell_key(row[c]))
                   for row in grid[n_header:] for c in range(1, len(row)) if cell_key(row[c]))


def position_hits(reference, found):
    """Reference cells that sit at the same (row, column) in the parsed grid."""
    hits = 0
    for r, row in enumerate(reference):
        for c, value in enumerate(row):
            key = cell_key(value)
            if key and r < len(found) and c < len(found[r]) and cell_key(found[r][c]) == key:
                hits += 1
    return hits


def compare_pair(ref, item):
    ref_bag, found_bag = bag(ref["grid"]), bag(item["grid"])
    ref_links = triples(ref["grid"], ref["n_header_rows"])
    found_links = triples(item["grid"], item["n_header_rows"])
    return {
        "ref_rows": len(ref["grid"]), "ref_cols": len(ref["grid"][0]),
        "found_rows": item["n_rows"], "found_cols": item["n_cols"],
        "shape_exact": int(len(ref["grid"]) == item["n_rows"] and len(ref["grid"][0]) == item["n_cols"]),
        "cols_exact": int(len(ref["grid"][0]) == item["n_cols"]),
        "ref_cells": sum(ref_bag.values()), "found_cells": sum(found_bag.values()),
        "content_hits": sum((ref_bag & found_bag).values()),
        "ref_links": sum(ref_links.values()), "found_links": sum(found_links.values()),
        "link_hits": sum((ref_links & found_links).values()),
        "position_hits": position_hits(ref["grid"], item["grid"]),
    }
