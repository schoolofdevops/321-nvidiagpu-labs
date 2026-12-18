import json, os, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gpu_cost as g

FLEET = json.load(open(os.path.join(HERE, "fleet-week.json")))
PRICES = {"t4": 0.5, "a100": 4.0}


class Rows(unittest.TestCase):
    def test_cost_is_allocated_hours_times_price(self):
        r = g.team_row(FLEET["teams"][0], PRICES)
        self.assertAlmostEqual(r["cost"], 336 * 0.5)

    def test_idle_cost_is_the_unused_share(self):
        r = g.team_row(FLEET["teams"][0], PRICES)
        self.assertAlmostEqual(r["idle_cost"], 336 * 0.5 * 0.92)

    def test_cost_per_useful_hour_divides_by_used_hours(self):
        r = g.team_row(FLEET["teams"][2], PRICES)          # a100, 30 % used
        self.assertAlmostEqual(r["cost_per_useful_gpu_hour"], 4.0 / 0.30)

    def test_zero_utilisation_has_no_useful_hour_price(self):
        r = g.team_row({"team": "x", "pool": "t4", "gpus": 1, "allocated_gpu_hours": 10, "average_utilisation": 0}, PRICES)
        self.assertIsNone(r["cost_per_useful_gpu_hour"])

    def test_unknown_pool_is_rejected_by_name(self):
        with self.assertRaisesRegex(g.InputError, "h100"):
            g.team_row({"team": "x", "pool": "h100", "gpus": 1, "allocated_gpu_hours": 10, "average_utilisation": 0.5}, PRICES)

    def test_utilisation_outside_0_to_1_is_rejected(self):
        with self.assertRaises(g.InputError):
            g.team_row({"team": "x", "pool": "t4", "gpus": 1, "allocated_gpu_hours": 10, "average_utilisation": 55}, PRICES)


class Cli(unittest.TestCase):
    def run_cli(self, *a):
        return subprocess.run([sys.executable, os.path.join(HERE, "gpu_cost.py"), *a], capture_output=True, text=True)

    def test_report_writes_a_table_with_a_total(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "prices.json"); json.dump(PRICES, open(p, "w"))
            out = os.path.join(d, "r.md")
            r = self.run_cli("report", "--prices", p, "--out", out)
            self.assertEqual(r.returncode, 0, r.stderr)
            text = open(out).read()
            self.assertIn("| research | t4 | 336 | 8% | 168.00 | 154.56 |", text)
            self.assertIn("| **Total** |", text)
            self.assertIn("3024.00", text)                  # 168 + 168 + 2688

    def test_missing_price_file_exits_1_with_a_message(self):
        r = self.run_cli("report", "--prices", "/nonexistent.json", "--out", "/tmp/x.md")
        self.assertEqual(r.returncode, 1)
        self.assertIn("file not found", r.stderr)
        self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
