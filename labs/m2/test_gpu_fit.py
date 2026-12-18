import json, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gpu_fit as g

MODELS = g.load_json(os.path.join(HERE, "models.json"))
GPUS = g.load_json(os.path.join(HERE, "gpus.json"))


def req(**kw):
    base = dict(team="t", model="mistral-7b", precision="fp16", context_tokens=4096,
                concurrent_requests=1, runtime_overhead_gb=2)
    base.update(kw)
    return base


class Weights(unittest.TestCase):
    def test_fp16_is_two_bytes_per_parameter(self):
        self.assertAlmostEqual(g.weights_gb(MODELS["mistral-7b"], "fp16"), 7248023552 * 2 / 2**30)

    def test_int8_is_half_of_fp16_and_4bit_a_quarter(self):
        m = MODELS["qwen2.5-72b"]
        self.assertAlmostEqual(g.weights_gb(m, "int8"), g.weights_gb(m, "fp16") / 2)
        self.assertAlmostEqual(g.weights_gb(m, "4bit"), g.weights_gb(m, "fp16") / 4)

    def test_unknown_precision_is_rejected(self):
        with self.assertRaises(g.InputError):
            g.weights_gb(MODELS["mistral-7b"], "fp64")


class KvCache(unittest.TestCase):
    def test_mistral_one_request_at_4096_tokens_is_half_a_gb(self):
        self.assertAlmostEqual(g.kv_cache_gb(MODELS["mistral-7b"], 4096, 1), 0.5)

    def test_phi3_cache_is_larger_than_mistral_despite_fewer_parameters(self):
        self.assertAlmostEqual(g.kv_cache_gb(MODELS["phi-3-mini-4k"], 4096, 1), 1.5)

    def test_cache_scales_with_concurrent_requests(self):
        self.assertAlmostEqual(g.kv_cache_gb(MODELS["qwen2.5-72b"], 4096, 4), 1.25 * 4)


class Estimate(unittest.TestCase):
    def test_total_is_weights_plus_cache_plus_overhead(self):
        e = g.estimate(req(concurrent_requests=16), MODELS, GPUS)
        self.assertAlmostEqual(e["kv_cache_gb"], 8.0)
        self.assertAlmostEqual(e["total_gb"], e["weights_gb"] + 8.0 + 2)

    def test_mistral_16_requests_fits_l4_and_32_does_not(self):
        self.assertTrue(g.estimate(req(concurrent_requests=16), MODELS, GPUS)["fits"]["L4"])
        self.assertFalse(g.estimate(req(concurrent_requests=32), MODELS, GPUS)["fits"]["L4"])

    def test_72b_fp16_fits_no_single_gpu(self):
        e = g.estimate(req(model="qwen2.5-72b"), MODELS, GPUS)
        self.assertEqual(set(e["fits"].values()), {False})

    def test_context_above_model_maximum_is_rejected(self):
        with self.assertRaises(g.InputError):
            g.estimate(req(model="phi-3-mini-4k", context_tokens=8192), MODELS, GPUS)

    def test_unknown_model_is_rejected(self):
        with self.assertRaises(g.InputError):
            g.estimate(req(model="nope"), MODELS, GPUS)

    def test_missing_field_is_rejected_by_name(self):
        r = req(); del r["precision"]
        with self.assertRaisesRegex(g.InputError, "precision"):
            g.estimate(r, MODELS, GPUS)


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, os.path.join(HERE, "gpu_fit.py"), *args],
                              capture_output=True, text=True)

    def test_matrix_lists_every_model_and_precision(self):
        p = self.run_cli("matrix")
        self.assertEqual(p.returncode, 0, p.stderr)
        for word in ("phi-3-mini-4k", "mistral-7b", "qwen2.5-72b", "fp16", "int8", "4bit"):
            self.assertIn(word, p.stdout)

    def test_fit_prints_a_row_per_gpu_and_report_writes_a_file(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "research.json")
            json.dump(req(team="research"), open(f, "w"))
            p = self.run_cli("fit", f)
            self.assertEqual(p.returncode, 0, p.stderr)
            for gpu in ("L4", "A100", "H100"):
                self.assertIn(gpu, p.stdout)
            out = os.path.join(d, "fit-report.md")
            p = self.run_cli("report", d, "--out", out)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("| research |", open(out).read())

    def test_fit_columns_stay_apart_for_a_large_shortfall(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "big.json")
            json.dump(req(model="qwen2.5-72b", concurrent_requests=4), open(f, "w"))
            p = self.run_cli("fit", f)
            self.assertRegex(p.stdout, r"L4\s+24 GB\s+no\s+-118\.43 GB")

    def test_bad_request_exits_1_with_a_message_and_no_traceback(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "bad.json")
            json.dump(req(model="nope"), open(f, "w"))
            p = self.run_cli("fit", f)
            self.assertEqual(p.returncode, 1)
            self.assertIn("unknown model", p.stderr)
            self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
