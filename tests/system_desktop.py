"""Compare the installed Omarchy bar protocol on entirely synthetic proc data."""
from pathlib import Path
import argparse
import os
import statistics
import subprocess
import tempfile
import time


parser = argparse.ArgumentParser()
parser.add_argument("--benchmark", action="store_true", help="time 100 pairs after protocol checks")
args = parser.parse_args()
base = Path(os.environ.get("OMARCHY_PATH") or "/usr/share/omarchy")
binary = Path("build/omarchy-blood").resolve()
reference = (base / "bin/omarchy-system-stats").read_text()
if "--bar-widget" not in reference:
    raise SystemExit("Omarchy with the system stats bar protocol is required")
# Replace only data source paths in a temporary copy, leaving the installed
# script alone. The comparison never needs the desktop or a real process list.
for name in ("stat", "meminfo", "loadavg"):
    path = "/proc/" + name
    if path not in reference:
        raise SystemExit("Review the updated Omarchy stats data sources")
    # The newer single-awk implementation compares FILENAME to literals
    # inside single quotes. Use the same relative name there and in argv.
    reference = reference.replace(path, "proc/" + name)
if "/proc/" in reference:
    raise SystemExit("Unmapped Omarchy data source")

with tempfile.TemporaryDirectory() as tmp:
    proc = Path(tmp) / "proc"
    proc.mkdir()
    script = Path(tmp) / "omarchy-system-stats"
    script.write_text(reference)
    original = ["/bin/bash", str(script), "--bar-widget"]
    rewritten = [binary, "system", "--bar-widget"]
    env = dict(PATH="/usr/bin:/bin", LC_ALL="C", HOME=tmp, OMARCHY_BLOOD_SYSTEM_ROOT=tmp)
    count = 0
    for fields in ["10 0 5 745", "80 2 0 3 4 5 6 7 11 1", "990000000 0 1 8000000000 5 2 0 0 0 0"]:
        (proc / "stat").write_text(f"cpu  {fields}\ncpu0 10 5 6 7\n")
        for available in [0, 16384, 1212416, 4194304, 5406720, 8388608]:
            (proc / "meminfo").write_text(
                f"MemTotal: 8388608 kB\nMemFree: 0 kB\nMemAvailable: {available} kB\n")
            for load in ["0.00", "12.37"]:
                (proc / "loadavg").write_text(f"{load} 0.50 0.25 1/300 400\n")
                ref = subprocess.check_output(original, cwd=tmp, env=env, timeout=5)
                out = subprocess.check_output(rewritten, cwd=tmp, env=env, timeout=5)
                if not ref or ref != out:
                    raise SystemExit(f"Stats bar output mismatch on synthetic case {count + 1}")
                count += 1
    print(f"{count} matching Omarchy system bar outputs")
    if args.benchmark:
        # Time entire fresh processes with the same warmed fixtures. Do not
        # compare the raw bar query with a time-based CPU sample or the GUI.
        commands = {"Omarchy": original, "Blood": rewritten}
        samples = {name: [] for name in commands}
        for i in range(-6, 100):
            output = {}
            for name in list(commands)[::1 if i % 2 else -1]:
                start = time.perf_counter_ns()
                output[name] = subprocess.check_output(commands[name], cwd=tmp, env=env)
                elapsed = (time.perf_counter_ns() - start) / 1e6
                if i >= 0:
                    samples[name].append(elapsed)
            if output["Omarchy"] != output["Blood"]:
                raise SystemExit("Outputs changed during measurement")
        for name, times in samples.items():
            print(f"{name} n={len(times)} median={statistics.median(times):.3f} ms "
                  f"p95={statistics.quantiles(times, n=100, method='inclusive')[94]:.3f} ms")
        print(f"Ratio of medians: {statistics.median(samples['Omarchy']) / statistics.median(samples['Blood']):.2f}x")
