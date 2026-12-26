import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch


class ObstacleReleaseGate(unittest.TestCase):
    def compare(self, candidate_passes, base_passes=False, base_ms=1, candidate_ms=1):
        stages = [{"name": f"stage-{n}", "pass": True, "median_ms": 1}
                  for n in range(33)]
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / "base.json"
            candidate = Path(directory) / "candidate.json"
            stages[0]["pass"] = base_passes
            stages[0]["median_ms"] = base_ms
            base.write_text(json.dumps({"results": stages}))
            stages[0]["pass"] = candidate_passes
            stages[0]["median_ms"] = candidate_ms
            candidate.write_text(json.dumps({"results": stages}))
            script = Path(__file__).with_name("compare_obstacle.py")
            with patch.object(sys, "argv", [str(script), "--base", str(base), "--candidate", str(candidate)]), \
                    patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(Path(directory) / "summary.md")}):
                runpy.run_path(str(script), run_name="__main__")

    def test_shared_baseline_failure_does_not_pass_the_release_gate(self):
        with self.assertRaisesRegex(SystemExit, "candidate fails the release obstacle course: stage-0"):
            self.compare(False)

    def test_candidate_fixing_the_baseline_failure_passes(self):
        self.compare(True)

    def test_large_slowdown_fails_even_when_all_stages_pass(self):
        with contextlib.redirect_stdout(io.StringIO()) as logs, \
                self.assertRaisesRegex(SystemExit, "obstacle-course latency regressions"):
            self.compare(True, base_passes=True, base_ms=50, candidate_ms=500)
        self.assertIn("stage-0", logs.getvalue())

    def test_newly_working_stage_is_not_a_performance_regression(self):
        self.compare(True, base_ms=50, candidate_ms=500)

    def test_small_absolute_or_relative_changes_remain_within_noise_allowance(self):
        for base_ms, candidate_ms in [(1, 2), (1000, 1100)]:
            with self.subTest(base_ms=base_ms, candidate_ms=candidate_ms):
                self.compare(True, base_passes=True, base_ms=base_ms, candidate_ms=candidate_ms)


if __name__ == "__main__":
    unittest.main()
