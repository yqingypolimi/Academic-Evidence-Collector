from __future__ import annotations

import argparse
from datetime import datetime, timezone
from typing import List, Optional

from academic_radar_collector.profile import approve_search_profile, validate_search_profile


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Approve a search profile after human review.")
    parser.add_argument("--profile", required=True, help="Path to search_profile.yaml")
    parser.add_argument("--reviewer", required=True, help="Human reviewer name")
    parser.add_argument("--reviewed-at", default=None, help="ISO timestamp")
    parser.add_argument("--notes", default="Approved for search after pre-search human review.")
    args = parser.parse_args(argv)

    reviewed_at = args.reviewed_at or datetime.now(timezone.utc).isoformat()
    approve_search_profile(
        args.profile,
        reviewer_name=args.reviewer,
        reviewed_at=reviewed_at,
        review_notes=args.notes,
    )
    profile = validate_search_profile(args.profile)
    profile.require_approved_for_search()
    print(f"Approved search profile: {profile.profile_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
