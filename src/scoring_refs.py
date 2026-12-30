"""Compare parsed references with the publisher XML, field by field.

A field is scored only where the XML holds a value. Two figures are kept:
  all      every XML value
  printed  only XML values that appear in the entry as printed on the page; the
           citation style leaves some out (issue, publisher, short journal names),
           and no parser can read what is not there
"""
import re
import unicodedata

from rapidfuzz import fuzz

from common import norm_doi, norm_title

FIELDS = ("first_author", "authors", "year", "title", "container", "volume", "issue",
          "first_page", "last_page", "doi")


def key(text):
    """Letters and digits only, accents folded."""
    return norm_title(text).replace(" ", "")


def tex_free(text):
    """XML titles keep TeX braces and commands from the bibliography file."""
    text = re.sub(r"\\[a-zA-Z]+", " ", unicodedata.normalize("NFKC", text or ""))
    return re.sub(r"[{}$\\]", "", text)


def pair_score(ref, record):
    raw = key(record["raw"])
    title = key(tex_free(ref["title"]))
    score = 0.0
    if title:
        score += fuzz.partial_ratio(title, raw) if len(title) >= 8 else 100.0 * (title in raw)
    if ref["authors"] and key(ref["authors"][0]) in raw:
        score += 25
    if ref["year"] and ref["year"] in record["raw"]:
        score += 10
    if ref["doi"] and record["doi"] == norm_doi(ref["doi"]):
        score += 100
    return score


def match_references(reference, parsed):
    """Greedy one-to-one pairing [(ref_index, parsed_index)]."""
    scored = []
    for i, ref in enumerate(reference):
        for j, record in enumerate(parsed):
            score = pair_score(ref, record)
            if score >= 100:
                scored.append((-score, abs(i - j), i, j))
    pairs, used_ref, used_parsed = [], set(), set()
    for _, _, i, j in sorted(scored):
        if i not in used_ref and j not in used_parsed:
            pairs.append((i, j))
            used_ref.add(i)
            used_parsed.add(j)
    return pairs


def is_printed(field, value, raw_text):
    raw, plain = key(raw_text), raw_text.lower()
    if field == "authors":
        return all(key(v) in raw for v in value)
    if field == "doi":
        return norm_doi(value) in re.sub(r"\s", "", plain)
    if field in {"volume", "issue", "first_page", "last_page", "year"}:
        return bool(re.search(rf"(?<![\d.]){re.escape(value.lower())}(?![\d])", plain))
    return key(tex_free(value)) in raw


def agrees(field, expected, found):
    if field == "authors":
        return [key(a) for a in expected] == [key(a) for a in found]
    if field == "doi":
        return norm_doi(expected) == norm_doi(found)
    if field in {"title", "container"}:
        a, b = key(tex_free(expected)), key(found)
        return bool(b) and (a == b or fuzz.ratio(a, b) >= 95)
    if field == "first_author":
        return key(expected) == key(found)
    return expected.strip().lower().replace("\u2013", "-") == found.strip().lower().replace("\u2013", "-")


def field_values(ref, record):
    """{field: (xml_value, parsed_value)} for fields the XML provides."""
    values = {}
    # BibTeX "and others" reaches the XML as a person called "others".
    ref = dict(ref, authors=[a for a in ref["authors"] if a.lower() not in {"others", "et al.", "et al"}])
    for field in FIELDS:
        if field == "first_author":
            expected, found = (ref["authors"] or [""])[0], (record["authors"] or [""])[0]
        else:
            expected, found = ref[field], record[field]
        if expected:
            values[field] = (expected, found)
    return values
