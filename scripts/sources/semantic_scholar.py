from __future__ import annotations

import json
from typing import Dict, List

from .common import attach_query, build_url, date_range, fetch_text, limited_queries


SEMANTIC_SCHOLAR_API = "https://api.semanticscholar.org/graph/v1/paper/search"
FIELDS = (
    "paperId,title,abstract,url,year,citationCount,venue,publicationTypes,"
    "externalIds,authors"
)


def collect(profile, limit: int = 5, search_window: Dict[str, str] | None = None) -> List[Dict[str, object]]:
    records: List[Dict[str, object]] = []
    start_date, end_date = date_range(search_window)
    year_filter = _year_filter(start_date, end_date)
    for query in limited_queries(profile.keyword_groups):
        params: Dict[str, object] = {"query": query, "limit": limit, "fields": FIELDS}
        if year_filter:
            params["year"] = year_filter
        url = build_url(SEMANTIC_SCHOLAR_API, params)
        records.extend(attach_query(parse_semantic_scholar_response(fetch_text(url)), query))
    return records


def parse_semantic_scholar_response(text: str) -> List[Dict[str, object]]:
    payload = json.loads(text)
    records = []
    for item in payload.get("data", []):
        external_ids = item.get("externalIds") or {}
        publication_types = item.get("publicationTypes") or []
        records.append(
            {
                "source": "semantic_scholar",
                "identifier": item.get("paperId", ""),
                "doi": external_ids.get("DOI", ""),
                "title": item.get("title", ""),
                "abstract": item.get("abstract", "") or "",
                "authors": [author.get("name", "") for author in item.get("authors", [])],
                "url": item.get("url", ""),
                "published_at": str(item.get("year", "")),
                "year": str(item.get("year", "")),
                "citation_count": item.get("citationCount", 0),
                "venue": item.get("venue", ""),
                "publication_type": publication_types[0] if publication_types else "",
            }
        )
    return records


def _year_filter(start_date: str, end_date: str) -> str:
    start_year = start_date[:4] if start_date else ""
    end_year = end_date[:4] if end_date else ""
    if start_year and end_year:
        return f"{start_year}-{end_year}"
    return start_year or end_year
