from __future__ import annotations

import json
from typing import Dict, List

from .common import attach_query, build_url, date_range, fetch_text, limited_queries


OPENALEX_API = "https://api.openalex.org/works"


def collect(profile, per_page: int = 5, search_window: Dict[str, str] | None = None) -> List[Dict[str, object]]:
    records: List[Dict[str, object]] = []
    start_date, end_date = date_range(search_window)
    for query in limited_queries(profile.keyword_groups):
        params: Dict[str, object] = {"search": query, "per-page": per_page}
        filters = []
        if start_date:
            filters.append(f"from_publication_date:{start_date}")
        if end_date:
            filters.append(f"to_publication_date:{end_date}")
        if filters:
            params["filter"] = ",".join(filters)
        url = build_url(OPENALEX_API, params)
        records.extend(attach_query(parse_openalex_response(fetch_text(url)), query))
    return records


def parse_openalex_response(text: str) -> List[Dict[str, object]]:
    payload = json.loads(text)
    records = []
    for item in payload.get("results", []):
        doi = (item.get("doi") or "").replace("https://doi.org/", "")
        records.append(
            {
                "source": "openalex",
                "identifier": item.get("id", ""),
                "doi": doi,
                "title": item.get("title", ""),
                "abstract": _abstract_from_inverted_index(item.get("abstract_inverted_index") or {}),
                "authors": [
                    authorship.get("author", {}).get("display_name", "")
                    for authorship in item.get("authorships", [])
                    if authorship.get("author", {}).get("display_name")
                ],
                "url": (item.get("primary_location") or {}).get("landing_page_url", "")
                or item.get("id", ""),
                "published_at": str(item.get("publication_year", "")),
                "year": str(item.get("publication_year", "")),
                "citation_count": item.get("cited_by_count", 0),
                "publication_type": item.get("type", ""),
                "venue": ((item.get("primary_location") or {}).get("source") or {}).get("display_name", ""),
            }
        )
    return records


def _abstract_from_inverted_index(index: Dict[str, List[int]]) -> str:
    positions = []
    for word, offsets in index.items():
        for offset in offsets:
            positions.append((offset, word))
    return " ".join(word for _offset, word in sorted(positions))
