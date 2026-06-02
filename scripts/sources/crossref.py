from __future__ import annotations

import json
from typing import Dict, List

from .common import attach_query, build_url, date_range, fetch_text, limited_queries


CROSSREF_API = "https://api.crossref.org/works"


def collect(profile, rows_per_query: int = 5, search_window: Dict[str, str] | None = None) -> List[Dict[str, object]]:
    records: List[Dict[str, object]] = []
    start_date, end_date = date_range(search_window)
    for query in limited_queries(profile.keyword_groups):
        params: Dict[str, object] = {"query": query, "rows": rows_per_query}
        filters = []
        if start_date:
            filters.append(f"from-pub-date:{start_date}")
        if end_date:
            filters.append(f"until-pub-date:{end_date}")
        if filters:
            params["filter"] = ",".join(filters)
        url = build_url(CROSSREF_API, params)
        records.extend(attach_query(parse_crossref_response(fetch_text(url)), query))
    return records


def parse_crossref_response(text: str) -> List[Dict[str, object]]:
    payload = json.loads(text)
    records = []
    for item in payload.get("message", {}).get("items", []):
        title = _first(item.get("title"))
        date_parts = item.get("issued", {}).get("date-parts", [[]])[0]
        year = str(date_parts[0]) if date_parts else ""
        doi = item.get("DOI", "")
        records.append(
            {
                "source": "crossref",
                "identifier": doi or item.get("URL", ""),
                "doi": doi,
                "title": title,
                "abstract": item.get("abstract", ""),
                "authors": [
                    " ".join(filter(None, [author.get("given", ""), author.get("family", "")])).strip()
                    for author in item.get("author", [])
                ],
                "url": item.get("URL", ""),
                "published_at": "-".join(str(part) for part in date_parts) if date_parts else "",
                "year": year,
                "venue": _first(item.get("container-title")),
                "publication_type": item.get("type", ""),
                "publisher": item.get("publisher", ""),
            }
        )
    return records


def _first(values) -> str:
    if isinstance(values, list) and values:
        return str(values[0])
    return ""
