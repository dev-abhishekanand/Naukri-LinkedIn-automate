"""Tests for apply limit resolution (no browser or profile file needed)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.apply_limits import (  # noqa: E402
    DEFAULT_MAX_APPLICATIONS_PER_RUN,
    resolve_apply_limit,
)


class ResolveApplyLimitTests(unittest.TestCase):
    def test_default_ceiling_caps_large_request(self):
        self.assertEqual(resolve_apply_limit(10, {}), DEFAULT_MAX_APPLICATIONS_PER_RUN)
        self.assertEqual(resolve_apply_limit(50, {}), 5)

    def test_smaller_request_is_kept(self):
        self.assertEqual(resolve_apply_limit(3, {}), 3)
        self.assertEqual(resolve_apply_limit(1, {}), 1)

    def test_profile_ceiling_overrides_default(self):
        self.assertEqual(resolve_apply_limit(10, {"max_applications_per_run": 8}), 8)
        self.assertEqual(resolve_apply_limit(8, {"max_applications_per_run": 8}), 8)
        self.assertEqual(resolve_apply_limit(2, {"max_applications_per_run": 8}), 2)

    def test_none_requested_falls_back_to_stop_after_n(self):
        self.assertEqual(resolve_apply_limit(None, {}), 5)
        self.assertEqual(resolve_apply_limit(None, {"stop_after_n_applications": 3}), 3)
        self.assertEqual(
            resolve_apply_limit(None, {"stop_after_n_applications": 20}),
            5,
        )

    def test_invalid_values_fall_back_to_defaults(self):
        self.assertEqual(resolve_apply_limit(10, {"max_applications_per_run": "nope"}), 5)
        self.assertEqual(resolve_apply_limit(10, {"max_applications_per_run": None}), 5)
        self.assertEqual(resolve_apply_limit("4", {}), 4)

    def test_zero_ceiling_blocks_applications(self):
        self.assertEqual(resolve_apply_limit(10, {"max_applications_per_run": 0}), 0)


if __name__ == "__main__":
    unittest.main()
