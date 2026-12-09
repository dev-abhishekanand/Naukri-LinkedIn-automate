"""Tests for the LinkedIn guest job-card parser (no browser or network)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from linkedin_apply import parse_linkedin_guest_cards  # noqa: E402

SAMPLE_HTML = """
<li>
  <div class="base-card">
    <a class="base-card__full-link" href="https://in.linkedin.com/jobs/view/frontend-developer-at-acme-123?position=1&amp;pageNum=0">Frontend Developer</a>
    <h3 class="base-search-card__title">Frontend Developer</h3>
    <h4 class="base-search-card__subtitle"><a href="https://www.linkedin.com/company/acme">Acme Technologies</a></h4>
    <span class="job-search-card__location">Bengaluru, Karnataka, India</span>
  </div>
</li>
<li>
  <div class="base-card">
    <a class="base-card__full-link" href="https://in.linkedin.com/jobs/view/frontend-developer-at-acme-123?position=1&amp;pageNum=0">Frontend Developer</a>
    <h3 class="base-search-card__title">Frontend Developer</h3>
    <h4 class="base-search-card__subtitle"><a href="https://www.linkedin.com/company/acme">Acme Technologies</a></h4>
    <span class="job-search-card__location">Bengaluru, Karnataka, India</span>
  </div>
</li>
<li>
  <div class="base-card">
    <a class="base-card__full-link" href="https://in.linkedin.com/jobs/view/senior-react-developer-at-beta-456">Senior React Developer</a>
    <h3 class="base-search-card__title">Senior React Developer</h3>
    <h4 class="base-search-card__subtitle">Beta Systems</h4>
    <span class="job-search-card__location">Pune, Maharashtra, India</span>
  </div>
</li>
<li><div class="base-card">No link here</div></li>
"""


class GuestCardParserTests(unittest.TestCase):
    def test_dedupes_and_extracts_fields(self):
        cards = parse_linkedin_guest_cards(SAMPLE_HTML)
        self.assertEqual(len(cards), 2)

        self.assertEqual(cards[0]["title"], "Frontend Developer")
        self.assertEqual(cards[0]["company"], "Acme Technologies")
        self.assertEqual(cards[0]["location"], "Bengaluru, Karnataka, India")
        self.assertEqual(cards[0]["href"], "https://in.linkedin.com/jobs/view/frontend-developer-at-acme-123")

        self.assertEqual(cards[1]["title"], "Senior React Developer")
        self.assertEqual(cards[1]["company"], "Beta Systems")

    def test_handles_empty_input(self):
        self.assertEqual(parse_linkedin_guest_cards(""), [])
        self.assertEqual(parse_linkedin_guest_cards(None), [])


if __name__ == "__main__":
    unittest.main()
