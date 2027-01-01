"""Bibliography parsing: one record per entry, with fields and page references.

  reference section -> printed lines in reading order -> entries (hanging indent
  or paragraph gap) -> fields by citation style -> DOI checked against the link

Italics carry structure in every style used here: the journal, proceedings or
book name is set in italics, so it is used before punctuation heuristics.
"""
import re
import unicodedata
from collections import Counter
from urllib.parse import unquote

HEADING_RE = re.compile(r"^(?:\d+\.?\s+)?(references|bibliography)$", re.I)
END_RE = re.compile(r"^(?:[A-H]\.?\s+)?(appendix|appendices|supplement|supplementary|acknowledg|checklist)", re.I)
ITALIC_RE = re.compile(r"italic|oblique|ital(?![a-z])|-it\b|it$|cmti|sfti|slant|-mi$|medi?ital", re.I)
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s\"<>\u201d\u2019,]+", re.I)
URL_RE = re.compile(r"https?://[^\s\u201d<>]+", re.I)
YEAR = r"(?:1[89]\d\d|20\d\d)"
APA_RE = re.compile(rf"^(?P<authors>.{{2,900}}?)\s*\((?P<year>{YEAR}|n\.d\.|in press|accepted|forthcoming|submitted)[a-z]?(?:,[^)]{{0,30}})?\)[.,:]?\s*(?P<rest>.*)$")
DATE_RE = re.compile(rf"^(?P<authors>.{{2,900}}?\.)\s+(?P<year>{YEAR})[a-z]?\.\s+(?P<rest>.*)$")
PAGES = r"(?P<first>[eE]?\d+(?:\.\d+)?)(?:\s?[-\u2013]+\s?(?P<last>[eE]?\d+))?"
INITIALS = r"(?:[A-Z\u00c0-\u00de]\.[\s-]?)+"
# "Surname, F. M., Other, G., and Last, H." as used by the two column proceedings styles.
SURNAME = r"[^,.&()\"\u201c\u201d:]{1,40}?"
INITIAL_RUN = r"(?:[A-Z]\.(?:-[a-z]\.)?[\s-]*)+"
AUTHOR_LIST_RE = re.compile(rf"^(?:{SURNAME},\s+{INITIAL_RUN}(?:,\s*(?:and\s+|&\s*)?|and\s+|&\s*))*"
                            rf"{SURNAME},\s+{INITIAL_RUN}(?:et al\.\s*)?")
BACKREF_RE = re.compile(r"(?<=[.\]])(?:\s+\d{1,2}(?:,\s*\d{1,2})*)$")   # "cited on pages" numbers
MIN_PITCH_GAP = 1.22     # a gap this much larger than the line pitch separates entries


def clean_doi(text):
    match = DOI_RE.search(text)
    if not match:
        return ""
    doi = match.group(0).rstrip(".;:")
    while doi and doi[-1] in ")]}" and doi.count(doi[-1]) > doi.count({")": "(", "]": "[", "}": "{"}[doi[-1]]):
        doi = doi[:-1].rstrip(".")
    return doi.lower()


# ---------------------------------------------------------------- reference lines

def column_index(line, page):
    return int(bool(page["gutter"]) and line.x0 >= page["gutter"] - 2)


def page_lines(page):
    """Printed lines of one page as dicts, pieces on one baseline joined."""
    pieces = sorted((l for l in page["lines"] if l.region != "margin"),
                    key=lambda l: (column_index(l, page), l.top, l.x0))
    lines = []
    for piece in pieces:
        column = column_index(piece, page)
        last = lines[-1] if lines else None
        if last and last["column"] == column and \
                min(last["bottom"], piece.bottom) - max(last["top"], piece.top) > 0.5 * (piece.bottom - piece.top):
            parts = sorted(last["parts"] + [piece], key=lambda l: l.x0)
        else:
            parts = [piece]
            lines.append({})
        lines[-1].update(
            parts=parts, column=column, x0=min(p.x0 for p in parts), x1=max(p.x1 for p in parts),
            top=min(p.top for p in parts), bottom=max(p.bottom for p in parts),
            size=max(parts, key=lambda p: len(p.text)).size, bold=all(p.bold_share > 0.8 for p in parts),
            text=" ".join(p.text for p in parts), start=min(p.offset for p in parts),
            end=max(p.offset + len(p.text) for p in parts))
    return lines


def headingless_start(pages):
    """(page index, line index) where an unheaded bibliography starts, or None.

    Some PDFs print the entries with no "References" heading. The bibliography is
    then the longest tail of the document whose entries read "Name, ... (year)" or
    "Name. year." with at least three of them.
    """
    flat = [dict(line, page=n + 1, at=(n, i)) for n, lines in enumerate(pages) for i, line in enumerate(lines)]
    entries = split_entries(flat[-400:])
    good = [bool((APA_RE.match(t) or DATE_RE.match(t)) and len(t) < 900) for t in map(join_entry, entries)]
    start = None
    for i in range(len(entries) - 1, -1, -1):
        share = sum(good[i:]) / len(good[i:])
        if good[i] and share >= 0.85:
            start = i
        elif share < 0.6:
            break
    if start is None or sum(good[start:]) < 3:
        return None
    return entries[start][0]["at"]


def reference_lines(analysis):
    """Lines of the reference section in reading order, each tagged with its page."""
    pages = [page_lines(p) for p in analysis]
    start = None
    for number, lines in enumerate(pages):
        for i, line in enumerate(lines):
            if HEADING_RE.match(line["text"].strip()):
                start = (number, i, line)
    if start is None:
        found = headingless_start(pages)
        if found is None:
            return []
        number, first = found
        start = (number, first - 1, pages[number][first])
    number, index, heading = start
    collected, size = [], None
    for n in range(number, len(pages)):
        for line in pages[n][index + 1 if n == number else 0:]:
            text = line["text"].strip()
            if size is None:
                size = line["size"]
            if END_RE.match(text) and (line["bold"] or line["size"] > size + 0.5):
                return collected
            if line["size"] > size + 1.5 or (line["bold"] and line["size"] >= heading["size"] - 0.5 and len(text) < 60):
                return collected
            if line["size"] < size - 0.9:              # footnotes and page furniture
                continue
            collected.append(dict(line, page=n + 1))
    return collected


def split_entries(lines):
    """Group lines into entries by hanging indent, else by the gap between paragraphs."""
    if not lines:
        return []
    margins = {}
    for line in lines:
        key = (line["page"], line["column"])
        margins[key] = min(margins.get(key, 1e9), line["x0"])
    # A page or column that only holds continuation lines has no margin of its own.
    common = Counter()
    for key, margin in margins.items():
        common[(key[1], round(margin))] += 1
    for (page, column), margin in list(margins.items()):
        usual = [m for (c, m), _ in common.most_common() if c == column]
        if usual and margin - usual[0] > 6:
            margins[page, column] = usual[0]
    indents = [line["x0"] - margins[line["page"], line["column"]] for line in lines]
    hanging = sum(6 < d < 45 for d in indents) >= max(1, 0.2 * len(lines))
    gaps = [b["top"] - a["top"] for a, b in zip(lines, lines[1:])
            if (a["page"], a["column"]) == (b["page"], b["column"]) and b["top"] > a["top"]]
    pitch = sorted(gaps)[len(gaps) // 4] if gaps else 12.0
    entries, previous = [], None
    for line, indent in zip(lines, indents):
        same = previous and (previous["page"], previous["column"]) == (line["page"], line["column"])
        numbered = re.match(r"^\[\d{1,3}\]\s", line["text"])
        if previous is None or numbered:
            new = True
        elif hanging:
            new = indent <= 3.5
        elif same:
            new = line["top"] - previous["top"] > MIN_PITCH_GAP * pitch
        else:                                   # paragraph gap is invisible across a break
            new = bool(re.search(r"[.\d/]$", previous["text"])) and \
                bool(re.match(r"^[A-Z\u00c0-\u00de\"\u201c][^\s,]*,\s|^[a-z]{2,4}\s[A-Z]", line["text"]))
        if new:
            entries.append([line])
        else:
            entries[-1].append(line)
        previous = line
    return entries


def join_entry(lines):
    """Entry text with wrapped words, links and DOIs glued back together."""
    text = lines[0]["text"]
    for line in lines[1:]:
        piece = line["text"]
        tail = text.rsplit(None, 1)[-1]
        head = piece.split(None, 1)[0] if piece.split() else ""
        in_link = bool(re.search(r"https?:|doi\.org|doi:|\b10\.\d{4}", tail, re.I))
        if in_link and (tail[-1] in "/_-(=?&#%:" or
                        (tail[-1] in "." and head[:1].isdigit()) or
                        re.match(r"^[a-z0-9()._/\-]*[\d/_()][\w()._/\-]*\.?$", head)):
            text += piece
        elif len(tail) > 2 and tail.endswith("-") and tail[-2].isalpha() and piece[:1].islower():
            text = (text if "-" in tail[:-1] else text[:-1]) + piece
        elif len(tail) > 1 and tail.endswith("-") and tail[-2].isdigit() and piece[:1].isdigit():
            text += piece
        else:
            text += " " + piece
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text)).strip()


# ---------------------------------------------------------------- italics and links

def inside(box, line, slack=1.5):
    centre_x, centre_y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return line["x0"] - slack <= centre_x <= line["x1"] + slack and line["top"] - slack <= centre_y <= line["bottom"] + slack


def italic_runs(lines, structure):
    """Consecutive italic words of an entry, joined into phrases."""
    runs, current, broken = [], [], True
    for line in lines:
        words = sorted((w for w in structure[line["page"] - 1]["words"]
                        if inside((w[0], w[2], w[1], w[3]), line)), key=lambda w: w[0])
        for w in words:
            math_italic = any("\U0001d434" <= c <= "\U0001d467" or c == "\u210e" for c in w[6])
            if ITALIC_RE.search(w[5].split("+")[-1]) or (current and math_italic):
                current.append(unicodedata.normalize("NFKC", w[6]))
                broken = False
            elif not broken or current:
                if current:
                    runs.append(current)
                current, broken = [], True
    if current:
        runs.append(current)
    joined = []
    for run in runs:
        text = run[0]
        for word in run[1:]:
            text = text[:-1] + word if text.endswith("-") and word[:1].islower() else f"{text} {word}"
        joined.append(text)
    return joined


def entry_links(lines, structure):
    found = []
    for line in lines:
        for x0, top, x1, bottom, uri in structure[line["page"] - 1]["links"]:
            if inside((x0, top, x1, bottom), line) and uri not in found:
                found.append(uri)
    return found


# ---------------------------------------------------------------- fields

CAPITAL_PARTICLES = {"Da", "De", "Del", "Della", "Der", "Di", "Du", "La", "Le", "Van", "Von"}


def surname(name):
    """Family name from "Given M. Surname" or "Surname, Given"."""
    name = name.strip(" .,;&")
    if "," in name:
        return name.split(",")[0].strip()
    words = [w for w in name.split() if w.rstrip(".") not in {"Jr", "Sr", "II", "III", "IV"}]
    if not words:
        return ""
    start = len(words) - 1
    while start > 0 and words[start - 1] != "and" and (words[start - 1][:1].islower() or
                                                       (start > 1 and words[start - 1] in CAPITAL_PARTICLES)):
        start -= 1                                      # van den, de la, von, Di
    return " ".join(words[start:])


PARTICLES = r"(?:\s(?:an|de|da|del|der|den|di|le|la|van|von)\b\.?)*"


def split_authors(text, inverted=True):
    """Family names in printed order.

    ``inverted`` is true for styles that print "Family, Given", where a name
    without a comma is an organisation and is kept whole.
    """
    text = re.sub(r"\s*(?:,\s*)?(?:&\s*|\band\s+)?(?:\bet al\b|\bothers\b)\.?\s*$", "", text.strip().rstrip(","))
    text = re.sub(r"\[[^\]]*\]|\s*\([^)]*\)\.?", "", text).strip().rstrip(",")
    if not text:
        return []
    if inverted and (("," not in text and "&" not in text) or re.fullmatch(r"[^,&]+, (?:Inc|Ltd|LLC)\.?", text)):
        return [text.strip(" .") if text.endswith(".") and not text.endswith("Inc.") else text]
    # A spelled-out given name before the next author: "Liu, Yang, & Lapata, M."
    text = re.sub(r"(^|, |& )([^,&.]+), ([A-Z])[a-z]+(?=,\s*(?:&\s*)?[^,&]+,\s+[A-Z]\.)", r"\1\2, \3.", text)
    # Family name first for everyone: "Butler, K. T., Davies, D. W., & Walsh, A."
    pattern = (rf"([^,&]+?),\s+{INITIALS}{PARTICLES}(?:(?:,\s*)?(?:Jr|Sr|III|II)\.?)?"
               r"(?=\s*(?:,|&|\band\b|\u2026|\.\.\.|$))")
    closed = text + ("" if text.endswith(".") else ".")
    found = list(re.finditer(pattern, closed))
    mixed = re.match(rf"^[^,]+,\s+{INITIALS},\s+(?:and\s+)?{INITIALS}\s?[A-Z\u00c0-\u00de][a-z]", text)
    if found and not mixed and sum(len(m.group(0)) for m in found) >= 0.5 * len(text):
        names = [re.sub(r"^(?:\s|&|and\b|\.\.\.|\u2026|\.)+", "", m.group(1)).strip() for m in found]
        return [n for n in names if n]
    parts = [p for p in re.split(r",?\s+and\s+|,?\s*&\s*|;\s*|,\s+", text) if p.strip(" .")]
    family_first = len(parts) >= 2 and re.match(r"^[^\s,]+(?:\s[^\s,]+){0,3},", text) and \
        (inverted or re.fullmatch(rf"[A-Z][\w'\u2019-]+(?:\s[A-Z]\.?)*|{INITIAL_RUN}", parts[1].strip()))
    if family_first:
        # "Surname, Given, Given Surname, and Given Surname": only the first is inverted.
        first, rest = parts[0], parts[2:]
        if len(parts) > 2 and re.fullmatch(r"(?:Jr|Sr|III|II)\.?", parts[2]):
            rest = parts[3:]
        return [n for n in [first.strip()] + [surname(p) for p in rest] if n]
    if len(parts) == 1 and inverted:
        return [parts[0].strip(" .")]
    return [n for n in (surname(p) for p in parts) if n]


def sentences(text):
    """Split at full stops that end a sentence, not at initials or abbreviations."""
    pieces, last = [], 0
    for match in re.finditer(r"(?<![\s.][A-Z])(?<!^[A-Z])(?<!\bvs)(?<!\be\.g)(?<!\bi\.e)(?<!\bet al)(?<!\bvol)(?<!\bpp)[.?!]\s+(?=[\"\u201cA-Z0-9(])", text):
        end = match.start() + (0 if text[match.start()] == "." else 1)
        pieces.append(text[last:end].strip())
        last = match.end()
    pieces.append(text[last:].strip())
    return [p for p in pieces if p]


def strip_tail(rest):
    """Remove links, DOI labels, ISBNs and access notes so they are not read as venue or pages."""
    rest = re.split(r"(?:\bdoi:\s*|\bURL\b|\bRetrieved (?:from|\w+ \d)|https?://)", rest, maxsplit=1, flags=re.I)[0]
    rest = re.sub(r"\bISBN(?:-1[03])?:?\s*[\dXx-]{10,17}\b", "", rest, flags=re.I)
    return rest.strip(" ,;:")


def clean_field(text):
    text = re.sub(r"\s+", " ", text or "").strip(" ,;:\"\u201c\u201d")
    return text[:-1].strip(" \"\u201c\u201d") if text.endswith(".") and not re.search(r"\b[A-Z]\.$", text) else text


def locate_italic(rest, runs):
    """(position, run) of each italic phrase inside the text after authors and year."""
    found = []
    for run in runs:
        key = run.strip(" ,.;:")
        if key.count("(") != key.count(")") or (key.startswith("(") and key.endswith(")")):
            key = key.strip(" ,.;:()")
        if len(key) < 2 or re.fullmatch(r"[\d()\s,.-]+", key) or key.lower() in {"et al", "in"}:
            continue
        position = rest.find(key)
        if position >= 0:
            found.append((position, key))
    return sorted(found)


def volume_issue_pages(tail, fields):
    """Read "5(45), 1234-1240", "43 (6):1055-60", "volume 97, pp. 1-10" and similar."""
    text = tail.strip(" ,.;:")
    spanned = re.match(r"^(\d+\s?[-\u2013]\s?\d+)\s*,\s*(?=[eE]?\d)", text)
    if spanned:                                      # a combined volume: "424-425, 264-277"
        fields["volume"] = spanned.group(1).replace("\u2013", "-")
        text = text[spanned.end():]
    words = re.search(r"\bvol(?:ume|\.)\s*(\d+)", text, re.I)
    if words:
        fields["volume"] = words.group(1)
    paged = re.search(r"\b(?:pp\.?|pages?|p\.)\s*" + PAGES, text, re.I)
    number = re.match(r"^(?:Vol\.?\s*)?(\d+)(?:\s*\(([^)]{1,20})\))?", text)
    if number and re.match(r"^\d+\s*[-\u2013]", text):      # a page range, not a volume
        number = None
    if number and re.match(r"(?:Vol|pp)\b", number.group(2) or ""):    # "2004 (Vol. 2, ...)"
        number = None
    if number:
        fields["volume"] = number.group(1)
        fields["issue"] = (number.group(2) or "").replace("\u2013", "-")
    if not paged:
        after = text[number.end():] if number else text
        paged = re.search(r"(?:^|[,:]\s*)" + PAGES + r"(?=\s*(?:[.,;)]|$))", after)
        if paged and re.fullmatch(YEAR, paged.group("first")) and not paged.group("last"):
            paged = None
    if not paged and number:                         # article number: "383(6687), eabg0818", "46(3), R1", "4, e2579v1"
        article = re.match(r"^\s*[,:]\s*([A-Za-z]{1,6}\d+(?:v\d+)?|\d{3,})(?=\s*(?:[.,;]|$))", text[number.end():])
        if article and not re.fullmatch(YEAR, article.group(1)):
            fields["first_page"] = article.group(1)
    if paged:
        first, last = paged.group("first"), paged.group("last") or ""
        if last and last.isdigit() and first.isdigit() and len(last) < len(first):
            last = first[:len(first) - len(last)] + last          # 1055-60 -> 1055-1060
        fields["first_page"], fields["last_page"] = first, last


def title_and_venue(rest, runs, fields):
    """Fill title, container, volume, issue and pages from the text after authors and year."""
    body = strip_tail(rest)
    italic = locate_italic(body, runs)
    quoted = re.match(r"^\s*[\"\u201c\u201d](.+?)[.,?!]?[\"\u201d]\s*(.*)$", body)
    if quoted:                                                     # Chicago article or chapter
        title, after = quoted.group(1), quoted.group(2)
        start = body.find(after)
        venue = next((run for pos, run in italic if pos >= start), "")
        if not venue:
            match = re.match(r"^(?:In\s+)?([^\d]+?)(?=\s+\d|,\s*(?:edited|\d)|\.\s|$)", after)
            venue = match.group(1) if match else ""
        if venue and venue in after:
            after = after[after.find(venue) + len(venue):]
    elif italic and italic[0][0] <= 1:                             # book, software or report
        title, after, venue = italic[0][1], body[italic[0][0] + len(italic[0][1]):], ""
        after = re.sub(r"^\s*(\([^)]*\))?\s*(\[[^\]]*\])?[.,]?\s*", "", after)
    else:
        later = [(pos, run) for pos, run in italic if pos > 8]
        before = body[:later[0][0]] if later else ""
        if later and re.search(r"(?:[.?!][\s\"\u201d]*|\bIn\b.{0,220})$", before):
            position, venue = later[0]
            title = re.split(r"(?<=[.?!])\s+In\b|\s+In:\s|(?<=[.?!])\s+In$", before)[0]
            title = re.sub(r"[.\s]+In(?:\s.{0,80})?$", "", title).strip()
            after = body[position + len(venue):]
        else:                                                      # no italics to lean on
            parts = sentences(body)
            title = parts[0] if parts else ""
            remainder = body[len(title):].lstrip(" .")
            edited = re.match(r"^In\b.{0,220}?\((?:Eds?|eds?)\.?\),?\s*([^(]+?)(?=\s*\(|\.\s|$)", remainder)
            match = edited or re.match(
                r"^(?:In:?\s+)?([^\d]+?)(?=,\s*(?:\d|volume|vol\.|pp|pages)|\.\s|$|\s+\d)", remainder)
            venue = match.group(1) if match else remainder
            after = remainder[match.end(1):] if match else ""
    title = re.sub(r"\s*\[[^\]]*\]\s*$", "", title)
    title = re.sub(r"\s*\((?:Version|Vers\.|Vol\.)[^)]*\)\s*$", "", title)
    fields["title"], fields["container"] = clean_field(title), clean_field(venue)
    numbered = re.match(r"^(.*?),\s*(\d+)$", venue or "")      # italics that run on into the volume
    if numbered:
        venue, after = numbered.group(1), numbered.group(2) + after
        fields["container"] = clean_field(venue)
    after = re.sub(r"^\s*\((?!pp?\.|[Vv]ol)[^)\d][^)]*\)", "", after)          # "(IJDKP), 6(6)"
    after = re.sub(r"^[\s.,;:]+", "", after)
    volume_issue_pages(after, fields)
    preprint = re.search(r"\babs/\d{4}\.\d{4,5}", after)
    if preprint:
        fields["volume"] = preprint.group(0)
    lone = fields["volume"] and not fields["issue"] and not fields["first_page"]
    if lone and fields["container"].startswith("Proc") and re.match(rf"^{fields['volume']}\s*(?:[.]|$)", after):
        fields["first_page"], fields["volume"] = fields["volume"], ""      # "Proc. ..., 4819."
    if not fields["first_page"]:
        volume_issue_pages_loose(after, fields)


def volume_issue_pages_loose(after, fields):
    """Chicago puts the publisher between issue and pages: "48 (3). Springer: 493-531"."""
    match = re.search(r":\s*" + PAGES + r"\s*(?:[.,;]|$)", after)
    if match and not re.fullmatch(YEAR, match.group("first")):
        first, last = match.group("first"), match.group("last") or ""
        if last and last.isdigit() and first.isdigit() and len(last) < len(first):
            last = first[:len(first) - len(last)] + last
        fields["first_page"], fields["last_page"] = first, last


def trailing_year(rest):
    """Year printed near the end of an entry, and the entry text without it."""
    years = re.findall(rf"(?<![\d/.\-]){YEAR}(?=[a-z]?\b)(?![\d/\-]|\.\d)", strip_tail(rest))
    if not years:
        return "", rest
    return years[-1], re.sub(rf"[,(]?\s*(?:\b[A-Z][a-z]{{2,8}}\.?\s+)?\b{years[-1]}[a-z]?\)?(?=[.:]|$)", "", rest)


def parse_entry(raw, runs=(), links=()):
    """Fields of one reference string. Unknown fields stay empty."""
    fields = dict.fromkeys(("year", "title", "container", "volume", "issue", "first_page",
                            "last_page", "doi", "doi_source", "url"), "")
    fields["authors"] = []
    body = BACKREF_RE.sub("", re.sub(r"^\[\d{1,3}\]\s*", "", raw))

    linked = next((clean_doi(unquote(u)) for u in links if "doi" in u.lower() and clean_doi(unquote(u))), "")
    printed = clean_doi(body)
    fields["doi"] = linked or printed
    fields["doi_source"] = "link" if linked else "text" if printed else ""
    urls = [u.rstrip(".") for u in links if u.startswith("http") and "doi.org" not in u]
    printed_urls = [u.rstrip(".,;") for u in URL_RE.findall(body) if "doi.org" not in u]
    fields["url"] = (urls or printed_urls or [""])[0]

    apa, dated = APA_RE.match(body), DATE_RE.match(body)
    if apa and (re.search(r"[\u201c\u201d]", apa.group("authors")) or re.match(r"\s*:", body[apa.end("year") + 1:])):
        apa = None                                         # "371(1987):20120375" is a volume
    listed = AUTHOR_LIST_RE.match(body)
    if apa and not re.search(r"(?:\b[a-z]{4,}\b[\s,:]+){3}", apa.group("authors")):
        listed = None                      # names only before "(year)": the author-year reading
    if listed and re.match(rf"\s*(?:\(|{YEAR}|[,&]|and\s|[A-Z]\.|$)", body[listed.end():]):
        listed = None                                      # the list goes on, or a year follows
    if listed and listed.group(0).count(".") >= 1 and len(re.findall(rf"{SURNAME},\s+{INITIAL_RUN}", listed.group(0))) == 1 \
            and re.match(r"^[A-Z][\w'\u2019-]+\s+(?:[A-Z]\.\s+)*[A-Z][\w'\u2019-]+,", listed.group(0)):
        listed = None                    # "Given Family, N. Next Author": initials of the second name
    quoted = re.match(r"^(?P<authors>[^\u201c\u201d\"]{3,600}?)[,.]?\s*[\u201c\u201d\"](?=\w)", body)
    if quoted and re.search(rf"{YEAR}", quoted.group("authors")):
        quoted = None
    if listed:
        style, authors, rest = "year-last", listed.group(0), body[listed.end():]
        year, rest = trailing_year(rest)
    elif quoted:
        style, authors, rest = "year-last", quoted.group("authors"), body[len(quoted.group(0)) - 1:]
        year, rest = trailing_year(rest)
    elif apa and (not dated or len(apa.group("authors")) <= len(dated.group("authors"))):
        style, authors, year, rest = "apa", apa.group("authors"), apa.group("year"), apa.group("rest")
    elif dated:
        style, authors, year, rest = "author-date", dated.group("authors"), dated.group("year"), dated.group("rest")
    else:
        style = "year-last"
        parts = sentences(body)
        authors = parts[0] if parts else ""
        year, rest = trailing_year(body[body.find(authors) + len(authors):].lstrip(" ."))
    fields["year"] = year if year[:1].isdigit() else ""
    authors = authors.strip()
    if authors.endswith(".") and not re.search(r"\b[A-Z]\.$", authors):
        authors = authors[:-1]
    fields["authors"] = split_authors(authors, inverted=style != "year-last")
    nameless = style == "apa" and "," not in authors and re.match(r"^(?:In\s|Retrieved\b|https?:|$)", rest)
    if nameless:                       # APA without an author prints the title in that place
        fields["authors"] = []
        title_and_venue("", list(runs), fields)
        fields["title"] = authors
        fields["container"] = clean_field(re.split(r"\.\s|\s\(|https?:", rest)[0][3:]) if rest.startswith("In ") else ""
    else:
        title_and_venue(rest, list(runs), fields)
    fields["style"] = style
    return fields


def document_references(analysis, structure):
    """All references of one paper in printed order, each tied to its page text."""
    records = []
    for index, lines in enumerate(split_entries(reference_lines(analysis)), 1):
        raw = join_entry(lines)
        if len(raw) < 20:
            continue
        links = entry_links(lines, structure)
        spans = []
        for line in lines:
            box = [line["x0"], line["top"], line["x1"], line["bottom"]]
            if spans and spans[-1]["page"] == line["page"]:
                span = spans[-1]
                span["start"], span["end"] = min(span["start"], line["start"]), max(span["end"], line["end"])
                span["bbox"] = [min(span["bbox"][0], box[0]), min(span["bbox"][1], box[1]),
                                max(span["bbox"][2], box[2]), max(span["bbox"][3], box[3])]
            else:
                spans.append({"page": line["page"], "start": line["start"], "end": line["end"], "bbox": box})
        for span in spans:
            span["bbox"] = [round(v, 1) for v in span["bbox"]]
        record = {"index": len(records) + 1, "page": lines[0]["page"], "spans": spans, "raw": raw}
        record.update(parse_entry(raw, italic_runs(lines, structure), links))
        records.append(record)
    # Appendix text that follows without a heading has no year, link or initials.
    while records and not (records[-1]["year"] or records[-1]["doi"] or records[-1]["url"]
                           or re.search(r"\b[A-Z]\.", records[-1]["raw"])):
        records.pop()
    return records
