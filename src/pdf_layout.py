"""Column-aware page layout analysis with traceable page references.

A PDF stores glyphs and positions, not reading order. This module rebuilds it:

  words -> line segments -> running header/footer removal -> column gutter
  -> ordered regions (main text, footnotes, margin column) -> page text

Every output line keeps its bounding box and its character offset inside the
page text, so any extracted passage can be traced back to the original page.
"""
import pickle
import re
from collections import Counter
from statistics import median

import pdfplumber
import pypdfium2 as pdfium

from common import CACHE

WORD_CACHE = CACHE / "words"
DASHES = str.maketrans({"\u2014": "-", "\u2013": "-", "\u2015": "-", "\u2012": "-"})
LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl"}
BOLD_RE = re.compile(r"bold|black|heavy|semibd|demi|medi\b|medi$|-medi|cmbx|sfbx|-bd|\.b$", re.I)
SECTION_NO_RE = re.compile(r"^(?:\d{1,2}(?:\.\d{1,2}){0,3}\.?|[A-H](?:\.\d{1,2}){0,2}\.?|[IVX]{1,5}\.)$")

# Fixed slots of the TeX math symbol encoding (OMS), used only for CMSY fonts.
TEX_SYMBOLS = {0: "\u2212", 1: "\u00b7", 2: "\u00d7", 6: "\u00b1", 20: "\u2264", 21: "\u2265",
               24: "\u223c", 25: "\u2248", 33: "\u2192", 50: "\u2208", 49: "\u221e"}

# Layout constants, in PDF points unless stated otherwise.
EDGE_BAND = 0.085          # share of page height treated as header/footer zone
MIN_SPAN_SIDE = 0.06       # share of page width a line must cross the gutter to count as full width
MIN_COLUMN_LINES = 8       # lines needed on each side before a gutter is trusted
MAX_CROSSING_SHARE = 0.30  # share of lines allowed to cross a trusted gutter
MIN_COLUMN_OVERLAP = 0.10  # share of page height where both columns must coexist
MARGIN_COLUMN_WIDTH = 0.30
SIDEBAR_MAX_GUTTER = 0.34    # a sidebar ends in the left third of the page
PROSE_LINE_FILL = 0.6        # a running-text line fills this share of its column
PROSE_LINE_SHARE = 0.35      # share of such lines each text column must have
PROSE_MAX_HOLE = 10.0        # running text has no white hole this wide inside one line
MIN_CHANNEL = 4.5            # narrowest white gap that can belong to a gutter
TEXT_GUTTER = (0.40, 0.60)   # where the gutter of a two-column text page can sit


def clean_text(text):
    """Expand ligatures and normalize long dashes. Dash swaps keep offsets unchanged."""
    for bad, good in LIGATURES.items():
        text = text.replace(bad, good)
    return text.translate(DASHES)


def repair_glyphs(word, textpage, page_height):
    """Decode glyphs that pdfminer reports as (cid:N), mostly Greek letters in math.

    PDFium often has a mapping for the same glyph, so it is asked for the character
    at the same position. Glyphs it cannot decode stay visible as (cid:N).
    """
    text = word["text"]
    for char in word["chars"]:
        if not char["text"].startswith("(cid:"):
            continue
        slot = int(char["text"][5:-1])
        if "CMSY" in char["fontname"].upper() and slot in TEX_SYMBOLS:
            text = text.replace(char["text"], TEX_SYMBOLS[slot], 1)
            continue
        x = (char["x0"] + char["x1"]) / 2
        y = page_height - (char["top"] + char["bottom"]) / 2
        index = textpage.get_index(x, y, char["size"] * 0.3, char["size"] * 0.4)
        if index is None or index < 0:
            continue
        found = textpage.get_text_range(index, 1)
        if found and found.isprintable() and not found.isspace() and found != "\ufffd":
            text = text.replace(char["text"], found, 1)
    return text


def read_words(path, key):
    """Return (pages, naive_texts) for one PDF, cached on disk by checksum.

    Each page is {width, height, rotated, words:[(x0, x1, top, bottom, size, bold, text)]}.
    The naive text is pdfplumber's default top-to-bottom extraction, kept as a baseline.
    """
    cache = WORD_CACHE / f"{key}.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    pages, naive = [], []
    second = pdfium.PdfDocument(path)
    with pdfplumber.open(path) as doc:
        for number, page in enumerate(doc.pages):
            width, height = float(page.width), float(page.height)
            words, rotated = [], 0
            for word in page.extract_words(x_tolerance_ratio=0.16, return_chars=True):
                chars = word["chars"]
                if not all(c.get("upright", True) for c in chars):
                    rotated += 1
                    continue
                if word["x1"] < 0 or word["x0"] > width or word["bottom"] < 0 or word["top"] > height:
                    continue
                raw = word["text"]
                if "(cid:" in raw:
                    raw = repair_glyphs(word, second[number].get_textpage(), height)
                size = round(median(c["size"] for c in chars), 1)
                bold = sum(bool(BOLD_RE.search(c["fontname"])) for c in chars) * 2 > len(chars)
                words.append((
                    round(word["x0"], 2), round(word["x1"], 2), round(word["top"], 2),
                    round(word["bottom"], 2), size, bold, clean_text(raw),
                ))
            naive.append(clean_text(page.extract_text() or ""))
            pages.append({"width": width, "height": height, "rotated": rotated, "words": words})
            page.close()
    second.close()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(pickle.dumps((pages, naive)))
    return pages, naive


class Line:
    """One run of words on a single baseline inside one column."""

    __slots__ = ("x0", "x1", "top", "bottom", "size", "bold_share", "text", "words", "region", "offset")

    def __init__(self, words):
        self.words = words
        self.x0 = min(w[0] for w in words)
        self.x1 = max(w[1] for w in words)
        self.top = min(w[2] for w in words)
        self.bottom = max(w[3] for w in words)
        lengths = [len(w[6]) for w in words]
        total = sum(lengths) or 1
        sizes = Counter()
        for word, n in zip(words, lengths):
            sizes[word[4]] += n
        self.size = sizes.most_common(1)[0][0]
        self.bold_share = sum(n for w, n in zip(words, lengths) if w[5]) / total
        self.text = " ".join(w[6] for w in words)
        self.region = "main"
        self.offset = -1


def baseline_groups(words):
    """Group words that overlap vertically, then sort each group left to right."""
    groups = []
    for word in sorted(words, key=lambda w: (w[2], w[0])):
        height = word[3] - word[2]
        for group in reversed(groups[-6:]):
            top, bottom = group[0]
            overlap = min(bottom, word[3]) - max(top, word[2])
            if overlap >= 0.5 * min(height, bottom - top):
                group[1].append(word)
                break
        else:
            groups.append([(word[2], word[3]), [word]])
    return [sorted(g[1], key=lambda w: w[0]) for g in groups]


def segment_lines(words, gutter=None):
    """Split baseline groups into lines at wide gaps (and at the gutter when known)."""
    lines = []
    for group in baseline_groups(words):
        run = [group[0]]
        for word in group[1:]:
            prev = run[-1]
            gap = word[0] - prev[1]
            wide = gap > max(9.0, 1.15 * prev[4])
            # "2.1    Results" is one heading even though the gap after the number is wide.
            if wide and len(run) == 1 and SECTION_NO_RE.match(prev[6]) and gap < 3.0 * prev[4]:
                wide = False
            at_gutter = gutter is not None and gap >= MIN_CHANNEL and prev[1] <= gutter + 1 and word[0] >= gutter - 1
            if wide or at_gutter:
                lines.append(Line(run))
                run = []
            run.append(word)
        lines.append(Line(run))
    return lines


def furniture_key(text):
    return re.sub(r"\d+", "#", re.sub(r"\s+", " ", text.lower())).strip()


def find_furniture(page_lines, pages):
    """Keys of running headers/footers: repeated text inside the top or bottom band."""
    seen = Counter()
    for lines, page in zip(page_lines, pages):
        height = page["height"]
        keys = {
            furniture_key(ln.text) for ln in lines
            if ln.top < height * EDGE_BAND or ln.bottom > height * (1 - EDGE_BAND)
        }
        seen.update(keys)
    need = max(2, int(0.3 * len(pages)))
    return {key for key, n in seen.items() if n >= need}


def is_furniture(line, page, repeated):
    height = page["height"]
    in_band = line.top < height * EDGE_BAND or line.bottom > height * (1 - EDGE_BAND)
    if not in_band:
        return False
    text = line.text.strip()
    if re.fullmatch(r"(?:page\s*)?\d{1,4}(?:\s*(?:of|/)\s*\d{1,4})?", text, re.I):
        return True
    if "doi:10.21105" in text.lower() and line.bottom > height * 0.88:
        return True
    return furniture_key(text) in repeated


def crosses(line, gutter, width):
    side = MIN_SPAN_SIDE * width
    return line.x0 < gutter - side and line.x1 > gutter + side


def channel_rows(words):
    """Per baseline: (top, bottom, spans) where words closer than MIN_CHANNEL are merged."""
    rows = []
    for group in baseline_groups(words):
        spans = [[group[0][0], group[0][1]]]
        for word in group[1:]:
            if word[0] - spans[-1][1] < MIN_CHANNEL:
                spans[-1][1] = max(spans[-1][1], word[1])
            else:
                spans.append([word[0], word[1]])
        rows.append((min(w[2] for w in group), max(w[3] for w in group), spans))
    return rows


def gutter_stats(rows, gutter, page):
    """Return (crossing_share, left_count, right_count, shared_height_share) for one x position."""
    n_left = n_right = crossing = 0
    left_top = right_top = float("inf")
    left_bottom = right_bottom = 0.0
    for top, bottom, spans in rows:
        if any(x0 < gutter - 1 and x1 > gutter + 1 for x0, x1 in spans):
            crossing += 1
            continue
        if spans[0][1] <= gutter + 1:
            n_left += 1
            left_top, left_bottom = min(left_top, top), max(left_bottom, bottom)
        if spans[-1][0] >= gutter - 1:
            n_right += 1
            right_top, right_bottom = min(right_top, top), max(right_bottom, bottom)
    if not n_left or not n_right:
        return 1.0, n_left, n_right, 0.0
    shared = min(left_bottom, right_bottom) - max(left_top, right_top)
    return crossing / len(rows), n_left, n_right, max(shared, 0.0) / page["height"]


def find_gutter(rows, page):
    """Find the vertical white channel that separates two columns, if there is one."""
    if len(rows) < MIN_COLUMN_LINES:
        return None
    width = page["width"]
    candidates = []
    for x in range(int(width * 0.18), int(width * 0.72)):
        share, n_left, n_right, shared = gutter_stats(rows, x, page)
        if (n_left >= MIN_COLUMN_LINES and n_right >= MIN_COLUMN_LINES
                and share <= MAX_CROSSING_SHARE and shared >= MIN_COLUMN_OVERLAP):
            candidates.append((round(share, 3), x))
    if not candidates:
        return None
    best = min(c[0] for c in candidates)
    channel = [x for share, x in candidates if share <= best + 1e-9]
    # Take the middle of the widest run of equally good positions.
    runs, run = [], [channel[0]]
    for x in channel[1:]:
        if x == run[-1] + 1:
            run.append(x)
        else:
            runs.append(run)
            run = [x]
    runs.append(run)
    widest = max(runs, key=len)
    return float(widest[len(widest) // 2])


def is_sidebar(rows_words, gutter, page, body_size):
    """True when the text left of the gutter is a narrow small-print column."""
    if gutter / page["width"] > SIDEBAR_MAX_GUTTER:
        return False
    left = [w for w in rows_words if w[1] <= gutter + 1]
    if not left or (gutter - min(w[0] for w in left)) / page["width"] >= MARGIN_COLUMN_WIDTH:
        return False
    return median(w[4] for w in left) < body_size - 0.4


def has_prose_columns(rows, gutter):
    """True when both sides hold running text, not table cells, code tables or plot labels."""
    sides = ([], [])
    for _, _, spans in rows:
        if any(x0 < gutter - 1 and x1 > gutter + 1 for x0, x1 in spans):
            continue
        for side, part in zip(sides, ([s for s in spans if s[1] <= gutter + 1],
                                      [s for s in spans if s[0] >= gutter - 1])):
            if part:
                hole = max((b[0] - a[1] for a, b in zip(part, part[1:])), default=0.0)
                side.append((part[0][0], part[-1][1], hole < PROSE_MAX_HOLE))
    for index, side in enumerate(sides):
        if len(side) < 3:
            continue
        edge = min(a for a, _, _ in side) if index == 0 else max(b for _, b, _ in side)
        column = abs(gutter - edge)
        prose = sum(solid and b - a >= PROSE_LINE_FILL * column for a, b, solid in side)
        if prose < PROSE_LINE_SHARE * len(side):
            return False
    return True


def document_gutter(gutters, pages):
    """Central gutter shared by most two-column pages of one document, else None."""
    central = [g for g, p in zip(gutters, pages) if g and 0.42 <= g / p["width"] <= 0.58]
    if len(central) >= max(2, 0.4 * len(pages)):
        return median(central)
    return None


def split_footnotes(column, body_size, page):
    """Move the small-print block at the bottom of a column out of the main flow."""
    ordered = list(column)          # already top to bottom from segment_lines()
    cut = len(ordered)
    while cut > 0:
        line = ordered[cut - 1]
        if line.size < body_size - 0.7 and line.top > page["height"] * 0.6 \
                and not re.match(r"(Figure|Fig\.|Table)\s*\d", line.text):
            cut -= 1
        else:
            break
    for line in ordered[cut:]:
        line.region = "footnote"
    return ordered[:cut], ordered[cut:]


def order_page(lines, gutter, body_size, page):
    """Return (main_lines, footnote_lines, margin_lines, layout_name) in reading order."""
    if gutter is None:
        main, notes = split_footnotes(lines, body_size, page)
        return main, notes, [], "single"

    width = page["width"]
    spanning = sorted((l for l in lines if crosses(l, gutter, width)), key=lambda l: (l.top, l.x0))
    rest = [l for l in lines if not crosses(l, gutter, width)]
    left = [l for l in rest if (l.x0 + l.x1) / 2 < gutter]
    right = [l for l in rest if (l.x0 + l.x1) / 2 >= gutter]

    left_width = (gutter - min((l.x0 for l in left), default=gutter)) / width
    if left and gutter / width <= SIDEBAR_MAX_GUTTER and left_width < MARGIN_COLUMN_WIDTH and median(l.size for l in left) < body_size - 0.4:
        # A narrow small-print sidebar (journal metadata) is not part of the article flow.
        for line in left:
            line.region = "margin"
        main, notes = split_footnotes(right + spanning, body_size, page)
        return main, notes, sorted(left, key=lambda l: (l.top, l.x0)), "margin_column"

    left, left_notes = split_footnotes(left, body_size, page)
    right, right_notes = split_footnotes(right, body_size, page)
    main = []
    pending_left, pending_right = list(left), list(right)
    for span in spanning + [None]:
        limit = float("inf") if span is None else (span.top + span.bottom) / 2
        for pending in (pending_left, pending_right):
            while pending and (pending[0].top + pending[0].bottom) / 2 < limit:
                main.append(pending.pop(0))
        if span is not None:
            main.append(span)
    return main, left_notes + right_notes, [], "two_column"


def join_lines(lines):
    """Join ordered lines into text, repairing end-of-line hyphenation.

    Sets line.offset to the position of each line inside the returned string.
    """
    text = ""
    prev = None
    for line in lines:
        piece = line.text
        if prev is None:
            line.offset = 0
            text = piece
        else:
            gap = line.top - prev.bottom
            new_block = gap > 0.9 * prev.size or gap < -2 * prev.size or line.region != prev.region
            last_word = text.rsplit(None, 1)[-1] if text.strip() else ""
            if (not new_block and len(last_word) > 2 and last_word.endswith("-")
                    and last_word[-2].isalpha() and piece[:1].islower()):
                if "-" in last_word[:-1]:
                    line.offset = len(text)          # real compound: keep the hyphen
                else:
                    text = text[:-1]
                    line.offset = len(text)
                text += piece
            else:
                text += "\n\n" if new_block else "\n"
                line.offset = len(text)
                text += piece
        prev = line
    return text


def analyse_document(pages):
    """Full layout analysis for one document.

    Returns (body_size, [page dicts]) where each page dict holds ordered lines and text.
    """
    size_votes = Counter()
    for page in pages:
        for word in page["words"]:
            size_votes[word[4]] += len(word[6])
    body_size = size_votes.most_common(1)[0][0] if size_votes else 10.0

    first_pass = [segment_lines(p["words"]) if p["words"] else [] for p in pages]
    repeated = find_furniture(first_pass, pages)
    bodies, removed = [], []
    for lines, page in zip(first_pass, pages):
        junk = [l for l in lines if is_furniture(l, page, repeated)]
        junk_words = {id(w) for l in junk for w in l.words}
        bodies.append([w for w in page["words"] if id(w) not in junk_words])
        removed.append([l.text for l in junk])

    segmented = [segment_lines(words) if words else [] for words in bodies]
    rows = [channel_rows(words) if words else [] for words in bodies]
    gutters = [find_gutter(r, page) for r, page in zip(rows, pages)]
    # An off-centre channel is only trusted for a sidebar. Otherwise it is usually a table,
    # and reading a table column by column would scramble its rows.
    gutters = [
        g if g is None or is_sidebar(w, g, p, body_size)
        or (TEXT_GUTTER[0] <= g / p["width"] <= TEXT_GUTTER[1] and has_prose_columns(r, g)) else None
        for g, w, r, p in zip(gutters, bodies, rows, pages)
    ]
    shared = document_gutter(gutters, pages)

    result = []
    for words, lines, row, gutter, page, junk in zip(bodies, segmented, rows, gutters, pages, removed):
        source = "page" if gutter else "none"
        if gutter is None and shared and lines:
            share = gutter_stats(row, shared, page)[0]
            if share <= 0.5:          # the document as a whole is proven two-column
                gutter, source = shared, "document"
        if gutter is not None and words:
            lines = segment_lines(words, gutter)
        crossing = gutter_stats(row, gutter, page)[0] if gutter and row else 0.0
        main, notes, margin, layout = order_page(lines, gutter, body_size, page)
        flow = main + notes
        text = join_lines(flow)
        margin_text = join_lines(margin)
        result.append({
            "width": page["width"], "height": page["height"], "rotated": page["rotated"],
            "layout": layout, "gutter": gutter, "gutter_source": source,
            "crossing_share": round(crossing, 3), "lines": flow, "margin": margin,
            "text": text, "margin_text": margin_text, "furniture": junk,
        })
    return body_size, result
