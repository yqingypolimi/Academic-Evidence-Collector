from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Iterable, List
from urllib.parse import urlencode
from urllib.request import Request, urlopen


USER_AGENT = "academic-radar-collector/0.1 (mailto:unknown@example.com)"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def fetch_text(url: str, timeout: int = 20) -> str:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def build_url(base: str, params: Dict[str, object]) -> str:
    return f"{base}?{urlencode(params, doseq=True)}"


def limited_queries(keyword_groups: Dict[str, List[str]], limit: int = 12) -> List[str]:
    queries: List[str] = []
    for group_name in ["core", "expanded"]:
        for term in keyword_groups.get(group_name, []):
            queries.append(term)
            if len(queries) >= limit:
                return queries
    return queries


def attach_query(records: Iterable[Dict[str, object]], query: str) -> List[Dict[str, object]]:
    enriched = []
    for record in records:
        copy = dict(record)
        copy["query"] = query
        copy.setdefault("retrieved_at", utc_now())
        enriched.append(copy)
    return enriched


def date_range(search_window: Dict[str, str] | None) -> tuple[str, str]:
    if not search_window:
        return "", ""
    return search_window.get("start_date", ""), search_window.get("end_date", "")


def compact_date(value: str, suffix: str = "") -> str:
    if not value:
        return ""
    return value.replace("-", "") + suffix
