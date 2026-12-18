#!/usr/bin/env python3
"""Turn a week of GPU allocation into money.

    gpu_cost.py report --prices <prices.json> --out <report.md>

It reads fleet-week.json beside this script (sample data: GPU hours each team held, and
how much of that time the GPUs worked) and a price file you write, with one price per
GPU hour for each pool, for example {"t4": 0.35, "a100": 3.67}.

For each team it works out:

    cost                      allocated GPU hours x price
    idle cost                 the share of that cost that paid for idle time
    cost per useful GPU hour  price / average utilisation

Standard library only. The numbers are arithmetic on your prices and the sample data.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


class InputError(Exception):
    """A price or fleet file is wrong. The message is shown to the learner."""


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        raise InputError(f"file not found: {path}")
    except json.JSONDecodeError as e:
        raise InputError(f"{path} is not valid JSON: {e}")


def team_row(team, prices):
    pool = team["pool"]
    if pool not in prices:
        raise InputError(f"no price for pool '{pool}'; the price file has: {', '.join(prices) or 'nothing'}")
    used = team["average_utilisation"]
    if not 0 <= used <= 1:
        raise InputError(f"average_utilisation of {team['team']} must be between 0 and 1, not {used}")
    price = float(prices[pool])
    cost = team["allocated_gpu_hours"] * price
    return {
        "team": team["team"], "pool": pool, "hours": team["allocated_gpu_hours"], "used": used,
        "cost": cost, "idle_cost": cost * (1 - used),
        "cost_per_useful_gpu_hour": (price / used) if used > 0 else None,
    }


def cmd_report(args):
    fleet = load(os.path.join(HERE, "fleet-week.json"))
    prices = {k: v for k, v in load(args.prices).items() if not k.startswith("_")}
    rows = [team_row(t, prices) for t in fleet["teams"]]
    lines = [
        "# GPU cost report",
        "",
        f"Sample week of {fleet['hours_in_period']} hours. Prices per GPU hour: "
        + ", ".join(f"{k} {float(v):.2f}" for k, v in prices.items()) + ".",
        "",
        "| Team | Pool | GPU hours | Used | Cost | Idle cost | Cost per useful GPU hour |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        useful = f"{r['cost_per_useful_gpu_hour']:.2f}" if r["cost_per_useful_gpu_hour"] is not None else "n/a"
        lines.append(f"| {r['team']} | {r['pool']} | {r['hours']} | {r['used']:.0%} | {r['cost']:.2f} | "
                     f"{r['idle_cost']:.2f} | {useful} |")
    total, idle = sum(r["cost"] for r in rows), sum(r["idle_cost"] for r in rows)
    lines.append(f"| **Total** | | | | {total:.2f} | {idle:.2f} | |")
    lines += ["", f"Idle share of the bill: {idle / total:.0%}." if total else ""]
    with open(args.out, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"wrote {args.out}: total {total:.2f}, of which idle {idle:.2f}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Turn a week of GPU allocation into money.")
    sub = parser.add_subparsers(dest="command", required=True)
    rep = sub.add_parser("report")
    rep.add_argument("--prices", required=True)
    rep.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        cmd_report(args)
    except InputError as e:
        print(f"gpu-cost: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
