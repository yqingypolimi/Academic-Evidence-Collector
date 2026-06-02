from __future__ import annotations

import json
from typing import Dict, List

from .common import attach_query, build_url, date_range, fetch_text, limited_queries


GITHUB_SEARCH_API = "https://api.github.com/search/repositories"


def collect(profile, per_page: int = 5, search_window: Dict[str, str] | None = None) -> List[Dict[str, object]]:
    records: List[Dict[str, object]] = []
    start_date, _end_date = date_range(search_window)
    for query in limited_queries(profile.keyword_groups):
        github_query = query
        if start_date:
            github_query = f"{query} pushed:>={start_date}"
        url = build_url(
            GITHUB_SEARCH_API,
            {"q": github_query, "sort": "updated", "order": "desc", "per_page": per_page},
        )
        records.extend(attach_query(parse_github_response(fetch_text(url)), query))
    return records


def parse_github_response(text: str) -> List[Dict[str, object]]:
    payload = json.loads(text)
    records = []
    for item in payload.get("items", []):
        records.append(
            {
                "source": "github",
                "identifier": item.get("full_name", ""),
                "title": item.get("full_name", ""),
                "abstract": item.get("description", "") or "",
                "authors": [item.get("owner", {}).get("login", "")] if item.get("owner") else [],
                "url": item.get("html_url", ""),
                "updated_at": item.get("updated_at", ""),
                "published_at": item.get("created_at", ""),
                "stars": item.get("stargazers_count", 0),
                "forks": item.get("forks_count", 0),
                "license": (item.get("license") or {}).get("spdx_id", ""),
                "topics": item.get("topics", []),
                "publication_type": "software-repository",
            }
        )
    return records
