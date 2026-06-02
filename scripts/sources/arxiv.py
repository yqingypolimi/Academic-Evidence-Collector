from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Dict, List

from .common import attach_query, build_url, compact_date, date_range, fetch_text, limited_queries


ARXIV_API = "https://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"


def collect(profile, max_results_per_query: int = 5, search_window: Dict[str, str] | None = None) -> List[Dict[str, object]]:
    records: List[Dict[str, object]] = []
    start_date, end_date = date_range(search_window)
    submitted_range = ""
    if start_date and end_date:
        submitted_range = (
            f" AND submittedDate:[{compact_date(start_date, '0000')} TO "
            f"{compact_date(end_date, '2359')}]"
        )
    for query in limited_queries(profile.keyword_groups):
        url = build_url(
            ARXIV_API,
            {
                "search_query": f'all:"{query}"{submitted_range}',
                "start": 0,
                "max_results": max_results_per_query,
                "sortBy": "submittedDate",
                "sortOrder": "descending",
            },
        )
        records.extend(attach_query(parse_arxiv_feed(fetch_text(url)), query))
    return records


def parse_arxiv_feed(xml_text: str) -> List[Dict[str, object]]:
    root = ET.fromstring(xml_text)
    records = []
    for entry in root.findall(f"{ATOM}entry"):
        identifier_url = _text(entry, f"{ATOM}id")
        title = _clean(_text(entry, f"{ATOM}title"))
        abstract = _clean(_text(entry, f"{ATOM}summary"))
        authors = [_text(author, f"{ATOM}name") for author in entry.findall(f"{ATOM}author")]
        alternate_url = identifier_url
        for link in entry.findall(f"{ATOM}link"):
            if link.attrib.get("rel") == "alternate" and link.attrib.get("href"):
                alternate_url = link.attrib["href"]
        records.append(
            {
                "source": "arxiv",
                "identifier": _arxiv_id(identifier_url),
                "title": title,
                "abstract": abstract,
                "authors": [author for author in authors if author],
                "url": alternate_url,
                "published_at": _text(entry, f"{ATOM}published")[:10],
                "updated_at": _text(entry, f"{ATOM}updated")[:10],
                "categories": [
                    category.attrib.get("term", "")
                    for category in entry.findall(f"{ATOM}category")
                    if category.attrib.get("term")
                ],
                "publication_type": "preprint",
            }
        )
    return records


def _text(element: ET.Element, path: str) -> str:
    child = element.find(path)
    return child.text.strip() if child is not None and child.text else ""


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _arxiv_id(url: str) -> str:
    return url.rstrip("/").rsplit("/", 1)[-1]
