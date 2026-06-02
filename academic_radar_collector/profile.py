from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple


class SearchProfileError(ValueError):
    """Base error for invalid search profiles."""


class SearchProfileNotApproved(SearchProfileError):
    """Raised when collection is attempted before human approval."""


@dataclass(frozen=True)
class Topic:
    title: str
    intent: str
    report_goal: str


@dataclass(frozen=True)
class SearchProfile:
    profile_id: str
    approved: bool
    topic: Topic
    time_window: Dict[str, str]
    sources: Dict[str, List[str]]
    keyword_groups: Dict[str, List[str]]
    raw: Dict[str, Any]

    def require_approved_for_search(self) -> None:
        if not self.approved:
            raise SearchProfileNotApproved(
                f"Search profile '{self.profile_id}' cannot be used because approved is false."
            )


def validate_search_profile(path: str | Path) -> SearchProfile:
    profile_path = Path(path)
    data = _load_simple_yaml(profile_path)

    required_top_level = [
        "profile_id",
        "approved",
        "topic",
        "time_window",
        "sources",
        "keyword_groups",
    ]
    missing = [key for key in required_top_level if key not in data]
    if missing:
        raise SearchProfileError(f"Search profile missing required field(s): {', '.join(missing)}")

    topic_data = data["topic"]
    for key in ["title", "intent", "report_goal"]:
        if not topic_data.get(key):
            raise SearchProfileError(f"Search profile topic missing required field: {key}")

    keyword_groups = data["keyword_groups"]
    for group_name in ["core", "expanded"]:
        if not keyword_groups.get(group_name):
            raise SearchProfileError(f"Search profile keyword group '{group_name}' must not be empty")

    sources = data["sources"]
    if not any(sources.get(key) for key in sources):
        raise SearchProfileError("Search profile must enable at least one source")

    return SearchProfile(
        profile_id=str(data["profile_id"]),
        approved=bool(data["approved"]),
        topic=Topic(
            title=str(topic_data["title"]),
            intent=str(topic_data["intent"]),
            report_goal=str(topic_data["report_goal"]),
        ),
        time_window=dict(data["time_window"]),
        sources={key: list(value) for key, value in sources.items()},
        keyword_groups={key: list(value) for key, value in keyword_groups.items()},
        raw=data,
    )


def approve_search_profile(
    path: str | Path,
    reviewer_name: str,
    reviewed_at: str,
    review_notes: str = "Approved for search after pre-search human review.",
) -> None:
    profile_path = Path(path)
    lines = profile_path.read_text(encoding="utf-8").splitlines()
    replacements = {
        "approved": "true",
        "reviewer_name": f'"{reviewer_name}"',
        "reviewed_at": f'"{reviewed_at}"',
        "review_notes": f'"{review_notes}"',
    }
    seen = set()
    updated_lines = []
    for line in lines:
        stripped = line.lstrip()
        indent = line[: len(line) - len(stripped)]
        key, separator, _value = stripped.partition(":")
        if separator and key in replacements:
            updated_lines.append(f"{indent}{key}: {replacements[key]}")
            seen.add(key)
        else:
            updated_lines.append(line)
    missing = [key for key in replacements if key not in seen]
    if missing:
        raise SearchProfileError(
            f"Cannot approve search profile; missing editable field(s): {', '.join(missing)}"
        )
    profile_path.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")


def _load_simple_yaml(path: Path) -> Dict[str, Any]:
    lines: List[Tuple[int, str]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        lines.append((indent, raw_line.strip()))
    parsed, index = _parse_block(lines, 0, 0)
    if index != len(lines):
        raise SearchProfileError(f"Could not parse complete YAML profile: {path}")
    if not isinstance(parsed, dict):
        raise SearchProfileError("Search profile root must be a mapping")
    return parsed


def _parse_block(lines: List[Tuple[int, str]], index: int, indent: int) -> Tuple[Any, int]:
    if index >= len(lines):
        return {}, index

    current_indent, text = lines[index]
    if current_indent < indent:
        return {}, index
    if current_indent != indent:
        raise SearchProfileError(f"Unexpected indentation near: {text}")

    if text.startswith("- "):
        values: List[Any] = []
        while index < len(lines):
            item_indent, item_text = lines[index]
            if item_indent != indent or not item_text.startswith("- "):
                break
            values.append(_parse_scalar(item_text[2:].strip()))
            index += 1
        return values, index

    result: Dict[str, Any] = {}
    while index < len(lines):
        item_indent, item_text = lines[index]
        if item_indent < indent:
            break
        if item_indent != indent:
            raise SearchProfileError(f"Unexpected indentation near: {item_text}")
        if item_text.startswith("- "):
            break
        key, separator, value = item_text.partition(":")
        if not separator:
            raise SearchProfileError(f"Expected key/value mapping near: {item_text}")
        key = key.strip()
        value = value.strip()
        index += 1
        if value:
            result[key] = _parse_scalar(value)
        else:
            child, index = _parse_block(lines, index, indent + 2)
            result[key] = child
    return result, index


def _parse_scalar(value: str) -> Any:
    if value in {"true", "True"}:
        return True
    if value in {"false", "False"}:
        return False
    if value in {'""', "''"}:
        return ""
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    return value
