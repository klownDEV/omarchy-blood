"""Differential checks against the installed Omarchy script and language catalogs."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

base = Path(os.environ.get("OMARCHY_PATH") or "/usr/share/omarchy")
original = base / "bin/omarchy-battery-status"
binary = Path("build/omarchy-blood").resolve()
locales = json.loads((base / "default/i18n/locales.json").read_text())
cases = [
    ("Discharging", "discharging", 50, 12500000, 0, None),
    ("Charging", "charging", 50, 12500000, 1, 80),
    ("Not charging", "pending-charge", 80, 0, 1, 80),
    ("Full", "fully-charged", 100, 0, 1, None),
]
if "limit_supported" in original.read_text():
    cases.append(("Charging", "charging", 55, 12500000, 1, 100))
count = 0
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "upower").write_text("""#!/bin/sh
case "$1" in
  -e) echo /org/freedesktop/UPower/devices/battery_BAT0 ;;
  -i) cat "$OMARCHY_POWER_SUPPLY_PATH/info" ;;
  *) exit 1 ;;
esac
""")
    (root / "upower").chmod(0o755)
    env = dict(HOME=tmp, LC_ALL="C", PATH=f"{root}:{base}/bin:/usr/bin:/bin", OMARCHY_PATH=str(base),
               OMARCHY_SLEEP_RUN_DIR=tmp, OMARCHY_BATTERY_STATE_DIR=tmp, OMARCHY_SURFACE_BATTERY_DIR=tmp,
               OMARCHY_POWER_SUPPLY_PATH=tmp, OMARCHY_LANGUAGE_FILE=str(root / "language"))
    bat = root / "BAT0"
    bat.mkdir()
    (root / "AC").mkdir()
    (root / "AC/type").write_text("Mains\n")
    for status, state, pct, power, online, end in cases:
        attrs = dict(type="Battery", present=1, capacity=pct, energy_now=pct * 500000,
                     energy_full=50000000, energy_full_design=60000000, power_now=power,
                     cycle_count=89, status=status)
        if end:
            attrs.update(charge_control_start_threshold=75, charge_control_end_threshold=end)
        for file in bat.iterdir():
            file.unlink()
        for key, value in attrs.items():
            (bat / key).write_text(f"{value}\n")
        (root / "AC/online").write_text(f"{online}\n")
        (root / "info").write_text(f"""native-path: BAT0
power supply: yes
state: {state}
percentage: {pct}%
energy: {pct / 2} Wh
energy-full: 50 Wh
energy-full-design: 60 Wh
energy-rate: {power / 1e6} W
""")
        for lang in (locales if state == "discharging" else ["en", "sv", "fa", "bn"]):
            (root / "language").write_text(lang + "\n")
            for flags in [[], ["--shell"]]:
                ref = subprocess.check_output([original, *flags], env=env, timeout=5)
                out = subprocess.check_output([binary, "battery", *flags], env=env, timeout=5)
                if not ref or ref != out:
                    raise SystemExit(f"{lang} {state} {flags}: expected {ref!r}, got {out!r}")
                count += 1
print(f"{count} matching outputs across {len(locales)} Omarchy languages")
