from pathlib import Path
import shutil
import tempfile
import unittest

from academic_radar_collector.profile import (
    SearchProfileNotApproved,
    validate_search_profile,
)


ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "examples" / "surrogate-hydro-calibration" / "search_profile.yaml"


def make_unapproved_profile_copy() -> tempfile.TemporaryDirectory:
    temp_dir = tempfile.TemporaryDirectory()
    profile_copy = Path(temp_dir.name) / "search_profile.yaml"
    shutil.copyfile(PROFILE, profile_copy)
    text = profile_copy.read_text(encoding="utf-8")
    text = text.replace("approved: true", "approved: false")
    profile_copy.write_text(text, encoding="utf-8")
    temp_dir.profile_copy = profile_copy
    return temp_dir


class SearchProfileTests(unittest.TestCase):
    def test_validate_search_profile_loads_unapproved_profile(self):
        temp_dir = make_unapproved_profile_copy()
        self.addCleanup(temp_dir.cleanup)

        profile = validate_search_profile(temp_dir.profile_copy)

        self.assertEqual(profile.profile_id, "surrogate_hydro_calibration_v0")
        self.assertFalse(profile.approved)
        self.assertEqual(
            profile.topic.title,
            "Surrogate-based hydrological model calibration or optimization",
        )
        self.assertIn(
            "surrogate-based hydrological model calibration",
            profile.keyword_groups["core"],
        )
        self.assertIn(
            "Bayesian optimization hydrological model calibration",
            profile.keyword_groups["expanded"],
        )

    def test_validate_search_profile_requires_approval_before_search(self):
        temp_dir = make_unapproved_profile_copy()
        self.addCleanup(temp_dir.cleanup)

        profile = validate_search_profile(temp_dir.profile_copy)

        with self.assertRaises(SearchProfileNotApproved) as context:
            profile.require_approved_for_search()

        self.assertIn("approved is false", str(context.exception))


if __name__ == "__main__":
    unittest.main()
