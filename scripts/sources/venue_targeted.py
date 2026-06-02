from __future__ import annotations

from typing import Dict, Iterable, List, Tuple

from . import crossref, openalex


TARGET_VENUES: List[Tuple[str, List[str]]] = [
    (
        "AGU",
        [
            "water resources research",
            "geophysical research letters",
            "journal of geophysical research",
            "earth and space science",
        ],
    ),
    ("Wiley", ["water resources research"]),
    ("Elsevier", ["journal of hydrology", "water research", "environmental modelling & software"]),
    ("MDPI", ["hydrology", "water"]),
    ("Frontiers", ["frontiers in water", "frontiers in environmental science"]),
    ("HESS/GMD", ["hydrology and earth system sciences", "hess", "geoscientific model development", "gmd"]),
    (
        "Nature Portfolio",
        [
            "nature",
            "nature water",
            "nature communications",
            "npj natural hazards",
            "scientific reports",
            "communications earth & environment",
            "npj climate and atmospheric science",
        ],
    ),
]


def collect(profile, per_query: int = 5, search_window: Dict[str, str] | None = None) -> List[Dict[str, object]]:
    records: List[Dict[str, object]] = []
    records.extend(crossref.collect(profile, rows_per_query=per_query, search_window=search_window))
    records.extend(openalex.collect(profile, per_page=per_query, search_window=search_window))
    filtered = target_venue_filter(records)
    for record in filtered:
        record["source"] = f"venue_targeted_{record.get('source', '')}"
    return filtered


def target_venue_filter(records: Iterable[Dict[str, object]]) -> List[Dict[str, object]]:
    filtered = []
    for record in records:
        haystack = " ".join(
            str(record.get(key, "")) for key in ["venue", "publisher", "container_title", "source"]
        ).lower()
        group = _target_group(haystack)
        if group:
            copy = dict(record)
            copy["target_venue_group"] = group
            copy["target_venue_match"] = True
            filtered.append(copy)
    return filtered


def _target_group(text: str) -> str:
    for group, names in TARGET_VENUES:
        if any(name in text for name in names):
            return group
    return ""
