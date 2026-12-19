#!/usr/bin/env python3
"""Tests for load.py, the load generator used in the optional real-GPU section.

load.py always calls http://localhost:8000. The test starts a fake chat server on a free port and runs a
copy of load.py with only that address replaced.
Run: python3 labs/m13/test_load.py
"""
import http.server, json, os, re, subprocess, sys, tempfile, threading, unittest

HERE = os.path.dirname(os.path.abspath(__file__))


class Fake(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        body = json.dumps({"usage": {"completion_tokens": 10}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class LoadTest(unittest.TestCase):
    def setUp(self):
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.tmp = tempfile.TemporaryDirectory()
        src = open(os.path.join(HERE, "load.py")).read()
        self.script = os.path.join(self.tmp.name, "load_copy.py")
        with open(self.script, "w") as f:
            f.write(src.replace("http://localhost:8000", "http://127.0.0.1:%d" % self.srv.server_port))

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def run_load(self, conc, total):
        out = subprocess.run([sys.executable, "-I", self.script, str(conc), str(total)],
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout.strip()

    def test_prints_one_line_with_all_fields(self):
        line = self.run_load(4, 8)
        for key in ("concurrency=4", "requests=8", "seconds=", "req_per_s=", "output_tokens_per_s=",
                    "latency_p50_s=", "latency_max_s="):
            self.assertIn(key, line)

    def test_counts_every_request(self):
        line = self.run_load(2, 10)
        self.assertEqual(re.search(r"requests=(\d+)", line).group(1), "10")

    def test_total_is_split_across_workers(self):
        line = self.run_load(4, 10)  # 10 // 4 = 2 per worker, 8 requests in all
        self.assertEqual(re.search(r"requests=(\d+)", line).group(1), "8")


if __name__ == "__main__":
    unittest.main()
