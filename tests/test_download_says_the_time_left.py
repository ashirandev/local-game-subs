# -*- coding: utf-8 -*-
"""The download line says how long is left, and a resumed download does not lie about its speed.

WHY. A player on 1 Dec 2026 decided setup had frozen, with no window anywhere. It had not: it was
downloading the 4.1 GB model at 2 MB/s, about 35 minutes, and the line showed a percentage and a
speed but not the one number that says whether to wait. The line now ends in the time left.

The speed used to divide everything on disk by the time this run had taken, so a download resumed
at 3 GB showed thousands of MB/s in its first second -- and a time left built on that speed would
say "under a minute" to the one player who had already waited once. Only what came down in this
run counts now, and the test below that drives download() checks the start it is given is the
size that was already on disk.
"""
import io
import os
import shutil
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, __file__.rsplit("tests", 1)[0] + "src")
from gamesubs import server  # noqa: E402

MB = 1048576
GB = 1073741824
BODY = bytes(range(256)) * 200          # 51,200 bytes


class TheLine(unittest.TestCase):

    def test_the_players_download_says_the_minutes_left(self):
        # 4.1 GB at 2 MB/s, one minute in
        total = int(4.1 * GB)
        got = 120 * MB
        line = server.progress_line(got, total, 0, 60.0)
        self.assertIn("2.0 MB/s", line)
        self.assertIn("about 34 min left", line)

    def test_a_resumed_download_counts_only_this_run(self):
        total = int(4.1 * GB)
        start = 3 * GB
        line = server.progress_line(start + 20 * MB, total, start, 10.0)
        self.assertIn("2.0 MB/s", line)
        # (4.1 GB - 3 GB - 20 MB) at 2 MB/s is 553 s
        self.assertIn("about 9 min left", line)

    def test_the_first_seconds_do_not_guess(self):
        self.assertIn("working out the time left", server.progress_line(3 * MB, GB, 0, 1.0))
        self.assertIn("working out the time left", server.progress_line(5 * MB, GB, 5 * MB, 10.0))

    def test_short_and_long_waits_read_plainly(self):
        self.assertIn("under a minute left", server.progress_line(GB - 10 * MB, GB, 0, 100.0))
        # 4 GB at 0.5 MB/s: 8,184 s left
        line = server.progress_line(4 * MB, 4 * GB, 0, 8.0)
        self.assertIn("about 2 h 16 min left", line)

    def test_the_line_fits_an_old_console_and_the_done_line_covers_it(self):
        for args in [(1, GB, 0, 1.0), (4 * MB, 40 * GB, 0, 8.0), (GB - 1, GB, 0, 999.0)]:
            line = server.progress_line(*args)
            self.assertLessEqual(len(line), 79, line)
            self.assertGreaterEqual(server.LINE, len(line.rstrip()), line)


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        start = int(self.headers.get("Range", "bytes=0-").split("=")[1].split("-")[0])
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(BODY) - start))
        self.end_headers()
        self.wfile.write(BODY[start:])

    def log_message(self, *a):
        pass


class TheDownloadShowsIt(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 8936), H)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:8936/file.bin"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.p = os.path.join(self.d, "file.bin")
        self.calls = []
        real = server.progress_line

        def spy(*a):
            self.calls.append(a)
            return real(*a)
        self._real = real
        server.progress_line = spy
        # a clock that moves 5 s a call, so the line is due after the first chunk and the elapsed
        # time is past the few seconds the line waits before it guesses
        tick = [1000.0]

        def clock():
            tick[0] += 5.0
            return tick[0]
        self._time = server.time.time
        server.time.time = clock

    def tearDown(self):
        server.progress_line = self._real
        server.time.time = self._time

    def run_download(self):
        out, keep = io.StringIO(), sys.stdout
        sys.stdout = out
        try:
            server.download(self.url, self.p, "file.bin")
        finally:
            sys.stdout = keep
        return out.getvalue()

    def test_a_resumed_download_starts_counting_at_what_was_on_disk(self):
        io.open(self.p, "wb").write(BODY[:20000])
        out = self.run_download()
        self.assertTrue(self.calls, "download() never printed a progress line")
        got, total, start, elapsed = self.calls[-1]
        self.assertEqual((got, total, start), (len(BODY), len(BODY), 20000))
        self.assertIn("left", out)
        self.assertEqual(io.open(self.p, "rb").read(), BODY)

    def test_a_fresh_download_starts_at_zero(self):
        self.run_download()
        self.assertEqual(self.calls[-1][2], 0)


if __name__ == "__main__":
    unittest.main()
