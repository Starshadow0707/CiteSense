"""Section heading detection from layout features (font size, weight, numbering).

No publisher XML and no PDF bookmarks are read here. Both are kept aside as
independent references for evaluate_extraction.py.
"""
import re
from collections import Counter

from common import norm_title

NUMBER_RE = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){0,3}|[A-H](?:\.\d{1,2}){0,2}|[IVX]{1,5}(?=\.))\.?\s+(?=\S)")
CAPTION_RE = re.compile(r"^(figure|fig\.|table|algorithm|listing|equation|code)\s*\d", re.I)
# A bare numbered theorem label ("Lemma 3.") is not a section. "Example usage" is.
STATEMENT_RE = re.compile(
    r"^(theorem|lemma|proof|definition|proposition|corollary|remark|assumption|example|claim|"
    r"conjecture|observation|fact)\s+\d+(\.\d+)*\s*(\(|[.:]?$)", re.I)
AUTHOR_MARK_RE = re.compile(r"[^\W\d_]{2}\d{1,3}(?:\s*,\s*\d{1,3})*[*\u00b6\u2020]?(?=\s*(?:,|\band\b|$))")
KNOWN = {
    "abstract", "summary", "introduction", "statement of need", "background", "related work",
    "method", "methods", "methodology", "results", "discussion", "conclusion", "conclusions",
    "references", "acknowledgements", "acknowledgments", "limitations", "future work",
    "experiments", "evaluation", "implementation", "features", "usage", "appendix",
}
# Feature switches, used by the ablation study in evaluate_extraction.py.
FULL = {"bold": True, "filters": True}
SIZE_ONLY = {"bold": False, "filters": False}
SIZE_AND_BOLD = {"bold": True, "filters": False}


def strip_number(text):
    """Split "2.1 Results" into ("2.1", "Results")."""
    match = NUMBER_RE.match(text)
    if not match:
        return "", text.strip()
    return match.group(1), text[match.end():].strip()


def is_candidate(line, body_size, options):
    """Does this line look like a heading on typography alone?"""
    text = line.text.strip()
    bigger = line.size >= body_size + 0.8
    bold = options["bold"] and line.bold_share >= 0.8 and line.size >= body_size - 0.3
    if not (bigger or bold):
        return False
    if not options["filters"]:
        return len(text) >= 2
    if line.region != "main" or not 2 <= len(text) <= 130 or len(text.split()) > 18:
        return False
    number, title = strip_number(text)
    closing = ".,;" if bigger else ".,;:"      # a large heading may end with a colon
    if text[-1] in closing and title.lower().rstrip(".:") not in KNOWN:
        return False
    if CAPTION_RE.match(text) or (STATEMENT_RE.match(text) and not number):
        return False
    letters = sum(c.isalpha() for c in text)
    if letters < 3 or letters < 0.55 * len(text.replace(" ", "")):
        return False
    if not (bigger or title[:1].isupper() or title[:1].isdigit() or number):
        return False
    # Single-token code calls (e.g. pkg::func(x)) and unbalanced parentheses are never headings.
    if ("::" in text and len(text.split()) == 1) or text.count("(") != text.count(")"):
        return False
    # Contact details and links are bold on some title pages but are never headings.
    return not re.search(r"@|https?://|doi\.org|\b10\.\d{4,}/", text)


def in_table_row(line, page):
    """True when other text shares the baseline inside the same column (a table header cell)."""
    gutter = page["gutter"]
    for other in page["lines"]:
        if other is line:
            continue
        overlap = min(line.bottom, other.bottom) - max(line.top, other.top)
        if overlap < 0.5 * min(line.bottom - line.top, other.bottom - other.top):
            continue
        if gutter is None or (other.x0 < gutter) == (line.x0 < gutter):
            return True
    return False


def merge_wrapped(candidates):
    """Join a heading that wraps onto a second line."""
    merged = []
    for item in candidates:
        prev = merged[-1] if merged else None
        if prev:
            last, line = prev["lines"][-1], item["lines"][0]
            gap = line.top - last.bottom
            if (item["page"] == prev["page"] and item["index"] == prev["index_end"] + 1
                    and abs(line.size - last.size) < 0.3 and -1 <= gap <= 0.55 * line.size
                    and not strip_number(line.text)[0]):
                prev["lines"].append(line)
                prev["index_end"] = item["index"]
                continue
        merged.append(dict(item, index_end=item["index"]))
    return merged


def drop_front_matter(found, doc_title):
    """Remove the paper title, author names and affiliations that sit above the first section."""
    title_key = norm_title(doc_title)
    kept = []
    for item in found:
        key = norm_title(item["text"])
        if item["page"] == 1 and title_key and key and (key in title_key or title_key in key) \
                and len(key) >= 0.4 * len(title_key):
            continue
        kept.append(item)
    for item in kept:
        if item["page"] > 1:
            break
        if strip_number(item["text"])[1].lower().rstrip(".:") in KNOWN or item["number"] in {"1", "I"}:
            # Everything printed above the first section on page 1 is title or author block.
            # Geometry is used, not list order: in two columns the right-hand author
            # comes after the abstract in reading order.
            first_top = item["bbox"][1]
            return [h for h in kept if h["page"] > 1 or h["bbox"][1] >= first_top - 2]
    return kept


def detect_headings(analysis, body_size, doc_title="", options=FULL):
    """Return ordered heading dicts for one analysed document (pages from analyse_document)."""
    candidates = []
    for page_no, page in enumerate(analysis, 1):
        for index, line in enumerate(page["lines"]):
            if is_candidate(line, body_size, options):
                if options["filters"] and (in_table_row(line, page)
                                           or (page_no <= 2 and AUTHOR_MARK_RE.search(line.text))):
                    continue
                candidates.append({"page": page_no, "index": index, "lines": [line]})
    found = []
    for item in merge_wrapped(candidates):
        lines = item["lines"]
        page = analysis[item["page"] - 1]
        start = lines[0].offset
        end = lines[-1].offset + len(lines[-1].text)
        text = page["text"][start:end].replace("\n", " ").strip()
        number, _ = strip_number(text)
        found.append({
            "text": text, "number": number, "page": item["page"],
            "size": lines[0].size, "start": start, "end": end,
            "bbox": [
                round(min(l.x0 for l in lines), 1), round(min(l.top for l in lines), 1),
                round(max(l.x1 for l in lines), 1), round(max(l.bottom for l in lines), 1),
            ],
        })
    if options["filters"]:
        found = drop_front_matter(found, doc_title)
        # A bold line repeated many times is a label (for instance in tables), not a section.
        repeats = Counter(norm_title(h["text"]) for h in found)
        found = [h for h in found if repeats[norm_title(h["text"])] <= 3]
        # A page packed with >= 10 single-word lowercase labels is a word cloud or plot, not sections.
        lc_per_page = Counter(
            h["page"] for h in found
            if len(h["text"].split()) == 1 and h["text"][:1].islower() and h["text"].lower().rstrip(".:") not in KNOWN
        )
        found = [
            h for h in found
            if not (lc_per_page[h["page"]] >= 10 and len(h["text"].split()) == 1
                    and h["text"][:1].islower() and h["text"].lower().rstrip(".:") not in KNOWN)
        ]
    assign_levels(found)
    return found


def assign_levels(found):
    """Level from the section number when present, otherwise from the font size rank."""
    sizes = sorted({round(h["size"]) for h in found}, reverse=True)
    for heading in found:
        if heading["number"] and heading["number"][0].isdigit():
            heading["level"] = heading["number"].count(".") + 1
        else:
            heading["level"] = min(sizes.index(round(heading["size"])) + 1, 4)
