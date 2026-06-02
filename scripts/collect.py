from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List, Optional

from academic_radar_collector.pipeline import (
    deduplicate_items,
    enrich_items_for_review,
    filter_items_by_profile,
    merge_review_decisions,
    normalize_records,
    post_screen_items_for_profile,
    render_reports,
    resolve_search_window,
    score_items,
    update_search_state,
    write_jsonl,
    write_review_sheet,
)
from academic_radar_collector.profile import (
    SearchProfileError,
    SearchProfileNotApproved,
    validate_search_profile,
)
from scripts.sources import arxiv, crossref, github, openalex, seeds, semantic_scholar, venue_targeted, zenodo
from scripts.sources.common import utc_now


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Collect raw academic radar source records.")
    parser.add_argument("--profile", required=True, help="Path to an approved search_profile.yaml")
    parser.add_argument("--run-dir", default=None, help="Output run directory")
    args = parser.parse_args(argv)

    run_dir = Path(args.run_dir) if args.run_dir else Path(args.profile).parent

    try:
        profile = validate_search_profile(args.profile)
        profile.require_approved_for_search()
    except SearchProfileNotApproved as exc:
        print(f"Search blocked: {exc}")
        return 2
    except SearchProfileError as exc:
        print(f"Invalid search profile: {exc}")
        return 1

    raw_dir = run_dir / "raw"
    normalized_dir = run_dir / "normalized"
    scored_dir = run_dir / "scored"
    raw_dir.mkdir(parents=True, exist_ok=True)
    run_started_at = utc_now()
    search_window = resolve_search_window(run_dir, profile, run_started_at)
    source_collectors = {
        "arxiv": arxiv.collect,
        "crossref": crossref.collect,
        "openalex": openalex.collect,
        "semantic_scholar": semantic_scholar.collect,
        "venue_targeted": venue_targeted.collect,
        "zenodo": zenodo.collect,
        "github": github.collect,
    }
    raw_records = []
    errors = []
    for source_name, collector in source_collectors.items():
        try:
            source_records = collector(profile, search_window=search_window)
        except Exception as exc:  # Network/API failures are recorded, not hidden.
            errors.append({"source": source_name, "error": str(exc)})
            source_records = []
        write_jsonl(source_records, raw_dir / f"{source_name}.jsonl")
        raw_records.extend(source_records)
    seed_records, missing_seeds = seeds.collect(profile, existing_records=raw_records)
    seed_audit = seeds.audit(profile, seed_records, missing_seeds)
    write_jsonl(seed_records, raw_dir / "seed_records.jsonl")
    write_jsonl(seed_audit, raw_dir / "seed_audit.jsonl")
    raw_records.extend(seed_records)
    if errors:
        write_jsonl(errors, raw_dir / "source_errors.jsonl")

    normalized = filter_items_by_profile(normalize_records(raw_records), profile)
    deduped = deduplicate_items(normalized)
    scored = enrich_items_for_review(score_items(deduped, profile), profile, run_started_at)
    scored, excluded = post_screen_items_for_profile(scored, profile)
    scored = merge_review_decisions(scored, run_dir)
    write_jsonl(normalized, normalized_dir / "items.jsonl")
    write_jsonl(deduped, normalized_dir / "deduped_items.jsonl")
    write_jsonl(scored, scored_dir / "items_scored.jsonl")
    write_jsonl(excluded, scored_dir / "items_excluded_by_post_screen.jsonl")
    review_path = write_review_sheet(scored, run_dir)
    report_paths = render_reports(scored, run_dir, profile)
    run_finished_at = utc_now()
    summary = {
        "profile_id": profile.profile_id,
        "run_started_at": run_started_at,
        "run_finished_at": run_finished_at,
        "search_window": search_window,
        "raw_records": len(raw_records),
        "normalized_records": len(normalized),
        "deduplicated_records": len(deduped),
        "scored_records": len(scored),
        "post_screen_excluded_records": len(excluded),
        "review_sheet": str(review_path),
        "reports": {key: str(value) for key, value in report_paths.items()},
        "source_errors": errors,
        "seed_records": len(seed_records),
        "missing_seed_records": len(missing_seeds),
        "seed_audit_records": len(seed_audit),
        "seed_audit": str(raw_dir / "seed_audit.jsonl"),
    }
    manifest_path = update_search_state(
        run_dir,
        profile,
        search_window,
        run_started_at,
        run_finished_at,
        summary,
    )
    summary["search_manifest"] = str(manifest_path)
    (run_dir / "run_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
