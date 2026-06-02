from __future__ import annotations

from typing import Dict, Iterable, List, Tuple

from . import crossref, openalex


def collect(profile, existing_records: Iterable[Dict[str, object]] | None = None) -> Tuple[List[Dict[str, object]], List[Dict[str, object]]]:
    seeds = _seed_records(profile)
    existing = list(existing_records or [])
    found: List[Dict[str, object]] = []
    missing: List[Dict[str, object]] = []
    for seed in seeds:
        seed_id = str(seed.get("seed_id", ""))
        kind = str(seed.get("kind", ""))
        value = str(seed.get("value", "")).strip()
        if not value:
            continue
        matched = _match_existing(seed_id, value, existing)
        if matched:
            found.extend(matched)
            continue
        if kind == "url":
            found.append(_record_from_url_seed(seed_id, value))
            continue
        lookup_records, errors = _lookup_title_seed(seed_id, value)
        if lookup_records:
            found.extend(lookup_records)
        else:
            missing.append(
                {
                    "seed_id": seed_id,
                    "kind": kind,
                    "value": value,
                    "status": "not_found",
                    "reason": "; ".join(errors) if errors else "No existing, CrossRef, or OpenAlex match.",
                }
            )
    return found, missing


def audit(profile, seed_records: Iterable[Dict[str, object]], missing: Iterable[Dict[str, object]]) -> List[Dict[str, object]]:
    seed_inputs = _seed_records(profile)
    found_records = list(seed_records)
    missing_records = list(missing)
    rows = []
    for seed in seed_inputs:
        seed_id = str(seed.get("seed_id", ""))
        value = str(seed.get("value", "")).strip()
        found = [record for record in found_records if str(record.get("seed_id", "")) == seed_id]
        missing_match = [record for record in missing_records if str(record.get("seed_id", "")) == seed_id]
        if found:
            rows.append(
                {
                    "seed_id": seed_id,
                    "kind": seed.get("kind", ""),
                    "value": value,
                    "status": "found",
                    "found_count": len(found),
                    "sources": ";".join(sorted({str(record.get("source", "")) for record in found})),
                    "reason": ";".join(sorted({str(record.get("seed_status", "")) for record in found})),
                }
            )
        elif missing_match:
            row = dict(missing_match[0])
            row["found_count"] = 0
            row["sources"] = ""
            rows.append(row)
        else:
            rows.append(
                {
                    "seed_id": seed_id,
                    "kind": seed.get("kind", ""),
                    "value": value,
                    "status": "not_checked",
                    "found_count": 0,
                    "sources": "",
                    "reason": "Seed was not processed.",
                }
            )
    return rows


def _seed_records(profile) -> List[Dict[str, object]]:
    raw = getattr(profile, "raw", {})
    seeds = raw.get("seed_records", [])
    if not isinstance(seeds, list):
        return []
    normalized = []
    for index, seed in enumerate(seeds, start=1):
        if isinstance(seed, dict):
            normalized.append(seed)
            continue
        text = str(seed)
        kind, separator, value = text.partition("::")
        if separator:
            normalized.append(
                {
                    "seed_id": f"seed_{index:03d}",
                    "kind": kind.strip(),
                    "value": value.strip(),
                }
            )
    return normalized


def _match_existing(seed_id: str, value: str, records: List[Dict[str, object]]) -> List[Dict[str, object]]:
    needle = _norm(value)
    matched = []
    for record in records:
        haystack = " ".join(str(record.get(key, "")) for key in ["title", "url", "doi", "identifier"])
        if needle and needle in _norm(haystack):
            copy = dict(record)
            copy["seed_id"] = seed_id
            copy["seed_status"] = "found_in_existing_records"
            matched.append(copy)
    return matched


def _record_from_url_seed(seed_id: str, url: str) -> Dict[str, object]:
    lower = url.lower()
    source = "manual_seed_url"
    publication_type = "manual-url"
    if "github.com" in lower:
        source = "github_seed_url"
        publication_type = "software-repository"
    elif "gitcode.com" in lower:
        source = "gitcode_seed_url"
        publication_type = "software-repository"
    return {
        "source": source,
        "identifier": url.rstrip("/").rsplit("/", 1)[-1],
        "title": url.rstrip("/").rsplit("/", 1)[-1],
        "abstract": "User-provided seed URL; metadata requires manual or direct repository review.",
        "authors": [],
        "url": url,
        "published_at": "",
        "publication_type": publication_type,
        "seed_id": seed_id,
        "seed_status": "manual_url_record",
    }


def _lookup_title_seed(seed_id: str, title: str) -> Tuple[List[Dict[str, object]], List[str]]:
    records: List[Dict[str, object]] = []
    errors: List[str] = []
    try:
        records.extend(
            _tag_seed_records(seed_id, crossref.collect(_SeedProfile(title), rows_per_query=5), "crossref_title_lookup")
        )
    except Exception as exc:
        errors.append(f"CrossRef lookup failed: {exc}")
    try:
        records.extend(
            _tag_seed_records(seed_id, openalex.collect(_SeedProfile(title), per_page=5), "openalex_title_lookup")
        )
    except Exception as exc:
        errors.append(f"OpenAlex lookup failed: {exc}")
    return _filter_title_matches(title, records), errors


def _tag_seed_records(seed_id: str, records: Iterable[Dict[str, object]], status: str) -> List[Dict[str, object]]:
    tagged = []
    for record in records:
        copy = dict(record)
        copy["seed_id"] = seed_id
        copy["seed_status"] = status
        tagged.append(copy)
    return tagged


def _filter_title_matches(title: str, records: Iterable[Dict[str, object]]) -> List[Dict[str, object]]:
    wanted = _norm(title)
    filtered = []
    for record in records:
        record_title = _norm(str(record.get("title", "")))
        if wanted in record_title or record_title in wanted:
            filtered.append(record)
    return filtered


def _norm(value: str) -> str:
    return " ".join(value.lower().replace("–", "-").replace("—", "-").split())


class _SeedProfile:
    def __init__(self, title: str):
        self.keyword_groups = {"core": [title], "expanded": []}
