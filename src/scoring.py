"""Metrics shared by the corpus evaluation and the two-column benchmark.

Two references are used, and the extractor reads neither of them:
  PDF bookmarks  written by the authors' LaTeX build (heading, level, page)
  JATS XML       written by the publisher (body paragraphs in reading order)
"""
import hashlib
import re
from bisect import bisect_left

import pypdfium2 as pdfium
from lxml import etree
from rapidfuzz import fuzz

from common import norm_title
from headings import strip_number
from pdf_layout import clean_text

SHINGLE = 5
UNBOOKMARKED = {"abstract", "references", "acknowledgements", "acknowledgments", "acknowledgement"}
SKIP_INSIDE = {"fig", "table-wrap", "disp-formula", "fn", "preformat", "code", "boxed-text"}
DROP_INLINE = {"inline-formula", "tex-math", "math", "fn"}


def split_of(paper_id):
    """Fixed 20/80 split. Rules were tuned while looking at dev papers only."""
    return "dev" if int(hashlib.sha1(paper_id.encode()).hexdigest(), 16) % 5 == 0 else "test"


def heading_key(text):
    return norm_title(strip_number(text)[1])


def read_bookmarks(path, doc_title=""):
    """PDF outline as [{title, level (1-based), page (1-based)}], without the paper title."""
    doc = pdfium.PdfDocument(path)
    entries = []
    try:
        for mark in doc.get_toc():
            dest = mark.get_dest()
            index = dest.get_index() if dest else None
            title = clean_text(mark.get_title() or "").strip()
            if index is None or not heading_key(title):
                continue
            if doc_title and fuzz.ratio(norm_title(title), norm_title(doc_title)) >= 85:
                continue
            entries.append({"title": title, "level": mark.level + 1, "page": index + 1})
    finally:
        doc.close()
    if entries:
        base = min(e["level"] for e in entries)
        for e in entries:
            e["level"] = e["level"] - base + 1
    return entries


def match_headings(reference, found, threshold=90):
    """Greedy one-to-one matching. Returns [(ref_index, found_index)]."""
    scored = []
    for i, ref in enumerate(reference):
        key = heading_key(ref["title"])
        for j, item in enumerate(found):
            score = fuzz.ratio(key, heading_key(item["text"]))
            if score >= threshold:
                scored.append((-score, abs(ref.get("page", item["page"]) - item["page"]), i, j))
    pairs, used_ref, used_found = [], set(), set()
    for _, _, i, j in sorted(scored):
        if i not in used_ref and j not in used_found:
            pairs.append((i, j))
            used_ref.add(i)
            used_found.add(j)
    return pairs


def prf(matched, predicted, expected):
    precision = matched / predicted if predicted else 0.0
    recall = matched / expected if expected else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4)}


def dehyphenate(text):
    """Applied to every method alike, so reading-order scores compare order only."""
    return re.sub(r"([A-Za-z]{2,})-\n(?=[a-z])", r"\1", text)


def tokens(text):
    return norm_title(dehyphenate(clean_text(text))).split()


def jats_paragraphs(path):
    """Token lists of body paragraphs in publisher order, plus body section titles."""
    parser = etree.XMLParser(recover=True, resolve_entities=False, no_network=True)
    body = etree.parse(str(path), parser).getroot().find("body")
    if body is None:
        return [], []

    def inline_text(node):
        parts = [node.text or ""]
        for child in node:
            if isinstance(child.tag, str) and etree.QName(child).localname not in DROP_INLINE | SKIP_INSIDE:
                parts.append(inline_text(child))
            parts.append(child.tail or "")
        return "".join(parts)

    paragraphs, titles = [], []
    for node in body.iter("p", "title"):
        inside = {etree.QName(a).localname for a in node.iterancestors() if isinstance(a.tag, str)}
        if inside & SKIP_INSIDE:
            continue
        if node.tag == "p":
            words = tokens(inline_text(node))
            if len(words) >= SHINGLE:
                paragraphs.append(words)
        elif node.getparent().tag == "sec":
            title = " ".join(inline_text(node).split())
            if norm_title(title):
                titles.append(clean_text(title))
    return paragraphs, titles


def shingles(words):
    return [tuple(words[i:i + SHINGLE]) for i in range(len(words) - SHINGLE + 1)]


def longest_increasing(values):
    tails = []
    for value in values:
        k = bisect_left(tails, value)
        if k == len(tails):
            tails.append(value)
        else:
            tails[k] = value
    return len(tails)


def reading_order_scores(paragraphs, text):
    """(text recall, order score) of one extracted text against publisher paragraphs.

    recall  share of publisher 5-word sequences found intact. Interleaved columns,
            injected sidebar words and broken lines all lower it.
    order   share of anchor sequences (unique on both sides) that appear in the
            publisher's order: longest increasing subsequence / anchors.
    """
    words = tokens(text)
    positions = {}
    for i, gram in enumerate(shingles(words)):
        positions[gram] = -1 if gram in positions else i
    reference = [g for p in paragraphs for g in shingles(p)]
    if not reference:
        return None
    seen = {}
    for gram in reference:
        seen[gram] = seen.get(gram, 0) + 1
    recall = sum(g in positions for g in reference) / len(reference)
    anchors = [positions[g] for g in reference if seen[g] == 1 and positions.get(g, -1) >= 0]
    order = longest_increasing(anchors) / len(anchors) if anchors else 0.0
    return round(recall, 4), round(order, 4)


def on_page(title, page_text):
    """Is the heading text present in this page's raw text (independent of the layout engine)?"""
    needle = "".join(norm_title(strip_number(title)[1]).split())
    return needle in "".join(tokens(page_text))


def usable_bookmarks(bookmarks, raw_pages):
    """Split bookmarks into those whose text exists in the PDF and dangling ones.

    Some files carry bookmarks for an appendix that was published separately, or
    bookmarks holding LaTeX label names. They cannot be extracted by any method.
    """
    everything = "".join("".join(tokens(t)) for t in raw_pages)
    good, dangling = [], []
    for mark in bookmarks:
        needle = "".join(norm_title(strip_number(mark["title"])[1]).split())
        (good if needle in everything else dangling).append(mark)
    return good, dangling


def drop_unbookmarked_standard(bookmarks, found):
    """Templates often leave Abstract or References out of the outline. Such hits are not errors."""
    listed = {heading_key(m["title"]) for m in bookmarks}
    return [h for h in found if not (heading_key(h["text"]) in UNBOOKMARKED and heading_key(h["text"]) not in listed)]


def stream_pages(path):
    """Baseline A: text in the order the PDF file stores it (pypdfium2)."""
    doc = pdfium.PdfDocument(path)
    try:
        return [clean_text(doc[i].get_textpage().get_text_bounded().replace("\r\n", "\n").replace("\ufffe", "-\n")
                           .replace("\x02", "-\n")) for i in range(len(doc))]
    finally:
        doc.close()


def bookmark_order_scores(bookmarks, page_texts):
    """How many bookmarked headings survive intact on their page, and in the right order?"""
    positions, offset = [], 0
    normalized = [" " + " ".join(tokens(t)) + " " for t in page_texts]
    starts = []
    for text in normalized:
        starts.append(offset)
        offset += len(text)
    for mark in bookmarks:
        needle = " " + " ".join(norm_title(strip_number(mark["title"])[1]).split()) + " "
        page = mark["page"] - 1
        hits = [m.start() for m in re.finditer(f"(?={re.escape(needle)})", normalized[page])]
        if not hits:
            positions.append(None)
            continue
        # Prefer the first hit after the previous heading, else the first hit.
        previous = next((p for p in reversed(positions) if p is not None), -1)
        later = [h for h in hits if starts[page] + h > previous]
        positions.append(starts[page] + (later or hits)[0])
    found = [p for p in positions if p is not None]
    pairs = list(zip(found, found[1:]))
    return {"headings": len(bookmarks), "intact": len(found),
            "pairs": len(pairs), "pairs_in_order": sum(b > a for a, b in pairs)}
