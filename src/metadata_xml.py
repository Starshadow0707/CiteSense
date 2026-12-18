"""Crossref and JATS XML metadata parsing helpers shared by pool and collect steps."""
from lxml import etree

from common import squash


def parse_xml(path):
    """Parse an XML/JATS file safely with entity resolution and network disabled."""
    parser = etree.XMLParser(recover=True, resolve_entities=False, no_network=True)
    return etree.parse(str(path), parser).getroot()


def crossref_fields(path):
    """Extract canonical DOI, title, publication year, licence, and authors from Crossref XML."""
    root = parse_xml(path)
    article = root.find(".//{*}journal_article")
    title_el = article.find("{*}titles/{*}title") if article is not None else None
    authors = []
    for person in root.findall(".//{*}contributors/{*}person_name"):
        given = (person.findtext("{*}given_name") or "").strip()
        surname = (person.findtext("{*}surname") or "").strip()
        full = squash(f"{given} {surname}")
        if full:
            authors.append(full)
    lic = article.findtext(".//{*}license_ref") if article is not None else ""
    doi = article.findtext("{*}publisher_item/{*}identifier") if article is not None else ""
    year = article.findtext("{*}publication_date/{*}year") if article is not None else ""
    return {
        "doi": (doi or "").strip(),
        "title": squash("".join(title_el.itertext())) if title_el is not None else "",
        "year": (year or "").strip(),
        "licence_url": (lic or "").strip(),
        "authors": "; ".join(authors),
    }


def jats_fields(path):
    """Extract authors, keywords, reference count, and JATS pub-date year from JATS XML."""
    root = parse_xml(path)
    authors = []
    for person in root.findall(".//contrib[@contrib-type='author']/name"):
        given = person.findtext("given-names", "")
        surname = person.findtext("surname", "")
        full = squash(f"{given} {surname}")
        if full:
            authors.append(full)
    keywords = [squash("".join(k.itertext())) for k in root.findall(".//kwd")]
    keywords = [k for k in keywords if k]
    jats_year = (root.findtext(".//article-meta/pub-date/year", "") or "").strip()
    n_refs = len(root.findall(".//ref-list/ref"))
    return {
        "authors": "; ".join(authors),
        "keywords": "; ".join(keywords),
        "jats_year": jats_year,
        "n_references": n_refs,
    }
