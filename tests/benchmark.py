"""Measure complete, sequential CLI invocations on the same laptop."""
import argparse
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import time

parser = argparse.ArgumentParser()
parser.add_argument("--runs", type=int, default=50)
args = parser.parse_args()
if args.runs < 5:
    parser.error("use at least five runs")
original = shutil.which("omarchy-battery-status")
if not original:
    parser.error("Omarchy is required")
commands = {
    "Omarchy": [original, "--shell"],
    "Blood": [Path(os.getenv("BINARY", "build/omarchy-blood")).resolve(), "battery", "--shell"],
}
samples = {name: [] for name in commands}
for index in range(args.runs + 5):
    results = {}
    for name in list(commands)[::1 if index % 2 else -1]:
        start = time.perf_counter_ns()
        out = subprocess.check_output(commands[name], timeout=5)
        elapsed = (time.perf_counter_ns() - start) / 1e6
        if not out.startswith(b"percentage\t") or b"state\t" not in out:
            parser.error(f"{name} returned no battery data. Check UPower and sysfs access.")
        if index >= 5:
            samples[name].append(elapsed)
        results[name] = out
    if index == 5:
        print("First measured pair matches byte-for-byte:", results["Omarchy"] == results["Blood"])
for name, data in samples.items():
    print(f"{name} n={len(data)} median={statistics.median(data):.3f} ms "
          f"p95={statistics.quantiles(data, n=100, method='inclusive')[94]:.3f} ms")
print(f"Ratio of medians: {statistics.median(samples['Omarchy']) / statistics.median(samples['Blood']):.2f}x")
