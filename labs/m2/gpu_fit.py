#!/usr/bin/env python3
"""Estimate whether a model fits a GPU.

    gpu_fit.py matrix                      weights of every model at every precision
    gpu_fit.py fit <request.json>          memory estimate for one request, against every GPU
    gpu_fit.py report <dir> --out <file>   one table for every request file in <dir>

The estimate has three parts:

    weights   = parameters x bytes per parameter
    KV cache  = 2 x layers x kv_heads x head_dim x context_tokens x 2 bytes x concurrent_requests
    overhead  = a fixed allowance you choose (runtime, CUDA context, working memory)

1 GB here is 2^30 bytes, the unit nvidia-smi uses (as MiB). The result is a starting
point for a decision, not a measurement: real servers reserve and fragment memory in
their own ways. Standard library only.
"""
import argparse
import glob
import json
import os
import sys

GB = 2 ** 30
BYTES_PER_PARAMETER = {"fp16": 2.0, "int8": 1.0, "4bit": 0.5}
KV_BYTES_PER_VALUE = 2  # the cache is kept in 16-bit floats, whatever the weight precision
REQUIRED = ("team", "model", "precision", "context_tokens", "concurrent_requests", "runtime_overhead_gb")
HERE = os.path.dirname(os.path.abspath(__file__))


class InputError(Exception):
    """A request, model or GPU file is wrong. The message is shown to the learner."""


def load_json(path):
    try:
        with open(path) as f:
            data = json.load(f)
    except FileNotFoundError:
        raise InputError(f"file not found: {path}")
    except json.JSONDecodeError as e:
        raise InputError(f"{path} is not valid JSON: {e}")
    return {k: v for k, v in data.items() if not k.startswith("_")}


def weights_gb(model, precision):
    if precision not in BYTES_PER_PARAMETER:
        raise InputError(f"unknown precision '{precision}'; use one of: {', '.join(BYTES_PER_PARAMETER)}")
    return model["parameters"] * BYTES_PER_PARAMETER[precision] / GB


def kv_cache_gb(model, context_tokens, concurrent_requests):
    head_dim = model["hidden_size"] // model["attention_heads"]
    per_token = 2 * model["layers"] * model["kv_heads"] * head_dim * KV_BYTES_PER_VALUE
    return per_token * context_tokens * concurrent_requests / GB


def estimate(request, models, gpus):
    for field in REQUIRED:
        if field not in request:
            raise InputError(f"the request has no '{field}' field")
    if request["model"] not in models:
        raise InputError(f"unknown model '{request['model']}'; use one of: {', '.join(models)}")
    model = models[request["model"]]
    context = request["context_tokens"]
    if context > model["max_context_tokens"]:
        raise InputError(
            f"context_tokens {context} is more than {request['model']} supports ({model['max_context_tokens']})")
    if request["concurrent_requests"] < 1:
        raise InputError("concurrent_requests must be 1 or more")
    weights = weights_gb(model, request["precision"])
    cache = kv_cache_gb(model, context, request["concurrent_requests"])
    overhead = float(request["runtime_overhead_gb"])
    total = weights + cache + overhead
    return {
        "team": request["team"],
        "model": request["model"],
        "precision": request["precision"],
        "context_tokens": context,
        "concurrent_requests": request["concurrent_requests"],
        "weights_gb": weights,
        "kv_cache_gb": cache,
        "overhead_gb": overhead,
        "total_gb": total,
        "fits": {key: total <= gpu["memory_gb"] for key, gpu in gpus.items()},
        "free_gb": {key: gpu["memory_gb"] - total for key, gpu in gpus.items()},
    }


def cmd_matrix(models, gpus, _args):
    print("Weights only, in GB. No KV cache, no overhead.")
    print(f"{'MODEL':<16}{'PARAMETERS':>12}" + "".join(f"{p:>10}" for p in BYTES_PER_PARAMETER))
    for key, model in models.items():
        billions = f"{model['parameters'] / 1e9:.2f} B"
        print(f"{key:<16}{billions:>12}" + "".join(f"{weights_gb(model, p):>10.2f}" for p in BYTES_PER_PARAMETER))
    print()
    print("GPU memory, in GB: " + ", ".join(f"{k} {g['memory_gb']}" for k, g in gpus.items()))


def cmd_fit(models, gpus, args):
    e = estimate(load_json(args.request), models, gpus)
    print(f"Request: team {e['team']}, model {e['model']}, {e['precision']}, "
          f"{e['context_tokens']} context tokens, {e['concurrent_requests']} concurrent request(s)")
    print()
    print(f"  Weights    {e['weights_gb']:>8.2f} GB")
    print(f"  KV cache   {e['kv_cache_gb']:>8.2f} GB")
    print(f"  Overhead   {e['overhead_gb']:>8.2f} GB")
    print(f"  Total      {e['total_gb']:>8.2f} GB")
    print()
    print(f"{'GPU':<6}{'MEMORY':>8}{'FITS':>7}{'FREE':>13}")
    for key, gpu in gpus.items():
        fits = "yes" if e["fits"][key] else "no"
        print(f"{key:<6}{gpu['memory_gb']:>5} GB{fits:>7}{e['free_gb'][key]:>10.2f} GB")


def cmd_report(models, gpus, args):
    files = sorted(glob.glob(os.path.join(args.directory, "*.json")))
    if not files:
        raise InputError(f"no request files (*.json) in {args.directory}")
    lines = [
        "# GPU fit report",
        "",
        "Estimates, not measurements. Weights + KV cache + overhead, 1 GB = 2^30 bytes.",
        "",
        "| Team | Model | Precision | Context | Concurrent | Total GB | " + " | ".join(gpus) + " |",
        "|---|---|---|---|---|---|" + "---|" * len(gpus),
    ]
    for path in files:
        e = estimate(load_json(path), models, gpus)
        cells = " | ".join("fits" if e["fits"][k] else "no" for k in gpus)
        lines.append(f"| {e['team']} | {e['model']} | {e['precision']} | {e['context_tokens']} | "
                     f"{e['concurrent_requests']} | {e['total_gb']:.2f} | {cells} |")
    text = "\n".join(lines) + "\n"
    with open(args.out, "w") as f:
        f.write(text)
    print(f"wrote {args.out} ({len(files)} request(s))")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Estimate whether a model fits a GPU.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("matrix", help="weights of every model at every precision")
    fit = sub.add_parser("fit", help="estimate one request")
    fit.add_argument("request")
    report = sub.add_parser("report", help="one table for every request in a directory")
    report.add_argument("directory")
    report.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        models = load_json(os.path.join(HERE, "models.json"))
        gpus = load_json(os.path.join(HERE, "gpus.json"))
        {"matrix": cmd_matrix, "fit": cmd_fit, "report": cmd_report}[args.command](models, gpus, args)
    except InputError as e:
        print(f"gpu-fit: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
