"""Tests for the human review queue (no browser or network involved)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import review_queue  # noqa: E402


def _entry(**overrides):
    entry = {
        "platform": "indeed",
        "job_id": "indeed_abc123",
        "title": "React Developer",
        "company": "Acme",
        "url": "https://in.indeed.com/viewjob?jk=abc123",
        "status": "REVIEW_REQUIRED",
        "reason": "Manual questionnaire required",
    }
    entry.update(overrides)
    return entry


class ReviewQueueTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.queue_path = Path(self._tmp.name) / "review_queue.json"

    def tearDown(self):
        self._tmp.cleanup()

    def test_enqueue_stores_required_fields(self):
        record = review_queue.enqueue(_entry(), path=self.queue_path)

        self.assertIsNotNone(record)
        self.assertTrue(record["id"])
        self.assertTrue(record["created_at"])
        self.assertEqual(record["platform"], "indeed")
        self.assertEqual(record["job_id"], "indeed_abc123")
        self.assertEqual(record["title"], "React Developer")
        self.assertEqual(record["company"], "Acme")
        self.assertEqual(record["url"], "https://in.indeed.com/viewjob?jk=abc123")
        self.assertEqual(record["status"], "REVIEW_REQUIRED")
        self.assertEqual(record["reason"], "Manual questionnaire required")
        self.assertEqual(record["state"], review_queue.PENDING)

        pending = review_queue.list_pending(path=self.queue_path)
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]["id"], record["id"])

    def test_enqueue_dedupes_by_platform_job_id_and_url(self):
        first = review_queue.enqueue(_entry(), path=self.queue_path)
        second = review_queue.enqueue(_entry(reason="different reason"), path=self.queue_path)

        self.assertIsNotNone(first)
        self.assertIsNone(second)
        self.assertEqual(len(review_queue.list_all(path=self.queue_path)), 1)

    def test_enqueue_allows_same_job_on_different_platform_or_url(self):
        review_queue.enqueue(_entry(), path=self.queue_path)
        review_queue.enqueue(_entry(platform="cutshort"), path=self.queue_path)
        review_queue.enqueue(_entry(url="https://example.com/other"), path=self.queue_path)

        self.assertEqual(len(review_queue.list_all(path=self.queue_path)), 3)

    def test_approve_marks_entry_and_removes_it_from_pending(self):
        record = review_queue.enqueue(_entry(), path=self.queue_path)

        self.assertTrue(review_queue.approve(record["id"], path=self.queue_path))
        self.assertEqual(review_queue.list_pending(path=self.queue_path), [])

        stored = review_queue.list_all(path=self.queue_path)[0]
        self.assertEqual(stored["state"], review_queue.APPROVED)
        self.assertIn("reviewed_at", stored)

    def test_reject_marks_entry_and_removes_it_from_pending(self):
        record = review_queue.enqueue(_entry(), path=self.queue_path)

        self.assertTrue(review_queue.reject(record["id"], path=self.queue_path))
        self.assertEqual(review_queue.list_pending(path=self.queue_path), [])
        self.assertEqual(
            review_queue.list_all(path=self.queue_path)[0]["state"],
            review_queue.REJECTED,
        )

    def test_approve_or_reject_unknown_id_returns_false(self):
        self.assertFalse(review_queue.approve("missing", path=self.queue_path))
        self.assertFalse(review_queue.reject("missing", path=self.queue_path))

    def test_mark_done_removes_entry_and_allows_requeue(self):
        record = review_queue.enqueue(_entry(), path=self.queue_path)
        review_queue.approve(record["id"], path=self.queue_path)

        self.assertTrue(review_queue.mark_done(record["id"], path=self.queue_path))
        self.assertEqual(review_queue.list_all(path=self.queue_path), [])
        self.assertFalse(review_queue.mark_done(record["id"], path=self.queue_path))

        # Once handled, the same job can be queued again if it needs review later.
        self.assertIsNotNone(review_queue.enqueue(_entry(), path=self.queue_path))

    def test_needs_human_review_statuses(self):
        self.assertTrue(review_queue.needs_human_review("REVIEW_REQUIRED"))
        self.assertTrue(review_queue.needs_human_review("DRAFT_SAVED"))
        self.assertTrue(review_queue.needs_human_review("review_required"))
        self.assertFalse(review_queue.needs_human_review("APPLIED"))
        self.assertFalse(review_queue.needs_human_review(""))
        self.assertFalse(review_queue.needs_human_review(None))


if __name__ == "__main__":
    unittest.main()
