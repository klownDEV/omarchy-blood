"""Integration tests with synthetic Linux power supplies. No battery required."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

BIN = Path(os.environ.get("BINARY", "build/omarchy-blood")).resolve()


class Command(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.power = self.root / "supplies"
        self.power.mkdir()
        self.lang = self.root / "language"
        self.env = dict(os.environ, OMARCHY_POWER_SUPPLY_PATH=str(self.power),
                        OMARCHY_LANGUAGE_FILE=str(self.lang), OMARCHY_PATH=str(self.root))

    def supply(self, name="BAT0", **attrs):
        folder = self.power / name
        folder.mkdir(exist_ok=True)
        for key, value in {"type": "Battery", **attrs}.items():
            (folder / key).write_text(f"{value}\n")

    def call(self, *args, code=0):
        proc = subprocess.run([BIN, *args], env=self.env, text=True, capture_output=True, timeout=3)
        self.assertEqual(proc.returncode, code, proc.stderr)
        if code:
            self.assertTrue(proc.stderr)
            self.assertFalse(proc.stdout)
        else:
            self.assertFalse(proc.stderr)
        return proc.stdout

    def data(self):
        return json.loads(self.call("battery", "--json"))

    def test_usage(self):
        self.assertIn("Usage", self.call("--help"))
        manifest = Path(__file__).resolve().parents[1] / "manifest.json"
        version = json.loads(manifest.read_text())["version"]
        self.assertEqual(self.call("--version"), f"omarchy-blood {version}\n")
        self.assertIn("commands", self.call("--help"))
        self.assertIn("doctor", self.call("--help"))
        self.assertIn("shortcuts", self.call("--help"))
        self.assertIn("system", self.call("--help"))
        self.assertIn("monitor", self.call("--help"))
        self.assertIn("theme", self.call("--help"))
        for args in [("battery", "--bogus"), ("battery", "--shell", "--json"), ("update",)]:
            self.call(*args, code=2)

    def test_empty(self):
        self.supply("mouse", scope="Device", present=1)
        self.supply("BAT0", present=0)
        self.supply("AC", type="Mains", online=1)
        self.assertIsNone(self.data())
        self.assertEqual(self.call("battery", "--shell"), "")
        self.assertEqual(self.call("battery"), "")

    def test_bad_path(self):
        self.power.rmdir()
        self.call("battery", "--json", code=1)

    def test_nonstandard_name_and_signed_power(self):
        self.supply("macsmc-battery", capacity=64, status="Discharging", energy_now=32000000,
                    energy_full=50990000, power_now=-16000000, cycle_count=0)
        self.assertEqual(self.call("battery", "--shell"),
                         "percentage\t64%\nstate\tdischarging\nrate\t16W\nsize\t50Wh\ntime\t2h\ncycles\t0\n")
        self.assertEqual(self.data()["device"], "macsmc-battery")
        self.assertIn("2h left", self.call("battery"))

    def test_charge_conversion(self):
        self.supply("CMB0", charge_now=2000000, charge_full=4000000,
                    voltage_min_design=11000000, voltage_now=12000000,
                    current_now=-1000000, status="Discharging")
        data = self.data()
        self.assertEqual((data["rate_w"], data["energy_wh"], data["full_wh"]), (12, 22, 44))
        self.assertEqual((data["minutes"], data["percentage"]), (110, 50))

    def test_first_battery_owns_its_readings(self):
        self.supply("BAT1", capacity=99, cycle_count=100, charge_control_end_threshold=88)
        self.supply("BAT0", capacity=20, status="Charging", energy_now=10000000,
                    energy_full=50000000, power_now=10000000)
        data = self.data()
        self.assertEqual((data["device"], data["minutes"]), ("BAT0", 240))
        self.assertIsNone(data["cycles"])
        self.assertIsNone(data["threshold_end"])

    def test_charging_to_limit(self):
        self.supply("AC", type="Mains", online=1)
        self.supply(capacity=60, status="Charging", energy_now=30000000, energy_full=50000000,
                    charge_control_start_threshold=75, charge_control_end_threshold=80,
                    power_now=10000000, cycle_count=123)
        self.assertEqual(self.data()["minutes"], 60)
        self.assertIn("threshold\t75-80%\n", self.call("battery", "--shell"))
        self.supply(capacity=80, status="Charging", power_now=200000)
        self.assertEqual(self.data()["state"], "holding")
        self.assertIn("Holding at 75-80%", self.call("battery"))
        self.supply("AC", type="Mains", online=0)
        self.assertEqual(self.data()["state"], "charging")

    def test_full_and_draining(self):
        self.supply("AC", type="Mains", online=1)
        self.supply(capacity=100, status="Full", power_now=0)
        self.assertEqual(self.call("battery"), "Battery 100%  ·  Fully charged\n")
        self.supply(status="Discharging", power_now=9200000)
        self.assertNotIn("Fully charged", self.call("battery"))

    def test_power_panel_capabilities(self):
        self.supply(capacity=60, status="Charging", energy_full=47000000,
                    energy_full_design=50000000, charge_control_start_threshold=75,
                    charge_control_end_threshold=80, cycle_count=12)
        old = self.call("battery", "--shell")
        self.assertNotIn("limit_", old)
        self.assertNotIn("health", old)
        panel = self.root / "shell/plugins/panels/power/Panel.qml"
        panel.parent.mkdir(parents=True)
        panel.write_text("property bool supported: batteryInfo.limit_supported")
        self.assertTrue(self.call("battery", "--shell").endswith(
            "health\t94%\ncycles\t12\nthreshold\t75-80%\nlimit_supported\t1\n"
            "limit_state\ton\nlimit_mode\tthreshold\nlimit_end\t80\n"))
        self.supply(charge_control_end_threshold=100)
        off = self.call("battery", "--shell")
        self.assertIn("limit_state\toff\n", off)
        self.assertNotIn("\nthreshold\t", off)
        self.assertIsNone(self.data()["threshold_start"])
        self.supply(charge_control_end_threshold="unknown")
        self.assertTrue(self.call("battery", "--shell").endswith("limit_supported\t0\n"))

    def test_capacity_health_uses_matching_units(self):
        self.supply(charge_full=4500, energy_full_design=60000000)
        self.assertIsNone(self.data()["health_percent"])
        self.supply(charge_full_design=5000)
        self.assertEqual(self.data()["health_percent"], 90)
        self.supply(charge_full=5300)
        self.assertEqual(self.data()["health_percent"], 100)
        self.supply(charge_full_design=0)
        self.assertIsNone(self.data()["health_percent"])

    def test_battery_attributes_are_bounded(self):
        self.supply(capacity=65)
        bat = self.power / "BAT0"
        os.mkfifo(bat / "power_now")
        (bat / "current_now").symlink_to(bat / "capacity")
        self.supply(voltage_now=5000000, energy_now="2" * 1000)
        data = self.data()
        self.assertIsNone(data["energy_wh"])
        self.assertIsNone(data["rate_w"])

    def test_invalid_is_missing(self):
        self.supply(capacity=101, cycle_count=-1, energy_now="unknown", voltage_now=0,
                    current_now=123, power_now="99999999999999999999999999999",
                    charge_control_end_threshold=123, status="<img src=x>")
        data = self.data()
        for key in ["energy_wh", "percentage", "cycles", "threshold_end", "rate_w", "minutes"]:
            self.assertIsNone(data[key], key)
        self.assertEqual(data["state"], "unknown")
        self.assertNotIn("<", self.call("battery", "--shell"))

    def test_time_fallback(self):
        self.supply(status="Discharging", time_to_empty_now=3599)
        self.assertEqual(self.data()["minutes"], 60)
        self.supply(status="Charging", time_to_full_now=1800, charge_control_end_threshold=80)
        self.assertIsNone(self.data()["minutes"])

    def test_unreadable_rate_falls_back_to_current(self):
        self.supply(status="Discharging", voltage_now=12000000, current_now=500000)
        (self.power / "BAT0/power_now").mkdir()
        self.assertEqual(self.data()["rate_w"], 6)

    def test_swedish(self):
        self.lang.write_text("sv\n")
        i18n = self.root / "default/i18n"
        (i18n / "sv").mkdir(parents=True)
        (i18n / "sv/cli.json").write_text(json.dumps({
            "battery.durationHoursMinutes": "%1 h %2 min", "battery.statusLabel": "Batteri %1%",
            "battery.timeLeft": "%1 kvar",
        }))
        (i18n / "locales.json").write_text('{"sv":{"decimal":",","zeroDigit":"0"}}')
        self.supply(status="Discharging", capacity=70, power_now=12500000, energy_now=18750000)
        self.assertIn("Batteri 70%  ·  1 h 30 min kvar", self.call("battery"))
        self.assertIn("12,5W", self.call("battery"))
        self.assertIn("rate\t12.5W\nsize\t\ntime\t1 h 30 min\n", self.call("battery", "--shell"))


if __name__ == "__main__":
    unittest.main()
