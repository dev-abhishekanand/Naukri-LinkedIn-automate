import json
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

import server


class ServerSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.UnifiedDashboardHandler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_root_serves_html(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            body = resp.read().decode("utf-8", errors="replace")
            self.assertIn("<html", body.lower())

    def test_api_status_returns_json(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/status", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertIsInstance(data, dict)


if __name__ == "__main__":
    unittest.main()
