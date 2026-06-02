from __future__ import annotations

import json
from typing import Dict, List

from .common import attach_query, build_url, date_range, fetch_text, limited_queries


ZENODO_API = "https://zenodo.org/api/records"


def collect(profile, size: int = 5, search_window: Dict[str, str] | None = None) -> List[Dict[str, object]]:
    records: List[Dict[str, object]] = []
    start_date, end_date = date_range(search_window)
    for query in limited_queries(profile.keyword_groups):
        window_query = query
        if start_date and end_date:
            window_query = f"{query} created:[{start_date} TO {end_date}]"
        url = build_url(ZENODO_API, {"q": window_query, "size": size, "sort": "mostrecent"})
        records.extend(attach_query(parse_zenodo_response(fetch_text(url)), query))
    return records


def parse_zenodo_response(text: str) -> List[Dict[str, object]]:
    payload = json.loads(text)
    records = []
    for item in payload.get("hits", {}).get("hits", []):
        metadata = item.get("metadata", {})
        records.append(
            {
                "source": "zenodo",
                "identifier": str(item.get("id", "")),
                "doi": item.get("doi", ""),
                "title": item.get("title") or metadata.get("title", ""),
                "abstract": metadata.get("description", ""),
                "authors": [creator.get("name", "") for creator in metadata.get("creators", [])],
                "url": item.get("links", {}).get("html", ""),
                "published_at": metadata.get("publication_date", ""),
                "resource_type": (metadata.get("resource_type") or {}).get("type", ""),
                "publisher": metadata.get("publisher", ""),
            }
        )
    return records
