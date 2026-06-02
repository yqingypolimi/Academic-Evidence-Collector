from __future__ import annotations

import csv
import html
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Tuple


def write_jsonl(records: Iterable[Dict[str, object]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> List[Dict[str, object]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def normalize_records(raw_records: Iterable[Dict[str, object]]) -> List[Dict[str, object]]:
    items = []
    for index, record in enumerate(raw_records, start=1):
        source = str(record.get("source", ""))
        item_type = _item_type(source)
        title = str(record.get("title", "")).strip()
        identifier = str(record.get("doi") or record.get("identifier") or record.get("url") or title)
        items.append(
            {
                "item_id": f"{item_type}_{index:04d}",
                "item_type": item_type,
                "title_or_name": title,
                "abstract": str(record.get("abstract", "")),
                "source": source,
                "url": str(record.get("url", "")),
                "doi_or_identifier": identifier,
                "year": _year(record),
                "authors": record.get("authors", []),
                "raw_sources": [record],
                "seed_id": str(record.get("seed_id", "")),
                "seed_status": str(record.get("seed_status", "")),
            }
        )
    return items


def filter_items_by_profile(items: Iterable[Dict[str, object]], profile) -> List[Dict[str, object]]:
    start_year = _profile_start_year(profile)
    filtered = []
    for item in items:
        year_text = str(item.get("year", ""))
        if not year_text:
            filtered.append(item)
            continue
        try:
            year = int(year_text)
        except ValueError:
            filtered.append(item)
            continue
        if start_year is None or year >= start_year:
            filtered.append(item)
    return filtered


def deduplicate_items(items: Iterable[Dict[str, object]]) -> List[Dict[str, object]]:
    merged: Dict[str, Dict[str, object]] = {}
    title_index: Dict[str, str] = {}
    for item in items:
        key = _dedup_key(item)
        title_key = _title_key(item)
        if item.get("item_type") != "repository" and title_key and title_key in title_index:
            key = title_index[title_key]
        if key not in merged:
            merged[key] = dict(item)
            if title_key:
                title_index[title_key] = key
        else:
            merged[key]["raw_sources"].extend(item.get("raw_sources", []))
            sources = {merged[key]["source"], item["source"]}
            merged[key]["source"] = "+".join(sorted(source for source in sources if source))
            if not merged[key].get("url") and item.get("url"):
                merged[key]["url"] = item["url"]
            if not merged[key].get("doi_or_identifier") and item.get("doi_or_identifier"):
                merged[key]["doi_or_identifier"] = item["doi_or_identifier"]
            _merge_seed_metadata(merged[key], item)
    return list(merged.values())


def score_items(items: Iterable[Dict[str, object]], profile) -> List[Dict[str, object]]:
    scored = []
    for item in items:
        text = " ".join(
            [
                str(item.get("title_or_name", "")),
                str(item.get("abstract", "")),
            ]
        ).lower()
        topic_score, topic_note = _topic_score(text, profile)
        method_score, method_note = _method_score(text)
        reliability_score, reliability_note = _reliability_score(item)
        timeliness_score, timeliness_note = _timeliness_score(item)
        impact_score, impact_note = _impact_score(item)
        total = topic_score + method_score + reliability_score + timeliness_score + impact_score
        copy = dict(item)
        copy["score"] = min(total, 100)
        copy["score_notes"] = {
            "topic_relevance": topic_note,
            "methodological_usefulness": method_note,
            "source_reliability": reliability_note,
            "timeliness": timeliness_note,
            "academic_or_software_impact": impact_note,
        }
        scored.append(copy)
    return sorted(scored, key=lambda item: item["score"], reverse=True)


def enrich_items_for_review(
    items: Iterable[Dict[str, object]], profile, run_timestamp: str
) -> List[Dict[str, object]]:
    enriched = []
    for item in items:
        copy = dict(item)
        status, status_note = classify_publication_status(copy)
        digest = build_article_digest(copy)
        copy["publication_status"] = status
        copy["publication_status_note"] = status_note
        quality = assess_source_quality(copy)
        copy["article_digest"] = digest
        copy["source_quality"] = quality
        copy["evidence_basis"] = digest["evidence_basis"]
        copy["venue"] = _first_raw_value(copy, ["venue", "host_venue", "publisher"])
        copy["raw_source_count"] = len(copy.get("raw_sources", []))
        copy.setdefault("first_seen_at", run_timestamp)
        copy["last_seen_at"] = run_timestamp
        copy.setdefault("decision", "maybe")
        copy.setdefault("review_note", "")
        enriched.append(copy)
    return enriched


def classify_publication_status(item: Dict[str, object]) -> Tuple[str, str]:
    item_type = str(item.get("item_type", ""))
    raw_sources = item.get("raw_sources", [])
    raw_types = {
        str(raw.get("publication_type") or raw.get("work_type") or raw.get("resource_type") or "").lower()
        for raw in raw_sources
    }
    sources = {str(raw.get("source", "")).lower() for raw in raw_sources}
    venue = _first_raw_value(item, ["venue", "container_title", "host_venue", "publisher"]).lower()
    url = str(item.get("url", "")).lower()

    if item_type == "repository" or "github" in sources or "gitcode" in sources:
        return "software_repository", "Git/GitHub source classified as software repository."
    if "arxiv" in sources or "arxiv.org" in venue or "arxiv.org" in url:
        return "preprint", "arXiv source classified as preprint."
    if any(value in raw_types for value in ["journal-article", "article"]):
        return "peer_reviewed_journal_article", "Publisher metadata reports journal article."
    if any(value in raw_types for value in ["proceedings-article", "conference-paper"]):
        return "conference_paper", "Publisher metadata reports proceedings/conference article."
    if any(value in raw_types for value in ["posted-content", "preprint"]):
        return "preprint", "Publisher metadata reports posted content or preprint."
    if "abstract" in venue or "egu" in venue and "egusphere" not in venue:
        return "conference_abstract", "Venue metadata suggests conference abstract."
    if item_type == "dataset" or "zenodo" in sources:
        if any(value in raw_types for value in ["software", "software-package"]):
            return "software_archive", "Repository metadata reports archived software."
        return "dataset", "Zenodo source classified as dataset/archive unless metadata says software."
    if str(item.get("doi_or_identifier", "")).startswith("10."):
        return "unknown_requires_review", "DOI present, but publication type metadata is missing."
    return "unknown_requires_review", "Insufficient publication metadata; human review required."


def build_article_digest(item: Dict[str, object]) -> Dict[str, object]:
    text = f"{item.get('title_or_name', '')} {item.get('abstract', '')}".strip()
    abstract = _clean_text(str(item.get("abstract", "")))
    method_signals = _ordered_hits(
        text,
        [
            "hydroagent",
            "large language model",
            "llm",
            "gpt",
            "chatgpt",
            "rag",
            "retrieval augmented generation",
            "foundation model",
            "language agent",
            "ai agent",
            "reasoning",
            "scientific reasoning",
            "agent-based",
            "multi-agent",
            "surrogate",
            "emulator",
            "metamodel",
            "bayesian optimization",
            "optimization",
            "calibration",
        ],
    )
    hydro_signals = _ordered_hits(
        text,
        [
            "hydrological",
            "hydrologic",
            "hydrology",
            "water resources",
            "flood",
            "rainfall-runoff",
            "runoff",
            "catchment",
            "watershed",
            "streamflow",
            "swat",
        ],
    )
    role_signals = _ordered_hits(
        text,
        ["calibration", "parameter estimation", "optimization", "forecasting", "benchmark", "uncertainty"],
    )
    if abstract:
        evidence_basis = "title+abstract+metadata"
    else:
        evidence_basis = "title+metadata"
    what_it_does = _chinese_digest(item, abstract, method_signals, hydro_signals, role_signals, evidence_basis)
    return {
        "what_it_does": what_it_does,
        "method_signals": method_signals,
        "hydrological_context": hydro_signals,
        "calibration_or_optimization_role": role_signals,
        "research_line": _research_line(text),
        "hydroagent_relation": _hydroagent_relation(text),
        "evidence_basis": evidence_basis,
        "metadata_limitations": _metadata_limitations(item, abstract),
    }


def assess_source_quality(item: Dict[str, object]) -> Dict[str, object]:
    status = str(item.get("publication_status", ""))
    venue = _first_raw_value(item, ["venue", "host_venue", "publisher"])
    target_group = _target_venue_group(item)
    doi = str(item.get("doi_or_identifier", ""))
    if status == "peer_reviewed_journal_article":
        evidence_level = "peer_reviewed_published"
    elif status == "conference_paper":
        evidence_level = "conference_published"
    elif status == "preprint":
        evidence_level = "preprint_not_peer_reviewed"
    elif status in {"dataset", "software_archive", "software_repository"}:
        evidence_level = "research_artifact"
    else:
        evidence_level = "unknown_requires_review"
    verification_status = "doi_present" if doi.startswith("10.") else "metadata_only"
    return {
        "evidence_level": evidence_level,
        "target_venue_group": target_group,
        "is_target_venue": bool(target_group),
        "venue": venue,
        "verification_status": verification_status,
    }


def merge_review_decisions(items: Iterable[Dict[str, object]], run_dir: Path) -> List[Dict[str, object]]:
    existing = _read_review_index(run_dir / "review" / "selection_decisions.csv")
    merged = []
    for item in items:
        copy = dict(item)
        keys = _review_keys(copy)
        previous = next((existing[key] for key in keys if key in existing), None)
        if previous:
            copy["decision"] = previous.get("decision") or copy.get("decision", "maybe")
            copy["review_note"] = previous.get("review_note") or copy.get("review_note", "")
            if previous.get("first_seen_at"):
                copy["first_seen_at"] = previous["first_seen_at"]
        else:
            copy.setdefault("decision", "maybe")
            copy.setdefault("review_note", "")
        merged.append(copy)
    return merged


def post_screen_items_for_profile(
    items: Iterable[Dict[str, object]], profile
) -> Tuple[List[Dict[str, object]], List[Dict[str, object]]]:
    kept = []
    excluded = []
    for item in items:
        include, reason = _post_screen_decision(item)
        copy = dict(item)
        copy["post_screen_decision"] = "include" if include else "exclude"
        copy["post_screen_reason"] = reason
        if include:
            kept.append(copy)
        else:
            excluded.append(copy)
    return kept, excluded


def write_review_sheet(items: Iterable[Dict[str, object]], run_dir: Path) -> Path:
    review_dir = run_dir / "review"
    review_dir.mkdir(parents=True, exist_ok=True)
    path = review_dir / "selection_decisions.csv"
    fieldnames = [
        "item_id",
        "item_type",
        "title_or_name",
        "publication_status",
        "source",
        "url",
        "doi_or_identifier",
        "score",
        "decision",
        "review_note",
        "first_seen_at",
        "last_seen_at",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in items:
            writer.writerow(
                {
                    "item_id": item.get("item_id", ""),
                    "item_type": item.get("item_type", ""),
                    "title_or_name": item.get("title_or_name", ""),
                    "publication_status": item.get("publication_status", ""),
                    "source": item.get("source", ""),
                    "url": item.get("url", ""),
                    "doi_or_identifier": item.get("doi_or_identifier", ""),
                    "score": item.get("score", ""),
                    "decision": item.get("decision", "maybe"),
                    "review_note": item.get("review_note", ""),
                    "first_seen_at": item.get("first_seen_at", ""),
                    "last_seen_at": item.get("last_seen_at", ""),
                }
            )
    return path


def render_reports(items: Iterable[Dict[str, object]], run_dir: Path, profile) -> Dict[str, Path]:
    reports_dir = run_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    items = list(items)
    radar_report = reports_dir / "radar_report.md"
    evidence_table = reports_dir / "evidence_table.csv"
    review_summary = reports_dir / "review_ready_summary.md"
    review_dashboard = reports_dir / "review_dashboard.html"

    radar_report.write_text(_radar_markdown(items, profile), encoding="utf-8")
    review_summary.write_text(_summary_markdown(items, profile), encoding="utf-8")
    review_dashboard.write_text(_review_dashboard_html(items, profile), encoding="utf-8")
    _write_evidence_table(items, evidence_table)
    return {
        "radar_report": radar_report,
        "evidence_table": evidence_table,
        "review_ready_summary": review_summary,
        "review_dashboard": review_dashboard,
    }


def resolve_search_window(run_dir: Path, profile, now_timestamp: str) -> Dict[str, str]:
    state = _read_state(run_dir)
    profile_id = profile.profile_id
    previous = state.get("profiles", {}).get(profile_id, {})
    end_date = _date_only(now_timestamp)
    if previous.get("last_successful_finished_at"):
        start_date = _date_only(previous["last_successful_finished_at"])
    else:
        start_date = str(profile.time_window.get("start_date", "")) or end_date
    return {
        "mode": "incremental" if previous else "initial",
        "start_date": start_date,
        "end_date": end_date,
        "previous_successful_finished_at": previous.get("last_successful_finished_at", ""),
    }


def update_search_state(
    run_dir: Path,
    profile,
    search_window: Dict[str, str],
    run_started_at: str,
    run_finished_at: str,
    summary: Dict[str, object],
) -> Path:
    state = _read_state(run_dir)
    state.setdefault("profiles", {})
    profile_state = state["profiles"].setdefault(profile.profile_id, {"runs": []})
    profile_state["last_successful_finished_at"] = run_finished_at
    profile_state["last_search_window"] = search_window
    profile_state["runs"].append(
        {
            "run_started_at": run_started_at,
            "run_finished_at": run_finished_at,
            "search_window": search_window,
            "summary": summary,
        }
    )
    path = run_dir / "search_manifest.json"
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _item_type(source: str) -> str:
    if source in {"github", "github_seed_url", "gitcode_seed_url"}:
        return "repository"
    if source == "zenodo":
        return "dataset"
    return "paper"


def _profile_start_year(profile) -> int | None:
    start_date = str(profile.time_window.get("start_date", ""))
    match = re.search(r"\d{4}", start_date)
    return int(match.group(0)) if match else None


def _read_state(run_dir: Path) -> Dict[str, object]:
    path = run_dir / "search_manifest.json"
    if not path.exists():
        return {"profiles": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def _date_only(timestamp: str) -> str:
    match = re.search(r"\d{4}-\d{2}-\d{2}", timestamp)
    return match.group(0) if match else timestamp[:10]


def _year(record: Dict[str, object]) -> str:
    for key in ["year", "published_at", "updated_at"]:
        value = str(record.get(key, ""))
        match = re.search(r"\d{4}", value)
        if match:
            return match.group(0)
    return ""


def _dedup_key(item: Dict[str, object]) -> str:
    identifier = str(item.get("doi_or_identifier", "")).lower()
    if identifier.startswith("10."):
        return f"doi:{identifier}"
    if item.get("item_type") == "repository":
        return f"repo:{str(item.get('url', '')).lower()}"
    return f"title:{_title_key(item)}"


def _title_key(item: Dict[str, object]) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(item.get("title_or_name", "")).lower()).strip()


def _topic_score(text: str, profile) -> tuple[int, str]:
    matches = []
    hydrology_hits = _hits(
        text,
        [
            "hydrolog",
            "rainfall",
            "runoff",
            "watershed",
            "catchment",
            "streamflow",
            "swat",
            "hbv",
            "gr4j",
            "xaj",
            "xin'anjiang",
        ],
    )
    for group_name, terms in profile.keyword_groups.items():
        for term in terms:
            words = [word for word in re.split(r"[^a-zA-Z0-9]+", term.lower()) if len(word) > 3]
            hits = sum(1 for word in words if word in text)
            required_hits = len(words) if len(words) <= 2 else max(2, (len(words) * 3 + 4) // 5)
            if words and hits >= required_hits:
                matches.append(f"{group_name}:{term}")
    if not hydrology_hits:
        score = min(12, 4 * len(matches))
        return score, (
            f"Matched {len(matches)} keyword pattern(s), but no hydrological context terms were found."
        )
    score = min(35, 8 * len(matches) + min(11, 3 * len(hydrology_hits)))
    return score, (
        f"Matched {len(matches)} keyword pattern(s) and hydrology terms: "
        f"{', '.join(hydrology_hits[:5])}"
    )


def _method_score(text: str) -> tuple[int, str]:
    method_terms = [
        "surrogate",
        "emulator",
        "metamodel",
        "bayesian",
        "optimization",
        "calibration",
        "large language model",
        "language model",
        "llm",
        "gpt",
        "chatgpt",
        "rag",
        "retrieval augmented",
        "foundation model",
        "language agent",
        "ai agent",
        "hydroagent",
    ]
    hydrology_terms = ["hydrolog", "rainfall", "runoff", "watershed", "catchment", "streamflow"]
    hits = [term for term in method_terms if term in text]
    if not _hits(text, hydrology_terms):
        return min(8, 2 * len(hits)), f"Method hits without hydrological context: {', '.join(hits)}"
    return min(25, 5 * len(hits)), f"Method term hits: {', '.join(hits)}"


def _hits(text: str, terms: List[str]) -> List[str]:
    return [term for term in terms if term in text]


def _ordered_hits(text: str, terms: List[str]) -> List[str]:
    lower = text.lower()
    return [term for term in terms if term in lower]


def _clean_text(value: str) -> str:
    value = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _first_sentence(text: str) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text)
    sentence = parts[0].strip() if parts else text.strip()
    return sentence[:320] + ("..." if len(sentence) > 320 else "")


def _chinese_digest(
    item: Dict[str, object],
    abstract: str,
    method_signals: List[str],
    hydro_signals: List[str],
    role_signals: List[str],
    evidence_basis: str,
) -> str:
    title = str(item.get("title_or_name", "Untitled")).strip()
    method_text = "、".join(method_signals[:5]) if method_signals else "尚未在标题/摘要中检测到明确方法词"
    hydro_text = "、".join(hydro_signals[:5]) if hydro_signals else "尚未检测到明确水文对象"
    role_text = "、".join(role_signals[:4]) if role_signals else "作用尚需人工判断"
    if abstract:
        clue = _first_sentence(abstract)
        return (
            f"基于标题、摘要和元数据判断，这篇文章主要围绕“{title}”展开；"
            f"检测到的方法/系统信号包括：{method_text}；水文相关对象包括：{hydro_text}；"
            f"可能涉及的任务角色是：{role_text}。摘要线索：{clue}"
        )
    return (
        f"基于标题和元数据判断，这条记录可能与“{title}”相关；"
        f"检测到的方法/系统信号包括：{method_text}；水文相关对象包括：{hydro_text}。"
        f"由于缺少摘要，不能据此判断具体实验、数据或结论。证据依据：{evidence_basis}。"
    )


def _research_line(text: str) -> str:
    lower = text.lower()
    if "hydroagent" in lower:
        return "hydroagent_direct"
    if any(term in lower for term in ["large language model", "llm", "gpt", "chatgpt", "rag", "foundation model"]):
        return "llm_reasoning_hydrology"
    if any(term in lower for term in ["agent-based", "agent based", "multi-agent"]):
        return "agent_based_hydrological_model"
    if any(term in lower for term in ["language agent", "ai agent"]):
        return "ai_or_language_agent_hydrology"
    return "requires_review"


def _hydroagent_relation(text: str) -> str:
    return "direct_mention" if "hydroagent" in text.lower() else "related_topic"


def _target_venue_group(item: Dict[str, object]) -> str:
    for raw in item.get("raw_sources", []):
        if raw.get("target_venue_group"):
            return str(raw["target_venue_group"])
    text = " ".join(
        [
            _first_raw_value(item, ["venue", "host_venue", "publisher"]),
            str(item.get("venue", "")),
        ]
    ).lower()
    targets = {
        "AGU/Wiley": ["water resources research", "geophysical research letters"],
        "Elsevier": ["journal of hydrology", "water research", "environmental modelling & software"],
        "MDPI": ["hydrology", "water"],
        "Frontiers": ["frontiers in water", "frontiers in environmental science"],
        "HESS/GMD": ["hydrology and earth system sciences", "geoscientific model development"],
        "Nature Portfolio": [
            "nature water",
            "nature communications",
            "npj natural hazards",
            "scientific reports",
            "communications earth & environment",
            "npj climate and atmospheric science",
        ],
    }
    for group, names in targets.items():
        if any(name in text for name in names):
            return group
    return ""


def _post_screen_decision(item: Dict[str, object]) -> Tuple[bool, str]:
    digest = item.get("article_digest", {})
    text = f"{item.get('title_or_name', '')} {item.get('abstract', '')}".lower()
    method_signals = {str(value).lower() for value in digest.get("method_signals", [])}
    hydro_signals = {str(value).lower() for value in digest.get("hydrological_context", [])}
    research_line = str(digest.get("research_line", ""))

    if item.get("seed_id"):
        return True, "User-provided seed retained for manual review."
    if "hydroagent" in text or research_line == "hydroagent_direct":
        return True, "Direct HydroAgent mention."

    llm_terms = {
        "large language model",
        "llm",
        "gpt",
        "chatgpt",
        "rag",
        "retrieval augmented generation",
        "foundation model",
        "language agent",
        "ai agent",
        "reasoning",
        "scientific reasoning",
    }
    agent_based_terms = {"agent-based", "agent based", "multi-agent"}
    has_llm_or_reasoning = bool(method_signals & llm_terms) or any(term in text for term in llm_terms)
    has_agent_based_hydro = any(term in text for term in agent_based_terms) and bool(hydro_signals)
    has_hydrology = bool(hydro_signals)

    if has_llm_or_reasoning and has_hydrology:
        return True, "LLM/reasoning signal co-occurs with hydrology context."
    if has_agent_based_hydro:
        return True, "Agent-based or multi-agent hydrological modeling signal."
    if has_llm_or_reasoning and not has_hydrology:
        return False, "Excluded: LLM/reasoning signal without hydrology context."
    if has_hydrology and not has_llm_or_reasoning and not has_agent_based_hydro:
        return False, "Excluded: hydrology-only record without LLM/reasoning/agent-based signal."
    return False, "Excluded: insufficient HydroAgent, LLM-hydrology, or agent-based hydrology evidence."


def _metadata_limitations(item: Dict[str, object], abstract: str) -> str:
    limitations = []
    if not abstract:
        limitations.append("abstract_missing")
    if not item.get("doi_or_identifier"):
        limitations.append("identifier_missing")
    if not _first_raw_value(item, ["publication_type", "work_type", "resource_type"]):
        limitations.append("publication_type_missing")
    return ";".join(limitations) if limitations else "none"


def _first_raw_value(item: Dict[str, object], keys: List[str]) -> str:
    for raw in item.get("raw_sources", []):
        for key in keys:
            value = raw.get(key)
            if value:
                return str(value)
    return ""


def _read_review_index(path: Path) -> Dict[str, Dict[str, str]]:
    if not path.exists():
        return {}
    index: Dict[str, Dict[str, str]] = {}
    with path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            for key in _review_keys(row):
                index[key] = row
    return index


def _review_keys(item: Dict[str, object]) -> List[str]:
    keys = []
    for field in ["doi_or_identifier", "url", "item_id", "title_or_name"]:
        value = str(item.get(field, "")).strip().lower()
        if value:
            keys.append(f"{field}:{value}")
    return keys


def _merge_seed_metadata(target: Dict[str, object], item: Dict[str, object]) -> None:
    seed_values = []
    for source in [target, item]:
        for field in ["seed_id", "seed_status"]:
            value = str(source.get(field, "")).strip()
            if value and value not in seed_values:
                seed_values.append(value)
    if item.get("seed_id") and not target.get("seed_id"):
        target["seed_id"] = item.get("seed_id", "")
    if item.get("seed_status") and not target.get("seed_status"):
        target["seed_status"] = item.get("seed_status", "")


def _reliability_score(item: Dict[str, object]) -> tuple[int, str]:
    score = 5
    if str(item.get("doi_or_identifier", "")).startswith("10."):
        score += 5
    if item.get("url"):
        score += 3
    if len(item.get("raw_sources", [])) > 1:
        score += 2
    return min(score, 15), "Reliability based on identifiers, URL, and source count."


def _timeliness_score(item: Dict[str, object]) -> tuple[int, str]:
    try:
        year = int(item.get("year") or 0)
    except ValueError:
        year = 0
    if year >= 2023:
        return 10, f"Recent item year {year}."
    if year >= 2019:
        return 7, f"Moderately recent item year {year}."
    if year >= 2015:
        return 5, f"Within configured time window year {year}."
    return 1, "No usable recent date."


def _impact_score(item: Dict[str, object]) -> tuple[int, str]:
    raw_sources = item.get("raw_sources", [])
    citation_count = max(int(source.get("citation_count", 0) or 0) for source in raw_sources)
    stars = max(int(source.get("stars", 0) or 0) for source in raw_sources)
    score = min(10, citation_count // 5) + min(5, stars // 20)
    return min(score, 15), f"Citations={citation_count}; GitHub stars={stars}."


def _radar_markdown(items: List[Dict[str, object]], profile) -> str:
    lines = [
        "# Academic Radar Report",
        "",
        f"Topic: {profile.topic.title}",
        f"Total reviewed candidates: {len(items)}",
        "",
        "## Top Candidates",
    ]
    for item in items[:20]:
        lines.append(
            f"- [{item.get('title_or_name', 'Untitled')}]({item.get('url', '')}) "
            f"({item.get('item_type')}, score={item.get('score')})"
        )
    return "\n".join(lines) + "\n"


def _summary_markdown(items: List[Dict[str, object]], profile) -> str:
    methods = sorted(
        {
            term
            for item in items
            for term in ["surrogate", "emulator", "Bayesian optimization", "calibration", "optimization"]
            if term.lower() in (item.get("title_or_name", "") + " " + item.get("abstract", "")).lower()
        }
    )
    return (
        "# Review Ready Summary\n\n"
        f"Topic: {profile.topic.title}\n\n"
        f"Candidate count: {len(items)}\n\n"
        f"Detected method signals: {', '.join(methods) if methods else 'None yet'}\n"
    )


def _write_evidence_table(items: List[Dict[str, object]], path: Path) -> None:
    fieldnames = [
        "item_id",
        "item_type",
        "title_or_name",
        "year",
        "publication_status",
        "publication_status_note",
        "source",
        "venue",
        "seed_id",
        "seed_status",
        "target_venue_group",
        "evidence_level",
        "verification_status",
        "url",
        "doi_or_identifier",
        "score",
        "decision",
        "review_note",
        "post_screen_decision",
        "post_screen_reason",
        "what_it_does",
        "research_line",
        "hydroagent_relation",
        "method_signals",
        "hydrological_context",
        "evidence_basis",
        "metadata_limitations",
        "first_seen_at",
        "last_seen_at",
        "key_method",
        "hydrological_model",
        "calibration_or_optimization_role",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in items:
            writer.writerow(
                {
                    "item_id": item.get("item_id", ""),
                    "item_type": item.get("item_type", ""),
                    "title_or_name": item.get("title_or_name", ""),
                    "year": item.get("year", ""),
                    "publication_status": item.get("publication_status", ""),
                    "publication_status_note": item.get("publication_status_note", ""),
                    "source": item.get("source", ""),
                    "venue": item.get("venue", ""),
                    "seed_id": item.get("seed_id", ""),
                    "seed_status": item.get("seed_status", ""),
                    "target_venue_group": item.get("source_quality", {}).get("target_venue_group", ""),
                    "evidence_level": item.get("source_quality", {}).get("evidence_level", ""),
                    "verification_status": item.get("source_quality", {}).get("verification_status", ""),
                    "url": item.get("url", ""),
                    "doi_or_identifier": item.get("doi_or_identifier", ""),
                    "score": item.get("score", ""),
                    "decision": item.get("decision", "maybe"),
                    "review_note": item.get("review_note", ""),
                    "post_screen_decision": item.get("post_screen_decision", ""),
                    "post_screen_reason": item.get("post_screen_reason", ""),
                    "what_it_does": item.get("article_digest", {}).get("what_it_does", ""),
                    "research_line": item.get("article_digest", {}).get("research_line", ""),
                    "hydroagent_relation": item.get("article_digest", {}).get("hydroagent_relation", ""),
                    "method_signals": ";".join(item.get("article_digest", {}).get("method_signals", [])),
                    "hydrological_context": ";".join(
                        item.get("article_digest", {}).get("hydrological_context", [])
                    ),
                    "evidence_basis": item.get("evidence_basis", ""),
                    "metadata_limitations": item.get("article_digest", {}).get("metadata_limitations", ""),
                    "first_seen_at": item.get("first_seen_at", ""),
                    "last_seen_at": item.get("last_seen_at", ""),
                    "key_method": ";".join(item.get("article_digest", {}).get("method_signals", [])),
                    "hydrological_model": ";".join(
                        item.get("article_digest", {}).get("hydrological_context", [])
                    ),
                    "calibration_or_optimization_role": ";".join(
                        item.get("article_digest", {}).get("calibration_or_optimization_role", [])
                    ),
                }
            )


def _review_dashboard_html(items: List[Dict[str, object]], profile) -> str:
    status_counts: Dict[str, int] = {}
    for item in items:
        status = str(item.get("publication_status", "unknown_requires_review"))
        status_counts[status] = status_counts.get(status, 0) + 1
    cards = "\n".join(_item_card_html(item) for item in items)
    status_options = "\n".join(
        f'<option value="{html.escape(status)}">{html.escape(status)} ({count})</option>'
        for status, count in sorted(status_counts.items())
    )
    generated_at = datetime.now().isoformat(timespec="seconds")
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Academic Radar 人工审核台账</title>
<style>
:root {{
  --ink:#1f2328; --muted:#667085; --line:#d0d7de; --paper:#f6f8fa;
  --panel:#ffffff; --accent:#8a6f1d; --blue:#2f5d8c; --green:#3f6f4a;
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; font-family: Georgia, "Times New Roman", serif; color:var(--ink); background:var(--paper); }}
header {{ border-bottom:1px solid var(--line); background:var(--panel); padding:24px 32px 18px; }}
h1 {{ margin:0 0 6px; font-size:28px; line-height:1.2; letter-spacing:0; }}
.meta {{ color:var(--muted); font:13px Consolas, monospace; display:flex; flex-wrap:wrap; gap:12px; }}
.toolbar {{ position:sticky; top:0; z-index:2; display:flex; gap:12px; padding:12px 32px; background:#eef1f4; border-bottom:1px solid var(--line); }}
input, select {{ border:1px solid var(--line); background:white; padding:8px 10px; font:13px Consolas, monospace; min-width:220px; }}
main {{ max-width:1180px; margin:0 auto; padding:22px 24px 48px; }}
.stats {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:10px; margin-bottom:18px; }}
.stat {{ background:var(--panel); border:1px solid var(--line); padding:12px; }}
.stat b {{ display:block; font-size:22px; color:var(--blue); }}
.card {{ background:var(--panel); border:1px solid var(--line); border-radius:6px; padding:16px; margin:12px 0; }}
.card-head {{ display:flex; justify-content:space-between; gap:18px; align-items:flex-start; }}
.title {{ font-size:18px; font-weight:700; line-height:1.35; margin-bottom:8px; }}
.score {{ font:700 18px Consolas, monospace; color:var(--accent); white-space:nowrap; }}
.chips {{ display:flex; flex-wrap:wrap; gap:6px; margin:8px 0 10px; }}
.chip {{ border:1px solid var(--line); padding:2px 7px; border-radius:999px; font:12px Consolas, monospace; background:#fafafa; }}
.digest {{ margin:10px 0; line-height:1.55; }}
.label {{ color:var(--muted); font:12px Consolas, monospace; text-transform:uppercase; letter-spacing:.04em; }}
.links a {{ color:var(--blue); margin-right:12px; }}
.decision {{ margin-top:10px; border-top:1px solid var(--line); padding-top:10px; color:var(--muted); font-size:14px; }}
</style>
</head>
<body>
<header>
  <h1>Academic Radar 人工审核台账</h1>
  <div class="meta">
    <span>主题={html.escape(profile.topic.title)}</span>
    <span>profile={html.escape(profile.profile_id)}</span>
    <span>生成时间={html.escape(generated_at)}</span>
    <span>候选条目={len(items)}</span>
  </div>
</header>
<section class="toolbar">
  <input id="q" type="search" placeholder="筛选标题、摘要、DOI、来源">
  <select id="status"><option value="">全部发表状态</option>{status_options}</select>
</section>
<main>
  <section class="stats">
    <div class="stat"><b>{len(items)}</b><span>候选条目</span></div>
    <div class="stat"><b>{status_counts.get('peer_reviewed_journal_article', 0)}</b><span>正式期刊论文</span></div>
    <div class="stat"><b>{status_counts.get('preprint', 0)}</b><span>预印本</span></div>
    <div class="stat"><b>{status_counts.get('dataset', 0) + status_counts.get('software_archive', 0)}</b><span>数据/软件归档</span></div>
  </section>
  <section id="cards">{cards}</section>
</main>
<script>
const q = document.getElementById('q');
const status = document.getElementById('status');
function applyFilters() {{
  const text = q.value.toLowerCase();
  const selected = status.value;
  document.querySelectorAll('.card').forEach(card => {{
    const hit = card.dataset.text.includes(text);
    const okStatus = !selected || card.dataset.status === selected;
    card.style.display = hit && okStatus ? '' : 'none';
  }});
}}
q.addEventListener('input', applyFilters);
status.addEventListener('change', applyFilters);
</script>
</body>
</html>
"""


def _item_card_html(item: Dict[str, object]) -> str:
    digest = item.get("article_digest", {})
    venue = str(item.get("venue") or _first_raw_value(item, ["venue", "container_title", "host_venue", "publisher"]) or "未记录")
    year = str(item.get("year") or "未记录")
    text_blob = " ".join(
        str(value)
        for value in [
            item.get("title_or_name", ""),
            item.get("doi_or_identifier", ""),
            item.get("source", ""),
            venue,
            year,
            item.get("publication_status", ""),
            digest.get("what_it_does", ""),
        ]
    ).lower()
    chips = [
        str(item.get("publication_status", "")),
        str(item.get("source", "")),
        f"年份 {year}",
        str(item.get("evidence_basis", "")),
    ]
    chip_html = "".join(f'<span class="chip">{html.escape(chip)}</span>' for chip in chips if chip)
    method_html = ", ".join(digest.get("method_signals", [])) or "not detected"
    hydro_html = ", ".join(digest.get("hydrological_context", [])) or "not detected"
    quality = item.get("source_quality", {})
    target_group = str(quality.get("target_venue_group") or "未命中目标期刊组")
    evidence_level = str(quality.get("evidence_level") or "unknown")
    research_line = str(digest.get("research_line") or "requires_review")
    url = html.escape(str(item.get("url", "")))
    doi = html.escape(str(item.get("doi_or_identifier", "")))
    return f"""<article class="card" data-status="{html.escape(str(item.get('publication_status', '')))}" data-text="{html.escape(text_blob)}">
  <div class="card-head">
    <div>
      <div class="title">{html.escape(str(item.get("title_or_name", "Untitled")))}</div>
      <div class="chips">{chip_html}</div>
    </div>
    <div class="score">{html.escape(str(item.get("score", "")))}</div>
  </div>
  <div><span class="label">期刊/来源</span> {html.escape(venue)} <span class="label">年份</span> {html.escape(year)}</div>
  <div><span class="label">目标期刊组</span> {html.escape(target_group)} <span class="label">证据等级</span> {html.escape(evidence_level)}</div>
  <div><span class="label">研究线索</span> {html.escape(research_line)}</div>
  <div class="digest"><span class="label">这篇文章做了什么</span><br>{html.escape(str(digest.get("what_it_does", "")))}</div>
  <div><span class="label">方法信号</span> {html.escape(method_html)}</div>
  <div><span class="label">水文相关性</span> {html.escape(hydro_html)}</div>
  <div class="links"><a href="{url}">来源链接</a><span>{doi}</span></div>
  <div class="decision">人工决定={html.escape(str(item.get("decision", "maybe")))}；备注={html.escape(str(item.get("review_note", "")))}</div>
</article>"""
