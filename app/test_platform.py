"""The public checkout must work with an empty data directory and no GPU for intake."""
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from server import Handler
from studio.store import read, save
from ten.run import progress


class Platform(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "ten"
        for key in ("ten.planning.ROOT", "ten.api.ROOT", "eleven.shelf.ROOT", "atlas.library8.DB"):
            value = self.root / "test.sqlite3" if key.endswith(".DB") else self.root
            change = patch(key, value)
            change.start()
            self.addCleanup(change.stop)
        quiet = patch.object(Handler, "log_message")
        quiet.start()
        self.addCleanup(quiet.stop)
        web = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(web.server_close)
        self.url = "http://127.0.0.1:" + str(web.server_port)
        thread = Thread(target=web.serve_forever, args=(.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(web.shutdown)

    def request(self, path, data=None, mime="application/zip"):
        req = Request(self.url + path, data, {"Content-Type": mime})
        with urlopen(req, timeout=10) as response:
            raw = response.read()
            if response.headers.get_content_type() == "application/json":
                return json.loads(raw)
            return raw

    def test_empty_home_and_samples(self):
        self.assertIn("环境影响报告智能编制平台", self.request("/").decode())
        first = self.request("/ten/home")
        self.assertEqual(first["projects"], [])
        self.assertEqual(set(first["samples"]), {"road", "solar", "industry"})
        for key in first["samples"]:
            with self.subTest(key=key):
                zipped = self.request("/ten/sample/" + key + ".zip")
                uid = self.request("/ten/upload", zipped)["id"]
                p = self.request("/ten/view/" + uid)
                self.assertEqual((p["profile"], p["edition"]), (key, 11))
                self.assertEqual(len(p["items"]), 9)
                self.assertFalse(p["pending"] or p["confirm"])
                self.assertTrue(p["plan"] and p["needs"])
                query = urlencode(dict(project=uid, q=p["name"]))
                result = self.request("/ten/shelf?" + query)
                self.assertEqual(result["doc"], uid)
                self.assertTrue(result["total"])
        self.assertEqual(len(self.request("/ten/home")["projects"]), 3)

    def test_book_deduplicates_and_stays_outside_projects(self):
        data = ('--example\r\nContent-Disposition: form-data; name="file"; filename="guide.txt"\r\n'
                'Content-Type: text/plain\r\n\r\n沿线噪声与车型分布。\r\n--example--\r\n').encode()
        for _ in range(2):
            self.request("/atlas/book-import", data, "multipart/form-data; boundary=example")
        books = self.request("/ten/shelf?scope=books&" + urlencode(dict(q="噪声 车型")))
        self.assertEqual(len(books["docs"]), 1)
        self.assertEqual(books["total"], 1)
        self.assertEqual(self.request("/ten/shelf")["docs"], [])

    def test_rejected_upload_is_not_listed(self):
        with self.assertRaises(HTTPError) as err:
            self.request("/ten/upload", b"invalid zip")
        self.assertEqual(err.exception.code, 400)
        self.assertEqual(self.request("/ten/home")["projects"], [])

    def test_stage_progress_does_not_leak(self):
        self.root.mkdir()
        save(self.root, "status", dict(done=5, total=6))
        progress(self.root, "独立审查", "核对", current=2, count=4)
        self.assertEqual(read(self.root, "status")["current"], 2)
        progress(self.root, "审阅导出", "完成", 1, phase="ready")
        status = read(self.root, "status")
        self.assertEqual(status["done"], status["total"])
        self.assertNotIn("current", status)
        self.assertNotIn("count", status)
