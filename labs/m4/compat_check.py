#!/usr/bin/env python3
"""Check whether a CUDA version in a container image can run on a host driver.

    compat_check.py table              the minimum driver for each CUDA version (NVIDIA's published table)
    compat_check.py plan <plan.json>   one verdict per image in the plan

A plan names the driver on the host and the CUDA version inside each image:

    { "host_driver": "535.129.03",
      "images": [ { "image": "nvidia/cuda:12.4.1-base-ubuntu22.04", "cuda": "12.4.1" } ] }

Verdicts:
    yes      the driver is at or above the minimum NVIDIA lists for that CUDA version
    limited  the driver is below that minimum but inside the range NVIDIA lists for the
             same CUDA major version (minor version compatibility)
    no       the driver is below the minimum for the whole CUDA major version. Some
             images still allow a start on data center GPUs (forward compatibility);
             read the image's NVIDIA_REQUIRE_CUDA to see.

The table is read from cuda-driver-table.json beside this script. Standard library only.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


class InputError(Exception):
    """A plan or a version is wrong. The message is shown to the learner."""


def parse(version):
    if not isinstance(version, str) or not re.fullmatch(r"\d+(\.\d+)*", version):
        raise InputError(f"'{version}' is not a version number such as 535.129.03")
    return [int(part) for part in version.split(".")]


def at_least(version, minimum):
    a, b = parse(version), parse(minimum)
    width = max(len(a), len(b))
    return a + [0] * (width - len(a)) >= b + [0] * (width - len(b))


def load_table(path):
    with open(path) as f:
        return json.load(f)


def verdict(driver, cuda, table):
    parse(driver)
    family = str(parse(cuda)[0])
    families = table["family_minimum_driver"]
    if family not in families:
        raise InputError(f"no data for CUDA {cuda}; the table covers CUDA {', '.join(sorted(families))}")
    family_min = families[family]
    exact_min = table["minimum_driver"].get(cuda)
    if exact_min and at_least(driver, exact_min):
        return {"runs": "yes", "why": f"driver {driver} is at or above the minimum {exact_min}"}
    if not at_least(driver, family_min):
        return {"runs": "no", "why": f"below the CUDA {family}.x minimum {family_min}; "
                "allowed only where the image and the GPU permit forward compatibility"}
    if exact_min:
        return {"runs": "limited",
                "why": f"below the minimum {exact_min}; inside the CUDA {family}.x range ({family_min} or newer)"}
    return {"runs": "yes", "why": f"no row for {cuda}; driver meets the CUDA {family}.x family minimum {family_min}"}


def cmd_table(table, _args):
    print(f"{'CUDA':<10}MINIMUM DRIVER")
    for cuda, driver in table["minimum_driver"].items():
        print(f"{cuda:<10}{driver}")
    print()
    print("Minimum driver for a whole CUDA major version (minor version compatibility):")
    for family, driver in table["family_minimum_driver"].items():
        print(f"  CUDA {family}.x  {driver} or newer")


def cmd_plan(table, args):
    try:
        with open(args.plan) as f:
            plan = json.load(f)
    except FileNotFoundError:
        raise InputError(f"file not found: {args.plan}")
    except json.JSONDecodeError as e:
        raise InputError(f"{args.plan} is not valid JSON: {e}")
    if "host_driver" not in plan:
        raise InputError("the plan has no 'host_driver' field")
    images = plan.get("images") or []
    if not images:
        raise InputError("the plan has no images")
    driver = plan["host_driver"]
    print(f"Host driver: {driver}")
    print()
    print(f"{'CUDA':<9}{'RUNS':<9}{'WHY'}")
    for item in images:
        if "cuda" not in item:
            raise InputError("an image in the plan has no 'cuda' field")
        v = verdict(driver, item["cuda"], table)
        print(f"{item['cuda']:<9}{v['runs']:<9}{v['why']}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check CUDA versions against a host driver.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("table", help="print the minimum driver table")
    plan = sub.add_parser("plan", help="check every image in a plan file")
    plan.add_argument("plan")
    args = parser.parse_args(argv)
    try:
        table = load_table(os.path.join(HERE, "cuda-driver-table.json"))
        {"table": cmd_table, "plan": cmd_plan}[args.command](table, args)
    except InputError as e:
        print(f"compat-check: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
