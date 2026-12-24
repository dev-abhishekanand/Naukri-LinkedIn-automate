"""Regression tests for Naukri AutoApply reliability fixes (no live applies)."""
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class FakeLocator:
    def __init__(self, count=0, text="", visible=False, enabled=True):
        self._count = count
        self._text = text
        self._visible = visible
        self._enabled = enabled
        self.first = self

    def count(self):
        return self._count

    def inner_text(self):
        return self._text

    def is_visible(self):
        return self._visible

    def is_enabled(self):
        return self._enabled


class FakePage:
    def __init__(self, mapping):
        self._mapping = mapping

    def locator(self, selector):
        return self._mapping.get(selector, FakeLocator())


class TestAtomicWrite(unittest.TestCase):
    def test_atomic_write_json_roundtrip(self):
        from optimizer.storage import atomic_write_json

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "state.json"
            atomic_write_json(p, {"a": 1})
            self.assertEqual(json.loads(p.read_text(encoding="utf-8")), {"a": 1})
            atomic_write_json(p, {"a": 2})
            self.assertEqual(json.loads(p.read_text(encoding="utf-8")), {"a": 2})
            leftovers = [x.name for x in Path(td).iterdir() if x.name != "state.json"]
            self.assertEqual(leftovers, [])


class TestRunLock(unittest.TestCase):
    def test_second_thread_cannot_acquire_while_held(self):
        from optimizer.runlock import naukri_apply_lock

        results = {}
        with naukri_apply_lock() as acquired:
            self.assertTrue(acquired)

            def contender():
                with naukri_apply_lock() as got:
                    results["got"] = got

            t = threading.Thread(target=contender)
            t.start()
            t.join(timeout=10)
            self.assertEqual(results.get("got"), False)
        # Released after exit: a fresh acquire succeeds.
        with naukri_apply_lock() as acquired2:
            self.assertTrue(acquired2)

    def test_reentrant_same_thread(self):
        from optimizer.runlock import naukri_apply_lock

        with naukri_apply_lock() as outer:
            self.assertTrue(outer)
            with naukri_apply_lock() as inner:
                self.assertTrue(inner)


class TestLedger(unittest.TestCase):
    def test_append_and_read_summary(self):
        import optimizer.ledger as ledger

        old_dir = ledger.RUNS_DIR
        with tempfile.TemporaryDirectory() as td:
            ledger.RUNS_DIR = Path(td)
            try:
                ledger.append_run_event({"event": "run_started", "engine": "naukri360", "run_id": "r1"})
                ledger.append_run_event({"event": "run_finished", "engine": "naukri360", "run_id": "r1", "applied": 3})
                summaries = ledger.read_recent_run_summaries(limit=5)
                self.assertEqual(len(summaries), 1)
                self.assertEqual(summaries[0]["run_id"], "r1")
                self.assertEqual(summaries[0]["applied"], 3)
            finally:
                ledger.RUNS_DIR = old_dir


class TestConfirmation(unittest.TestCase):
    def test_success_text_confirms(self):
        from optimizer.browser import naukri_apply_confirmed

        page = FakePage({"text=/successfully applied/i": FakeLocator(count=1, visible=True)})
        confirmed, reason = naukri_apply_confirmed(page)
        self.assertTrue(confirmed)
        self.assertEqual(reason, "success_text")

    def test_button_applied_confirms(self):
        from optimizer.browser import naukri_apply_confirmed

        page = FakePage({"#apply-button": FakeLocator(count=1, text="Applied")})
        confirmed, reason = naukri_apply_confirmed(page)
        self.assertTrue(confirmed)
        self.assertEqual(reason, "button_applied")

    def test_plain_page_does_not_confirm(self):
        from optimizer.browser import naukri_apply_confirmed

        page = FakePage({"#apply-button": FakeLocator(count=1, text="Apply")})
        confirmed, reason = naukri_apply_confirmed(page)
        self.assertFalse(confirmed)
        self.assertEqual(reason, "not_confirmed")


class TestScoringThreshold(unittest.TestCase):
    def test_strong_react_jd_is_eligible(self):
        from optimizer.naukri360 import score_job_0_100

        jd = (
            "We need a React Developer with TypeScript, Next.js, Redux Toolkit, Tailwind CSS, "
            "REST API, GraphQL, Jest, React Testing Library, Node.js, HTML5, CSS3 experience."
        )
        scored = score_job_0_100("React Developer", jd, {"match_threshold": 70})
        self.assertGreaterEqual(scored["score"], 70)
        self.assertTrue(scored["eligible"])

    def test_blocklisted_domain_rejected(self):
        from optimizer.naukri360 import score_job_0_100

        scored = score_job_0_100("Java Backend Developer", "Spring Boot Java", {"match_threshold": 70})
        self.assertFalse(scored["eligible"])
        self.assertEqual(scored["score"], 25)


class TestSchedulerState(unittest.TestCase):
    def test_attempts_preserved_and_cleared_on_complete(self):
        import dashboard_lib.scheduler as sched

        old_path = sched.SCHEDULER_STATE_PATH
        with tempfile.TemporaryDirectory() as td:
            sched.SCHEDULER_STATE_PATH = Path(td) / "scheduler_state.json"
            try:
                self.assertEqual(sched._record_slot_attempt("2026-12-24 09:00"), 1)
                self.assertEqual(sched._record_slot_attempt("2026-12-24 09:00"), 2)
                self.assertEqual(sched._slot_attempts("2026-12-24 09:00"), 2)
                sched._record_slot_failure("2026-12-24 09:00", "exit_code=1")
                state = sched._load_scheduler_state()
                self.assertEqual(state["failed"]["2026-12-24 09:00"], "exit_code=1")
                sched._mark_slot_completed("2026-12-24 09:00")
                state = sched._load_scheduler_state()
                self.assertIn("2026-12-24 09:00", state["completed"])
                self.assertNotIn("2026-12-24 09:00", state["attempts"])
                self.assertNotIn("2026-12-24 09:00", state["failed"])
                self.assertEqual(sched._load_completed_slots(), {"2026-12-24 09:00"})
            finally:
                sched.SCHEDULER_STATE_PATH = old_path


class TestAutoApplyBusySkip(unittest.TestCase):
    def test_busy_lock_returns_skipped_without_applying(self):
        from optimizer.runlock import naukri_apply_lock
        from optimizer.naukri360 import run_naukri360_auto_apply

        with naukri_apply_lock() as acquired:
            self.assertTrue(acquired)
            # Same thread is re-entrant for the lock itself, so exercise the
            # busy path via a contender thread instead.
            results = {}

            def contender():
                results["res"] = run_naukri360_auto_apply("default", max_apply=1)

            t = threading.Thread(target=contender)
            t.start()
            t.join(timeout=10)
            res = results.get("res") or {}
            self.assertTrue(res.get("skipped"))
            self.assertEqual(res.get("reason"), "apply_lock_busy")
            self.assertEqual(res.get("applied"), 0)


if __name__ == "__main__":
    unittest.main()
