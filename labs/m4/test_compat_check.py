import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compat_check as c

TABLE = c.load_table(os.path.join(HERE, "cuda-driver-table.json"))


class Versions(unittest.TestCase):
    def test_versions_compare_by_number_not_text(self):
        self.assertTrue(c.at_least("550.54.15", "550.54.14"))
        self.assertTrue(c.at_least("570.124.06", "570.26"))      # 124 > 26, although "1" < "2" as text
        self.assertFalse(c.at_least("535.129.03", "550.54.14"))
        self.assertTrue(c.at_least("580.65.06", "580"))

    def test_a_malformed_version_is_rejected(self):
        with self.assertRaises(c.InputError):
            c.at_least("five-thirty-five", "525")


class Verdict(unittest.TestCase):
    def test_driver_at_or_above_the_minimum_is_yes(self):
        self.assertEqual(c.verdict("550.54.15", "12.4.1", TABLE)["runs"], "yes")
        self.assertEqual(c.verdict("580.65.06", "12.4.1", TABLE)["runs"], "yes")

    def test_a_newer_driver_runs_an_older_cuda(self):
        self.assertEqual(c.verdict("535.129.03", "11.8.0", TABLE)["runs"], "yes")

    def test_below_the_minimum_but_inside_the_family_range_is_limited(self):
        v = c.verdict("535.129.03", "12.4.1", TABLE)
        self.assertEqual(v["runs"], "limited")
        self.assertIn("550.54.15", v["why"])

    def test_below_the_family_minimum_is_no(self):
        v = c.verdict("535.129.03", "13.0.0", TABLE)
        self.assertEqual(v["runs"], "no")
        self.assertIn("580", v["why"])

    def test_a_version_with_no_row_uses_the_family_minimum(self):
        v = c.verdict("580.65.06", "13.0.0", TABLE)
        self.assertEqual(v["runs"], "yes")
        self.assertIn("family", v["why"])

    def test_an_unknown_cuda_family_is_rejected(self):
        with self.assertRaises(c.InputError):
            c.verdict("580.65.06", "9.2.0", TABLE)


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, os.path.join(HERE, "compat_check.py"), *args],
                              capture_output=True, text=True)

    def plan(self, d, driver, images):
        f = os.path.join(d, "plan.json")
        json.dump({"host_driver": driver, "images": images}, open(f, "w"))
        return f

    def test_table_prints_the_minimum_driver_rows(self):
        p = self.run_cli("table")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertRegex(p.stdout, r"12\.4\.1\s+550\.54\.15")

    def test_plan_prints_one_row_per_image(self):
        with tempfile.TemporaryDirectory() as d:
            f = self.plan(d, "535.129.03", [
                {"image": "nvidia/cuda:11.8.0-base-ubuntu22.04", "cuda": "11.8.0"},
                {"image": "nvidia/cuda:12.4.1-base-ubuntu22.04", "cuda": "12.4.1"},
                {"image": "nvidia/cuda:13.0.0-base-ubuntu24.04", "cuda": "13.0.0"}])
            p = self.run_cli("plan", f)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertRegex(p.stdout, r"11\.8\.0\s+yes")
            self.assertRegex(p.stdout, r"12\.4\.1\s+limited")
            self.assertRegex(p.stdout, r"13\.0\.0\s+no")

    def test_plan_without_host_driver_exits_1_with_a_message(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "plan.json")
            json.dump({"images": []}, open(f, "w"))
            p = self.run_cli("plan", f)
            self.assertEqual(p.returncode, 1)
            self.assertIn("host_driver", p.stderr)
            self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
