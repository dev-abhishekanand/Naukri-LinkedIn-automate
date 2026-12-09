"""Tests for the screening-question solver (no browser or network involved)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.profile import Profile  # noqa: E402
from core.question_solver import QuestionSolver, _format_years  # noqa: E402

PROFILE_DATA = {
    "total_experience_years": 3.5,
    "notice_period_days": 0,
    "immediately_available": True,
    "current_ctc_lpa": 7.0,
    "expected_ctc_lpa": 12.0,
    "relocate_cities": ["Bengaluru", "Pune"],
    "current_city": "Patna",
    "night_shift_ok": True,
    "weekend_ok": False,
    "highest_qualification": "B.Tech",
}


class FormatYearsTests(unittest.TestCase):
    def test_keeps_decimal(self):
        self.assertEqual(_format_years(3.5), "3.5")
        self.assertEqual(_format_years("3.5"), "3.5")

    def test_drops_trailing_zero(self):
        self.assertEqual(_format_years(4.0), "4")
        self.assertEqual(_format_years(2), "2")


class SolverAnswerTests(unittest.TestCase):
    def setUp(self):
        self.solver = QuestionSolver(Profile(dict(PROFILE_DATA)))

    def test_total_experience_keeps_half_year(self):
        self.assertEqual(self.solver.resolve_direct_answer("What is your total professional experience?"), "3.5")

    def test_skill_experience_keeps_half_year(self):
        answer = self.solver.resolve_direct_answer("How many years of work experience do you have with React.js?")
        self.assertEqual(answer, "3.5")

    def test_unsupported_stack_years_is_zero(self):
        answer = self.solver.resolve_direct_answer("How many years of experience do you have with WordPress?")
        self.assertEqual(answer, "0")

    def test_unsupported_stack_yes_no_is_no(self):
        answer = self.solver.resolve_direct_answer("Do you have experience with WordPress or Shopify?")
        self.assertEqual(answer, "No")

    def test_known_skill_yes_no_is_yes(self):
        answer = self.solver.resolve_direct_answer("Do you have experience with React?")
        self.assertEqual(answer, "Yes")

    def test_notice_period(self):
        self.assertEqual(self.solver.resolve_direct_answer("What is your notice period?"), "Immediate")

    def test_relocation(self):
        self.assertEqual(self.solver.resolve_direct_answer("Are you willing to relocate to Bengaluru?"), "Yes")

    def test_weekend_availability_uses_profile(self):
        self.assertEqual(self.solver.resolve_direct_answer("Are you available on weekends?"), "No")

    def test_date_of_birth_is_sensitive(self):
        self.assertTrue(self.solver.is_sensitive("What is your Date of Birth?"))
        self.assertFalse(self.solver.is_sensitive("How many years of experience do you have?"))


if __name__ == "__main__":
    unittest.main()
