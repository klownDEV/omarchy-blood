"""Verify the installed stock catalog. Print only counts and optional local timings."""
import argparse
import json
import os
from pathlib import Path
import select
from statistics import median
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns

BLOOD = Path(os.environ.get("BINARY", "build/omarchy-blood")).resolve()
BASE = Path(os.environ.get("OMARCHY_PATH") or "/usr/share/omarchy").resolve()
STOCK = BASE / "bin/omarchy"
QUERIES = ["theme", "display", "screenshot", "volume", "monitor", "network", "wifi", "window"]


def run(program, flags, env):
    start = perf_counter_ns()
    proc = subprocess.run([program, "commands", "--json", *flags], env=env, timeout=15, capture_output=True)
    elapsed = (perf_counter_ns() - start) / 1e6
    if proc.returncode:
        raise SystemExit("Cannot read the installed Omarchy or Blood command catalog")
    return elapsed, proc.stdout


def catalog(env, extra, rounds):
    times = ([], [])
    expected = None
    identical = True
    for i in range(rounds + 1):
        for j in ([1, 0] if i % 2 else [0, 1]):
            ms, raw = run((STOCK, BLOOD)[j], extra, env)
            if expected is None:
                expected = raw
            if raw != expected:
                identical = False
                if json.loads(raw) != json.loads(expected):
                    raise SystemExit("Catalog contents differ. Values suppressed.")
            if i:
                times[j].append(ms)
    commands = json.loads(expected)["commands"]
    if not commands:
        raise SystemExit("No installed Omarchy commands found")
    label = "All" if extra else "Visible"
    print(f"{label} commands matched ({len(commands)}, identical bytes={identical})")
    if rounds:
        orig, native = map(median, times)
        print(f"Median of {rounds} pairs · Omarchy {orig:.2f} ms · Blood {native:.2f} ms · {orig/native:.1f}×")
    return commands


def stream(env, commands, repeats):
    answers = {q: json.loads(run(BLOOD, [q], env)[1])["commands"] for q in QUERIES}
    times = []
    with subprocess.Popen([BLOOD, "commands", "--stream"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, env=env) as proc:
        def reply():
            if not select.select([proc.stdout], [], [], 5)[0]:
                raise SystemExit("Search session timed out")
            return json.loads(proc.stdout.readline())
        try:
            if reply()["commands"] != commands:
                raise SystemExit("Session catalog mismatch")
            for q in QUERIES * repeats:
                start = perf_counter_ns()
                proc.stdin.write((q + "\n").encode())
                proc.stdin.flush()
                hits = reply()
                times.append((perf_counter_ns() - start) / 1e6)
                if [commands[i] for i in hits] != answers[q]:
                    raise SystemExit("Session and CLI disagree. Values suppressed.")
            proc.stdin.close()
            if proc.wait(timeout=5):
                raise SystemExit("Search session failed")
        finally:
            if proc.poll() is None:
                proc.kill()
    print(f"Matching stream queries ({len(times)})")
    if repeats > 1:
        print(f"Warm search, including pipe and JSON decoding · median {median(times):.3f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        # Keep local add-ons and custom user preferences out of comparisons.
        env = dict(HOME=tmp, XDG_CONFIG_HOME=tmp, XDG_CACHE_HOME=tmp, XDG_STATE_HOME=tmp,
                   OMARCHY_PATH=str(BASE), OMARCHY_SYSTEM_BIN_DIR="", LC_ALL="C", PATH="/usr/bin:/bin")
        rounds = 15 if args.benchmark else 0
        visible = catalog(env, [], rounds)
        catalog(env, ["--all"], rounds)
        stream(env, visible, 25 if args.benchmark else 1)
