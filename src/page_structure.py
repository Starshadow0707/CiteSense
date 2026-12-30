"""Page geometry needed for tables and references, cached per PDF.

The Week 2 word cache keeps only size and boldness. Tables also need ruling lines,
and references need the font name (italics mark the journal or book) and the link
annotations (the clickable DOI is complete even when the printed one is wrapped).
"""
import pickle

import pdfplumber
import pypdfium2 as pdfium

from common import CACHE
from pdf_layout import clean_text, repair_glyphs

STRUCTURE_CACHE = CACHE / "structure"
CACHE_VERSION = 5
MIN_RULE_WIDTH = 20.0


# TeX math fonts without a Unicode map decode into look-alike ASCII characters.
# None of the ASCII characters on the left exists in these fonts, so the swap is safe.
MATH_REPAIRS = {
    "CMMI": {"=": "/", ":": ".", ";": ","},
    "CMSY": {"p": "\u221a", "!": "\u2192", '"': "\u2191", "#": "\u2193", "h": "\u27e8", "i": "\u27e9"},
}


def repair_math(raw, chars):
    """Correct slash, period, comma and root sign taken from TeX math fonts."""
    if not any(tag in c["fontname"] for c in chars for tag in MATH_REPAIRS):
        return raw
    if len(raw) != len(chars):              # characters and text must line up one to one
        return raw
    return "".join(next((table.get(printed, printed) for tag, table in MATH_REPAIRS.items()
                         if tag in c["fontname"]), printed) for printed, c in zip(raw, chars))


def read_structure(path, key):
    """Return one dict per page: width, height, words, hrules, vrules, links.

    words  : (x0, x1, top, bottom, size, fontname, text)
    hrules : (x0, x1, top, linewidth), sorted top to bottom
    vrules : (x, top, bottom)
    links  : (x0, top, x1, bottom, uri)
    drawings: (x0, top, x1, bottom) of curves and images; plots have many, tables none
    """
    cache = STRUCTURE_CACHE / f"{key}.v{CACHE_VERSION}.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    pages = []
    second = pdfium.PdfDocument(path)
    with pdfplumber.open(path) as doc:
        for number, page in enumerate(doc.pages):
            width, height = float(page.width), float(page.height)
            words = []
            for word in page.extract_words(x_tolerance_ratio=0.16, return_chars=True,
                                           extra_attrs=["fontname"]):
                chars = word["chars"]
                if not all(c.get("upright", True) for c in chars):
                    continue
                if word["x1"] < 0 or word["x0"] > width or word["bottom"] < 0 or word["top"] > height:
                    continue
                raw = word["text"]
                if "(cid:" in raw:
                    raw = repair_glyphs(word, second[number].get_textpage(), height)
                raw = repair_math(raw, chars)
                sizes = sorted(c["size"] for c in chars)
                words.append((round(word["x0"], 2), round(word["x1"], 2), round(word["top"], 2),
                              round(word["bottom"], 2), round(sizes[len(sizes) // 2], 1),
                              word["fontname"], clean_text(raw)))
            hrules, vrules = [], []
            for shape in page.lines + page.rects:
                w, h = shape["x1"] - shape["x0"], shape["bottom"] - shape["top"]
                if h < 1.6 and w >= MIN_RULE_WIDTH:
                    thickness = shape.get("linewidth") or h
                    hrules.append((round(shape["x0"], 1), round(shape["x1"], 1),
                                   round(shape["top"], 1), round(max(thickness, h), 2)))
                elif w < 1.6 and h >= 6:
                    vrules.append((round(shape["x0"], 1), round(shape["top"], 1), round(shape["bottom"], 1)))
            links = [(round(a["x0"], 1), round(a["top"], 1), round(a["x1"], 1), round(a["bottom"], 1), a["uri"])
                     for a in page.hyperlinks if a.get("uri")]
            drawings = [(round(d["x0"], 1), round(d["top"], 1), round(d["x1"], 1), round(d["bottom"], 1))
                        for d in page.curves + page.images]
            pages.append({"width": width, "height": height, "words": words,
                          "hrules": sorted(hrules, key=lambda r: (r[2], r[0])),
                          "vrules": sorted(vrules), "links": links, "drawings": drawings})
            page.close()
    second.close()
    cache.parent.mkdir(parents=True, exist_ok=True)
    temp = cache.with_suffix(".tmp")
    temp.write_bytes(pickle.dumps(pages))
    temp.replace(cache)
    return pages
