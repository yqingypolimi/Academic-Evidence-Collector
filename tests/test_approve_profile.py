from pathlib import Path
import shutil
import tempfile
import unittest

from academic_radar_collector.profile import approve_search_profile, validate_search_profile


ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "examples" / "surrogate-hydro-calibration" / "search_profile.yaml"


class ApproveProfileTests(unittest.TestCase):
    def test_approve_search_profile_marks_profile_as_reviewed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            profile_copy = Path(temp_dir) / "search_profile.yaml"
            shutil.copyfile(PROFILE, profile_copy)

            approve_search_profile(
                profile_copy,
                reviewer_name="Yang",
                reviewed_at="2026-06-02T09:00:00+08:00",
            )

            profile = validate_search_profile(profile_copy)
            profile.require_approved_for_search()

            self.assertTrue(profile.approved)
            self.assertEqual(profile.raw["approval"]["reviewer_name"], "Yang")
            self.assertEqual(
                profile.raw["approval"]["reviewed_at"],
                "2026-06-02T09:00:00+08:00",
            )


if __name__ == "__main__":
    unittest.main()
