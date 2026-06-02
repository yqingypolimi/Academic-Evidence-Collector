from pathlib import Path
import shutil
import unittest

from scripts.collect import main


ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "examples" / "surrogate-hydro-calibration" / "search_profile.yaml"


class CollectGateTests(unittest.TestCase):
    def test_collect_exits_before_creating_raw_outputs_when_profile_is_unapproved(self):
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            run_dir = Path(temp_dir) / "run"
            profile_copy = Path(temp_dir) / "search_profile.yaml"
            shutil.copyfile(PROFILE, profile_copy)
            text = profile_copy.read_text(encoding="utf-8")
            text = text.replace("approved: true", "approved: false")
            profile_copy.write_text(text, encoding="utf-8")

            exit_code = main(["--profile", str(profile_copy), "--run-dir", str(run_dir)])

            self.assertEqual(exit_code, 2)
            self.assertFalse((run_dir / "raw").exists())


if __name__ == "__main__":
    unittest.main()
