"""Use a disposable kernel tree. No desktop, commands or physical sensors needed."""
import json
import os
from pathlib import Path
import select
import subprocess
import tempfile
import unittest


BIN = Path(os.environ.get("BINARY", "build/omarchy-blood")).resolve()
FIELDS = {"cpu_percent", "temperature_c", "temperature_control", "memory_total_kib",
          "memory_used_kib", "memory_available_kib", "memory_percent", "swap_total_kib",
          "swap_used_kib", "load_1", "load_5", "load_15"}


class System(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = {"HOME": tmp.name, "PATH": "", "OMARCHY_BLOOD_SYSTEM_ROOT": tmp.name}
        self.put("proc/stat", "cpu 100 0 40 400 20 2 3 0 10 5\ncpu0 NEVER_PRINT\n")
        self.put("proc/meminfo", "MemTotal: 8388608 kB\nMemAvailable: 5242880 kB\n"
                 "SwapTotal: 2097152 kB\nSwapFree: 1048576 kB\n")
        self.put("proc/loadavg", "1.50 0.66 3.80 1/300 NEVER_PRINT\n")

    def put(self, name, data):
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        staged = file.with_suffix(".new")
        staged.write_text(data)
        staged.replace(file)

    def chip(self, name, **files):
        for key, value in {"name": name, **files}.items():
            self.put("sys/class/hwmon/hwmon0/" + key, str(value) + "\n")

    def run_cli(self, *args, code=0):
        result = subprocess.run([BIN, "system", *args], env=self.env, cwd=self.root,
                                text=True, capture_output=True, timeout=4)
        self.assertEqual(result.returncode, code, result.stderr)
        for private in [str(self.root), "NEVER_PRINT"]:
            self.assertNotIn(private, result.stdout + result.stderr)
        if code:
            self.assertFalse(result.stdout)
            self.assertTrue(result.stderr)
        else:
            self.assertFalse(result.stderr)
        return result.stdout

    def stats(self):
        data = json.loads(self.run_cli("--json"))
        self.assertEqual(set(data), FIELDS)
        self.assertTrue(all(v is None or isinstance(v, (int, float)) for v in data.values()))
        return data

    def test_usage(self):
        self.assertIn("--watch", self.run_cli("--help"))
        for args in [("--other",), ("--watch", "--bar-widget"), ("--json", "--json"), ("",)]:
            self.run_cli(*args, code=2)
        self.env["OMARCHY_BLOOD_SYSTEM_ROOT"] = "NEVER_PRINT"
        self.run_cli("--json", code=1)

    def test_formats(self):
        self.assertEqual(self.run_cli("--bar-widget"), "cpu\t400\t580\nmemory\t37.50\nload\t1.50\n")
        self.assertEqual(self.run_cli("--shell"), "cpu\t\nmemory\t3.0GB / 8GB\n")
        self.assertIn("RAM 3.0 / 8.0 GiB", self.run_cli())

    def test_exact_numeric_fields_without_identifiers(self):
        self.put("proc/cpuinfo", "NEVER_PRINT")
        data = self.stats()
        self.assertIsNone(data["cpu_percent"])
        self.assertIsNone(data["temperature_c"])
        self.assertEqual(data["memory_used_kib"], 3145728)
        self.assertEqual(data["memory_percent"], 37.5)
        self.assertEqual(data["swap_used_kib"], 1048576)
        self.assertEqual([data[k] for k in ("load_1", "load_5", "load_15")], [1.5, 0.66, 3.8])

    def test_unknown_optional_readings_stay_missing(self):
        self.put("proc/loadavg", "NaN -1 1e99 NEVER_PRINT")
        self.put("proc/meminfo", "MemTotal: 24 kB\nMemAvailable: 12 kB\n")
        data = self.stats()
        for key in ["load_1", "load_5", "load_15", "swap_used_kib", "swap_total_kib"]:
            self.assertIsNone(data[key])
        self.run_cli("--bar-widget", code=1)

    def test_skip_unrelated_sensors(self):
        self.chip("nvme", temp1_input=93000, temp1_label="NEVER_PRINT")
        self.put("sys/class/thermal/thermal_zone0/type", "gpu-thermal")
        self.put("sys/class/thermal/thermal_zone0/temp", "81000")
        self.assertIsNone(self.stats()["temperature_c"])
        self.put("sys/class/thermal/thermal_zone1/type", "cpu-thermal")
        self.put("sys/class/thermal/thermal_zone1/temp", "49750")
        self.assertEqual(self.stats()["temperature_c"], 49.75)

    def test_cpu_package_priority_and_sensor_fault(self):
        self.chip("coretemp", temp1_input=61250, temp1_label="Package id 0",
                  temp2_input=65000, temp2_label="Package id 1",
                  temp3_input=91000, temp3_label="Core 0",
                  temp4_input=95000, temp4_label="Package id 2", temp4_enable=0)
        self.assertEqual(self.stats()["temperature_c"], 65)
        self.chip("coretemp", temp2_fault=1)
        self.assertEqual(self.stats()["temperature_c"], 61.25)

    def test_amd_die_priority_and_control_marker(self):
        self.chip("k10temp", temp1_input=73000, temp1_label="Tctl",
                  temp2_input=54000, temp2_label="Tdie")
        data = self.stats()
        self.assertEqual(data["temperature_c"], 54)
        self.assertFalse(data["temperature_control"])
        self.chip("k10temp", temp2_input="NEVER_PRINT")
        data = self.stats()
        self.assertTrue(data["temperature_control"])
        self.assertEqual(data["temperature_c"], 73)

    def test_required_inputs_missing_or_malformed(self):
        for bad in ["", "cpu0 1 2 3 4", "cpu 1 x 3 4", "cpu 1 2 3 " + "9" * 2048]:
            self.put("proc/stat", bad)
            self.run_cli("--bar-widget", code=1)
        self.put("proc/stat", "cpu 1 2 3 4")
        for bad in ["MemTotal: 3 kB\n", "MemTotal: 1 kB\nMemAvailable: 9 kB\n",
                    "MemTotal: 10 kB\nMemAvailable: 1 kB\n" + " " * 65536]:
            self.put("proc/meminfo", bad)
            self.run_cli("--bar-widget", code=1)
        (self.root / "proc/stat").unlink()
        self.run_cli("--watch", code=1)

    def test_reject_link_or_fifo_without_blocking(self):
        stat = self.root / "proc/stat"
        stat.rename(self.root / "NEVER_PRINT")
        stat.symlink_to(self.root / "NEVER_PRINT")
        self.run_cli("--bar-widget", code=1)
        stat.unlink()
        os.mkfifo(stat)
        self.run_cli("--bar-widget", code=1)

    def test_watch_deltas_newlines_and_lost_source(self):
        original = set(self.root.rglob("*"))
        with subprocess.Popen([BIN, "system", "--watch"], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, cwd=self.root, env=self.env) as watch:
            def sample():
                self.assertTrue(select.select([watch.stdout], [], [], 4)[0])
                line = watch.stdout.readline()
                self.assertNotIn(b"NEVER_PRINT", line)
                self.assertTrue(line.endswith(b"\n"))
                return json.loads(line)

            try:
                self.assertIsNone(sample()["cpu_percent"])
                self.put("proc/stat", "cpu 110 0 40 420 30 2 3 0 20 5\n")
                self.assertEqual(sample()["cpu_percent"], 25)
                self.assertEqual(original, set(self.root.rglob("*")))
                (self.root / "proc/stat").unlink()
                self.assertEqual(watch.wait(timeout=4), 1)
                self.assertFalse(watch.stdout.read())
                self.assertNotIn(str(self.root).encode(), watch.stderr.read())
            finally:
                if watch.poll() is None:
                    watch.kill()


if __name__ == "__main__":
    unittest.main()
