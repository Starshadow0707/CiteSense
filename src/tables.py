"""Table parsing that keeps the row and column of every cell.

Scholarly LaTeX tables are ruled horizontally (booktabs) and have no vertical lines,
so line-based table finders return nothing for them. This module works from the
horizontal rules instead:

  rules with one x-extent -> table block(s) -> columns from white channels
  -> logical rows (wrapped cell lines are joined) -> cells with page and box
  -> tables that continue on the next page are merged
"""
import re
import unicodedata

from pdf_layout import baseline_groups

CAPTION_RE = re.compile(r"^(?:Table|TABLE|Tab\.)\s*([A-Z]?\d+)\s*[.:|]?")
NOT_TABLE_RE = re.compile(r"^(?:Algorithm|Listing)\s*\d")   # these captions sit above the rules
HEAVY = 0.65             # booktabs top and bottom rules are thicker than the middle rule
X_TOL = 4.0              # rules of one table share their ends within this many points
CHANNEL = 0.5           # a column gap is at least this share of the font size
VALUE_CHANNEL = 0.32     # value columns may sit closer than words in a sentence
BINS = 4                 # horizontal resolution of the coverage profile, per point
ALIGNED_CHANNEL = 0.45   # narrower gap accepted when the next column is left aligned
CROSS_SHARE = 0.04       # share of body lines allowed to cross a column gap
PAGE_BOTTOM = 0.89       # text below this share of the page height is the running footer
FOOTER_RULE = 0.90       # a rule below this share of the page is footer furniture
MAX_DRAWINGS = 6         # more curves or images than this inside a region means a figure
CONTINUE_TOP = 0.20      # a continued table starts in the top part of the next page


def median(values):
    ordered = sorted(values)
    return ordered[len(ordered) // 2] if ordered else 0.0


def join_text(first, second):
    """Join two printed lines of one cell, repairing wraps."""
    if not first:
        return second
    if not second:
        return first
    last = first.rsplit(None, 1)[-1]
    if len(last) > 1 and last.endswith("-") and last[-2].isalpha() and second[:1].islower():
        return first + second if "-" in last[:-1] else first[:-1] + second
    if last.endswith(("_", "/")) and len(last) > 1:
        return first + second
    return first + " " + second


def rule_groups(page):
    """Horizontal rules grouped by their left and right end."""
    groups = []
    for x0, x1, top, width in page["hrules"]:
        if top > page["height"] * FOOTER_RULE:
            continue
        for group in groups:
            if abs(group["x0"] - x0) <= X_TOL and abs(group["x1"] - x1) <= X_TOL:
                if not group["rules"] or top - group["rules"][-1][0] > 1.0:
                    group["rules"].append((top, width))
                break
        else:
            groups.append({"x0": x0, "x1": x1, "rules": [(top, width)]})
    return groups


def words_inside(page, x0, x1, top, bottom):
    return [w for w in page["words"]
            if x0 - X_TOL <= (w[0] + w[1]) / 2 <= x1 + X_TOL and top - 0.5 <= (w[2] + w[3]) / 2 <= bottom + 0.5]


def caption_lines(page, x0, x1, top, bottom):
    lines = baseline_groups(words_inside(page, x0, x1, top, bottom))
    return [(min(w[2] for w in g), " ".join(w[6] for w in g)) for g in lines]


def find_caption(page, x0, x1, top, bottom):
    """Caption printed above the top rule, else below the bottom rule."""
    for lo, hi in ((top - 64, top - 1), (bottom + 1, bottom + 40)):
        lines = sorted(caption_lines(page, x0 - 6, x1 + 6, lo, hi))
        for i, (_, text) in enumerate(lines):
            if CAPTION_RE.match(text) or NOT_TABLE_RE.match(text):
                return " ".join(t for _, t in lines[i:])
    return ""


def open_bottom(page, x0, x1, top):
    """Lower edge of a table that has no closing rule on this page."""
    words = words_inside(page, x0, x1, top, page["height"] * PAGE_BOTTOM)
    lines = sorted(baseline_groups(words), key=lambda g: min(w[2] for w in g))
    bottom, size = top, median([w[4] for w in words]) or 10.0
    for line in lines:
        line_top = min(w[2] for w in line)
        if line_top - bottom > 3.0 * size:
            break
        bottom = max(w[3] for w in line)
    return bottom + 1.0


def split_blocks(page, group):
    """Cut one rule group into tables: top rule, ..., bottom rule."""
    rules = group["rules"]
    x0, x1 = group["x0"], group["x1"]
    heavy = [w >= HEAVY for _, w in rules]
    blocks = []
    if any(heavy) and not all(heavy):                      # booktabs
        start = None
        for i, (top, width) in enumerate(rules):
            if width >= HEAVY:
                if start is None:
                    start = i
                elif i > start:
                    blocks.append((rules[start:i + 1], True))
                    start = None
        if start is not None and len(rules) - start >= 2:  # header rules only: continues
            blocks.append((rules[start:], False))
    elif len(rules) >= 2:                                  # all rules alike
        start = 0
        for i in range(1, len(rules)):
            gap_lines = caption_lines(page, x0, x1, rules[i - 1][0] + 1, rules[i][0] - 1)
            if any(CAPTION_RE.match(t) for _, t in gap_lines):
                if i - start >= 2:
                    blocks.append((rules[start:i], True))
                start = i
        if len(rules) - start >= 2:
            blocks.append((rules[start:], True))
    return blocks


def column_bounds(lines, x0, x1, channel):
    """Columns as (left, right) from the x positions covered by the body words."""
    lo = x0 - X_TOL
    size = int((x1 + X_TOL - lo) * BINS) + 2
    cover = [0] * size
    for line in lines:
        hit = set()
        for w in line:
            hit.update(range(max(int(round((w[0] - lo) * BINS)), 0),
                             min(int(round((w[1] - lo) * BINS)), size)))
        for i in hit:
            cover[i] += 1
    allowed = int(CROSS_SHARE * len(lines))
    columns, start, gap = [], None, 0
    for i, count in enumerate(cover + [0] * (int(channel * BINS) + 2)):
        if count > allowed:
            if start is None:
                start = i
            gap = 0
        elif start is not None:
            gap += 1
            if gap > channel * BINS:
                columns.append((lo + start / BINS, lo + (i - gap + 1) / BINS))
                start = None
    return columns


VALUE_RE = re.compile(r"^[(\[]?[-+<>=~\u2264\u2265\u00b1\u2212]?\d[\d.,]*[%)\]]*$")


def split_value_columns(columns, lines, x0, x1, size):
    """Cut a column in two where narrow gaps separate numbers from numbers."""
    narrow = column_bounds(lines, x0, x1, max(2.5, VALUE_CHANNEL * size))
    result = []
    for a, b in columns:
        parts = [(left, right) for left, right in narrow if left >= a - 1 and right <= b + 1]
        if len(parts) < 2:
            result.append((a, b))
            continue
        kept = [parts[0]]
        for left, right in parts[1:]:
            edge = (kept[-1][1] + left) / 2
            pairs = []
            for line in lines:
                before = [w for w in line if a - 1 <= w[0] and w[1] <= edge]
                after = [w for w in line if w[0] >= edge and w[1] <= b + 1]
                if before and after:
                    # "0.48 (0.04)" is one cell: a bracketed number belongs to the value before it.
                    pairs.append(bool(VALUE_RE.match(before[-1][6]) and VALUE_RE.match(after[0][6])
                                      and after[0][6][0] not in "([\u00b1"))
            if len(pairs) >= 2 and sum(pairs) >= 0.8 * len(pairs):
                kept.append((left, right))
            else:
                kept[-1] = (kept[-1][0], right)
        result.extend(kept)
    return result


MONO_RE = re.compile(r"mono|courier|typewriter|cmtt|sftt|lmtt|consol|inconsolata|hack|sourcecode|firacode|menlo", re.I)


def split_aligned_columns(columns, lines, x0, x1, size):
    """Cut a column in two where a narrow gap is followed by text that always starts at one x.

    A column of long entries can almost touch its neighbour. The gap is then hardly
    wider than a word space, but every line of the next column starts at the same place.
    """
    # A space in a fixed width font is 0.6 em, so the gap has to be wider than that.
    mono = [w[4] for line in lines for w in line if MONO_RE.search(w[5])]
    narrow = column_bounds(lines, x0, x1, max(3.5, ALIGNED_CHANNEL * size, 0.68 * median(mono)))
    result = []
    for a, b in columns:
        parts = [(left, right) for left, right in narrow if left >= a - 1 and right <= b + 1]
        if len(parts) < 2:
            result.append((a, b))
            continue
        kept = [parts[0]]
        for left, right in parts[1:]:
            starts = [min(w[0] for w in line if left - 1 <= w[0] <= right + 1)
                      for line in lines if any(left - 1 <= w[0] <= right + 1 for w in line)]
            common = sum(abs(x - median(starts)) <= 1.2 for x in starts) if starts else 0
            if len(starts) >= max(3, len(lines) // 2) and common >= 0.85 * len(starts):
                kept.append((left, right))
            else:
                kept[-1] = (kept[-1][0], right)
        result.extend(kept)
    return result


def chunks(line, gap):
    """Words of one printed line grouped into cell-sized pieces."""
    pieces = [[line[0]]]
    for word in line[1:]:
        if word[0] - pieces[-1][-1][1] < gap:
            pieces[-1].append(word)
        else:
            pieces.append([word])
    return pieces


def column_of(left, right, columns):
    """First and last column a piece of text covers."""
    hits = [i for i, (a, b) in enumerate(columns) if min(right, b) - max(left, a) > 2.0]
    if hits:
        return hits[0], hits[-1]
    centre = (left + right) / 2
    nearest = min(range(len(columns)), key=lambda i: abs(sum(columns[i]) / 2 - centre))
    return nearest, nearest


def line_cells(line, columns, gap):
    """{column: (text, box, colspan)} for one printed line."""
    cells = {}
    edges = [left for left, _ in columns[1:]]
    pieces = []
    for piece in chunks(line, gap):                     # never join across an aligned column start
        current = [piece[0]]
        for word in piece[1:]:
            if any(current[-1][1] < edge <= word[0] + 1.0 and word[0] - current[-1][1] >= 3.5 for edge in edges):
                pieces.append(current)
                current = []
            current.append(word)
        pieces.append(current)
    for piece in pieces:
        # A piece is cut where its words fall clearly into different columns.
        first, last = column_of(piece[0][0], piece[-1][1], columns)
        parts = [piece]
        if last > first and all(column_of(w[0], w[1], columns)[0] == column_of(w[0], w[1], columns)[1]
                                for w in piece):
            split = {}
            for word in piece:
                split.setdefault(column_of(word[0], word[1], columns)[0], []).append(word)
            gaps = [b[0] - a[1] for a, b in zip(piece, piece[1:])
                    if column_of(a[0], a[1], columns)[0] != column_of(b[0], b[1], columns)[0]]
            if gaps and min(gaps) >= gap * 0.6:
                parts = list(split.values())
        for part in parts:
            left, right = part[0][0], part[-1][1]
            a, b = column_of(left, right, columns)
            box = [left, min(w[2] for w in part), right, max(w[3] for w in part)]
            text = " ".join(w[6] for w in part)
            if a in cells:
                old_text, old_box, span = cells[a]
                cells[a] = (join_text(old_text, text),
                            [min(old_box[0], box[0]), min(old_box[1], box[1]),
                             max(old_box[2], box[2]), max(old_box[3], box[3])], max(span, b - a + 1))
            else:
                cells[a] = (text, box, b - a + 1)
    return cells


def merge_cells(into, extra):
    for col, (text, box, span) in extra.items():
        if col in into:
            old_text, old_box, old_span = into[col]
            into[col] = (join_text(old_text, text),
                         [min(old_box[0], box[0]), min(old_box[1], box[1]),
                          max(old_box[2], box[2]), max(old_box[3], box[3])], max(span, old_span))
        else:
            into[col] = (text, box, span)


NUMBER_RE = re.compile(r"^[-+<>=~^\u2264\u2265\u00b1]{0,2}\s?\d[\d.,]*%?(?:\s|,|$)")


def fits(before, after, width, size):
    """Would the first word of ``after`` have fitted behind ``before`` in this column?

    LaTeX only wraps a line when the next word does not fit. So if it would have
    fitted, ``after`` is the start of a new row and not the rest of the old one.
    """
    old_text, old_box, _ = before
    new_text, new_box, _ = after
    if old_text.endswith(("-", "/", "_")):
        return False
    first = new_text.split()[0]
    first_width = (new_box[2] - new_box[0]) * min(1.0, len(first) / max(len(new_text), 1))
    return (old_box[2] - old_box[0]) + 0.3 * size + first_width <= width + 0.5


def forced_wrap(previous_cells, cells, widths, size):
    """True when every piece of this line can only be the rest of the line above."""
    for col, cell in cells.items():
        before = previous_cells.get(col)
        if before is None or fits(before, cell, widths[col], size):
            return False
        if NUMBER_RE.match(before[0]) and NUMBER_RE.match(cell[0]):    # two values are two rows
            return False
        if before[0] == cell[0] and len(cell[0]) > 3:                  # a repeated label too
            return False
    return True


IDENTIFIER_RE = re.compile(r"^\S*(?:==|[_/]|\.\w|\w\.)\S*$")


def two_identifiers(row_start, cell):
    """Package pins, file or function names stacked in the first column are separate rows."""
    a, b = row_start[0], cell[0]
    return bool(IDENTIFIER_RE.match(a) and IDENTIFIER_RE.match(b)) and not a.endswith(("-", "/", "_", "."))


def same_stem(row_start, cell):
    """Two first-column entries that open alike ("facile-rs x", "facile-rs y") are two rows."""
    a, b = row_start[0], cell[0]
    return len(b) >= 4 and a[:4].lower() == b[:4].lower() and not a.endswith(("-", "/", "_"))


def column_widths(columns, x1, size):
    """Room each column offers: up to the next column, less the space between columns."""
    lefts = [a for a, _ in columns[1:]] + [x1 + 1.2 * size]
    return [max(b - a, nxt - a - 1.2 * size) for (a, b), nxt in zip(columns, lefts)]


def logical_rows(printed, n_cols, breaks, widths, size, join_wrapped=True):
    """Join wrapped cell lines into table rows.

    printed : [(top, bottom, cells)] in reading order
    breaks  : y positions of rules inside the body, each of which ends a row
    widths  : room available in each column
    A line continues the row above when each of its pieces was forced onto a new
    line. A line without first-column text also continues it when few columns are
    filled, which covers wraps that the width estimate misses.
    """
    rows, previous = [], None
    pitches = [b[0] - a[0] for a, b in zip(printed, printed[1:]) if b[0] > a[0]]
    pitch = median(pitches)
    for top, bottom, cells in printed:
        new = previous is None or not join_wrapped
        if not new:
            if any(previous[0] < y <= (top + bottom) / 2 for y in breaks):
                new = True
            elif pitch and top - previous[0] > 1.45 * pitch and len(cells) > 1:
                new = True
            elif 0 in cells and 0 in rows[-1] and (same_stem(rows[-1][0], cells[0])
                                                   or two_identifiers(rows[-1][0], cells[0])):
                new = True
            elif forced_wrap(previous[1], cells, widths, size):
                new = False
            elif 0 in cells:
                before = rows[-1].get(0, ("",))[0]
                new = not before.endswith(("-", "/", "_", ",", "&", "("))
            else:
                new = len(cells) >= max(2, n_cols - 1)
        if new:
            rows.append(dict(cells))
        else:
            merge_cells(rows[-1], cells)
        previous = (top, cells)
    return rows


def block_lines(page, group, rules, closed):
    """Printed lines of one block, split into header and body."""
    x0, x1 = group["x0"], group["x1"]
    top = rules[0][0]
    bottom = rules[-1][0] if closed else open_bottom(page, x0, x1, rules[-1][0])
    words = words_inside(page, x0, x1, top, bottom)
    lines = sorted((sorted(g, key=lambda w: w[0]) for g in baseline_groups(words)),
                   key=lambda g: min(w[2] for w in g))
    inside = [r[0] for r in rules[1:-1 if closed else None]]
    head_end = inside[0] if inside else None
    header = [g for g in lines if head_end is not None and max(w[3] for w in g) <= head_end + 1.5]
    return {"top": top, "bottom": bottom, "lines": lines, "header": header,
            "body": [g for g in lines if g not in header], "inside": inside, "head_end": head_end,
            "words": words}


def page_blocks(page):
    """Ruled regions of one page that could be tables, top to bottom."""
    found = []
    for group in rule_groups(page):
        width = group["x1"] - group["x0"]
        if width < 0.18 * page["width"]:
            continue
        for rules, closed in split_blocks(page, group):
            bottom = rules[-1][0] if closed else page["height"]
            partial = [top for x0, x1, top, _ in page["hrules"]
                       if x0 >= group["x0"] - 2 and x1 <= group["x1"] + 2 and x1 - x0 < width - 2 * X_TOL
                       and rules[0][0] < top < bottom]
            block = block_lines(page, group, rules, closed)
            drawn = sum(group["x0"] - 2 <= (d[0] + d[2]) / 2 <= group["x1"] + 2
                        and block["top"] <= (d[1] + d[3]) / 2 <= block["bottom"] for d in page.get("drawings", ()))
            if drawn > MAX_DRAWINGS:
                continue
            caption = find_caption(page, group["x0"], group["x1"], block["top"], block["bottom"])
            if NOT_TABLE_RE.match(caption) or len(block["words"]) < 3 \
                    or (block["lines"] and NOT_TABLE_RE.match(" ".join(w[6] for w in block["lines"][0]))):
                continue
            block.update(x0=group["x0"], x1=group["x1"], closed=closed, partial=partial, caption=caption)
            found.append(block)
    # A block that lies inside another one is a sub-part of it (nested rules).
    kept = [a for a in found
            if not any(o is not a and o["x0"] <= a["x0"] + 2 and o["x1"] >= a["x1"] - 2
                       and o["top"] <= a["top"] and o["bottom"] >= a["bottom"]
                       and o["x1"] - o["x0"] > a["x1"] - a["x0"] + 2 for o in found)]
    return sorted(kept, key=lambda b: (b["top"], b["x0"]))


def chain_blocks(pages):
    """Group blocks into tables; an open table continues at the top of the next page."""
    chains = []
    for number, page in enumerate(pages, 1):
        for block in page_blocks(page):
            block.update(page=number, page_ref=page)
            last = chains[-1][-1] if chains else None
            if (last and not last["closed"] and last["page"] == number - 1
                    and abs(last["x0"] - block["x0"]) <= X_TOL and abs(last["x1"] - block["x1"]) <= X_TOL
                    and block["top"] <= page["height"] * CONTINUE_TOP):
                chains[-1].append(block)
            else:
                chains.append([block])
    return chains


def parse_chain(chain, join_wrapped=True):
    """One table (possibly over several pages) as columns and rows, or None."""
    x0, x1 = chain[0]["x0"], chain[0]["x1"]
    words = [w for block in chain for w in block["words"]]
    size = median([w[4] for w in words]) or 10.0
    channel = max(2.5, CHANNEL * size)
    header = [g for block in chain for g in block["header"]]
    body = [g for block in chain for g in block["body"]]
    basis = body or header
    if not basis:
        return None
    columns = column_bounds(basis, x0, x1, channel)
    if not columns:
        return None
    columns = split_aligned_columns(columns, basis, x0, x1, size)
    columns = split_value_columns(columns, basis, x0, x1, size)
    # A header piece that bridges no body column may open a column of its own.
    free = [w for g in header for piece in chunks(g, channel)
            if not any(min(piece[-1][1], b) - max(piece[0][0], a) > 2.0 for a, b in columns)
            for w in piece]
    if free:
        columns = sorted(columns + column_bounds([[w] for w in free], x0, x1, channel))
    if len(columns) < 2:
        return None
    widths = column_widths(columns, x1, size)

    rows, header_seen = [], set()
    for block in chain:
        page = block["page_ref"]
        partial = [y for y in block["partial"] if block["top"] + 1 < y < block["bottom"] - 1]
        head_rows = []
        cuts = [y for y in partial if block["head_end"] is not None and y < block["head_end"] - 1]
        for g in block["header"]:
            middle = (min(w[2] for w in g) + max(w[3] for w in g)) / 2
            level = sum(y <= middle for y in cuts)
            while len(head_rows) <= level:
                head_rows.append({})
            merge_cells(head_rows[level], line_cells(g, columns, channel))
        for row in head_rows:
            if row and row_text(row) not in header_seen:       # repeated on each page
                header_seen.add(row_text(row))
                rows.append((row, block["page"], True))

        breaks = sorted(set(block["inside"][1:] + partial))
        printed = [(min(w[2] for w in g), max(w[3] for w in g), line_cells(g, columns, channel))
                   for g in block["body"]]
        vrules = [v for v in page["vrules"]
                  if x0 - 2 < v[0] < x1 + 2 and v[1] < block["bottom"] and v[2] > block["top"]]
        if vrules and len(breaks) >= 2:       # ruled grid: every rule-bounded band is one row
            bands = {}
            for line_top, line_bottom, cells in printed:
                band = sum(y <= (line_top + line_bottom) / 2 for y in breaks)
                merge_cells(bands.setdefault(band, {}), cells)
            body_rows = [bands[k] for k in sorted(bands)]
        else:
            body_rows = logical_rows(printed, len(columns), breaks, widths, size, join_wrapped)
        rows += [(row, block["page"], False) for row in body_rows]

    n_body = sum(not head for _, _, head in rows)
    n_head = len(rows) - n_body
    if n_body < 1 or (not n_head and n_body < 2):
        return None
    if sum(len(r) for r, _, head in rows if not head) / (n_body * len(columns)) < 0.2:
        return None
    used = sorted({col for row, _, _ in rows for col in row})         # drop columns nothing fell into
    if len(used) < 2:
        return None
    place = {col: i for i, col in enumerate(used)}
    rows = [({place[c]: (t, box, sum(k in place for k in range(c, c + span))) for c, (t, box, span) in row.items()},
             page, head) for row, page, head in rows]
    columns = [columns[c] for c in used]
    page_numbers = sorted({block["page"] for block in chain})
    return {
        "caption": next((b["caption"] for b in chain if b["caption"]), ""),
        "bbox": [round(x0, 1), round(chain[0]["top"], 1), round(x1, 1), round(chain[0]["bottom"], 1)],
        "pages": page_numbers, "n_cols": len(columns), "rows": rows,
    }


def row_text(row):
    return " ".join(row[c][0] for c in sorted(row))


def document_tables(pages, join_wrapped=True):
    """Tables of a whole document. Parts split across pages are merged."""
    tables = [t for t in (parse_chain(c, join_wrapped) for c in chain_blocks(pages)) if t]
    return [to_record(t, i) for i, t in enumerate(tables, 1)]


def to_record(table, index):
    """Flat cell list plus a text grid, both addressed by (row, col)."""
    n_cols = table["n_cols"]
    cells, grid = [], []
    n_header = sum(head for _, _, head in table["rows"])
    for r, (row, page, head) in enumerate(table["rows"]):
        line = [""] * n_cols
        for col in sorted(row):
            text, box, span = row[col]
            text = unicodedata.normalize("NFKC", text)        # math italics become plain letters
            line[col] = text
            cells.append({"row": r, "col": col, "colspan": span, "header": head, "page": page,
                          "text": text, "bbox": [round(v, 1) for v in box]})
        grid.append(line)
    match = CAPTION_RE.match(table["caption"])
    return {
        "index": index, "label": match.group(1) if match else "", "caption": table["caption"],
        "page": table["pages"][0], "pages": table["pages"], "bbox": table["bbox"],
        "n_rows": len(grid), "n_cols": n_cols, "n_header_rows": n_header,
        "cells": cells, "grid": grid,
    }


def column_header(table, col):
    """Header text above a column, including headers that span it."""
    parts = []
    for cell in table["cells"]:
        if cell["header"] and cell["col"] <= col < cell["col"] + cell["colspan"]:
            parts.append(cell["text"])
    return " | ".join(parts)


def associations(table):
    """One record per body value: (row, col, row_label, column_header, value)."""
    labels = {c["row"]: c["text"] for c in table["cells"] if c["col"] == 0 and not c["header"]}
    headers = [column_header(table, col) for col in range(table["n_cols"])]
    return [{"row": c["row"], "col": c["col"], "page": c["page"], "row_label": labels.get(c["row"], ""),
             "column_header": headers[c["col"]], "value": c["text"], "bbox": c["bbox"]}
            for c in table["cells"] if not c["header"] and c["col"] > 0]
