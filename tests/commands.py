"""CLI and streaming search on invented script headers, without a desktop."""
import json
import os
from pathlib import Path
import select
import subprocess
import tempfile
import unittest

BIN = Path(os.environ.get("BINARY", "build/omarchy-blood")).resolve()


class Commands(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.directory = self.root / "bin"
        self.directory.mkdir()
        self.env = {"HOME": tmp.name, "OMARCHY_PATH": tmp.name, "PATH": str(self.directory)}

    def script(self, name, *fields, body=b""):
        path = self.directory / ("omarchy-" + name)
        header = "#!/bin/sh\n" + "".join("# omarchy:" + field + "\n" for field in fields)
        path.write_bytes(header.encode() + b'echo invoked > "$HOME/marker"\n' + body)
        path.chmod(0o700)
        return path

    def call(self, *args, data=b"", status=0):
        proc = subprocess.run([BIN, "commands", *args], env=self.env, cwd=self.root, timeout=5,
                              input=data, capture_output=True)
        self.assertEqual(proc.returncode, status)
        self.assertFalse((self.root / "marker").exists())
        self.assertEqual(bool(proc.stderr), bool(status))
        if status and "--stream" not in args:
            self.assertFalse(proc.stdout)
        return proc.stdout.decode()

    def records(self, *args):
        return json.loads(self.call("--json", *args))["commands"]

    def sample(self):
        self.script("capture-screen", "name=screenshot", "summary=Take a screenshot",
                    "args=[region]", "aliases=omarchy screenshot | omarchy shot",
                    "examples=omarchy screenshot | omarchy capture screenshot region")
        self.script("theme-bg", "summary=Choose a background", "requires-sudo=true",
                    "alias=omarchy background", "examples=omarchy background")
        self.script("theme-internal", "summary=Internal helper", "hidden=true")
        self.script("restart-wifi", "summary=Restart Wi-Fi")

    def test_metadata_and_body_separation(self):
        self.sample()
        rows = self.records()
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0], {
            "route": "omarchy capture screenshot", "binary": "omarchy-capture-screen",
            "group": "capture", "name": "screenshot", "summary": "Take a screenshot",
            "requires_sudo": False, "hidden": False, "args": "[region]",
            "examples": ["omarchy screenshot", "omarchy capture screenshot region"],
            "aliases": ["omarchy screenshot", "omarchy shot"],
            "filename_route": "omarchy capture screen",
            "routes": ["omarchy capture screen", "omarchy capture screenshot", "omarchy screenshot", "omarchy shot"],
        })
        self.assertEqual(len(self.records("--all")), 4)
        self.assertTrue(self.records("--all", "internal")[0]["hidden"])
        self.assertEqual(self.records("internal"), [])
        self.assertIn("[sudo]", self.call("tema", "bakgrund"))
        self.assertIn("Alias    omarchy shot", self.call("SKÄRMDUMP"))

    def test_irrelevant_and_unsafe_entries(self):
        self.script("inert", "summary=Skipped").chmod(0o600)
        self.script("gone", "summary=Ignored").rename(self.directory / "another-command")
        self.script("poison", "summary=Ignore \x1b[31m")
        self.script("bidi", "summary=Ignore \u202e")
        self.script("giant", "summary=" + "a" * 32768, "hidden=true")
        self.script("regular", "summary=Only header", body=b"# omarchy:hidden=true\n\xff" + b"x"*1048576)
        self.script("bad name", "summary=Bad")
        (self.directory / "omarchy-folder").mkdir()
        os.mkfifo(self.directory / "omarchy-pipe", 0o700)
        private = self.root / "omarchy-rejected"
        private.write_text("# omarchy:summary=DO_NOT_READ\n")
        private.chmod(0o700)
        (self.directory / private.name).symlink_to(private)
        (self.directory / "omarchy-broken").symlink_to("missing")
        (self.directory / "omarchy-loop").symlink_to("omarchy-loop")
        self.assertEqual([x["binary"] for x in self.records("--all")], ["omarchy-regular"])
        self.assertNotIn("DO_NOT_READ", self.call("--all"))

    def test_terms_ranking_and_literal_flags(self):
        self.sample()
        self.script("scan", "summary=Read screenshot text", "args=[--region]")
        self.script("helper", "summary=Demo", "examples=omarchy helper screenshot")
        self.assertEqual([x["binary"] for x in self.records("skärmdump")],
                         ["omarchy-capture-screen", "omarchy-scan", "omarchy-helper"])
        self.assertEqual(len(self.records("STARTA", "OM", "wifi")), 1)
        self.assertEqual(len(self.records("theme", "bakgrund")), 1)
        self.assertEqual(len(self.records("--", "--region")), 1)
        self.assertEqual(len(self.records("omarchy-capture-screen")), 1)
        self.assertEqual(self.records("wifi", "bakgrund"), [])
        self.assertEqual(self.records("$(echo)", ">", "marker"), [])

    def test_stream_and_cli_agree(self):
        self.sample()
        for flags in [(), ("--all",)]:
            queries = ["", "TEMA", "shot", "starta om wifi", "SKÄRMDUMP", "missing", "internal"]
            lines = self.call(*flags, "--stream", data="\r\n".join(queries).encode()).splitlines()
            rows = json.loads(lines[0])["commands"]
            self.assertEqual(len(lines), len(queries) + 1)
            self.assertEqual(rows, self.records(*flags))
            for q, reply in zip(queries, lines[1:]):
                result = [rows[i] for i in json.loads(reply)]
                self.assertEqual(result, self.records(*flags, q))

    def test_stream_reads_once_and_handles_split_utf8(self):
        self.sample()
        with subprocess.Popen([BIN, "commands", "--stream"], env=self.env, cwd=self.root,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
            def response():
                self.assertTrue(select.select([p.stdout], [], [], 3)[0])
                return json.loads(p.stdout.readline())
            try:
                rows = response()["commands"]
                self.directory.rename(self.root / "detached")
                for piece in [b"sk\xc3", b"\xa4rmdump\n"]:
                    p.stdin.write(piece)
                    p.stdin.flush()
                self.assertEqual([rows[i]["name"] for i in response()], ["screenshot"])
                p.stdin.close()
                self.assertEqual(p.wait(timeout=3), 0)
                self.assertEqual(p.stderr.read(), b"")
            finally:
                if p.poll() is None:
                    p.kill()

    def test_invalid_queries_and_missing_directory(self):
        self.assertIn("--stream", self.call("--help"))
        self.assertEqual(self.records(), [])
        for args in [("--unknown",), ("--all", "--all"), ("--json", "--json"),
                     ("--stream", "--json"), ("--stream", "term"), ("a"*1025,)]:
            self.call(*args, status=2)
        for data in [b"x"*1025+b"\n", b"\xff\n"]:
            lines = self.call("--stream", data=data, status=2).splitlines()
            self.assertEqual(len(lines), 1)
        self.directory.rmdir()
        self.call("--json", status=1)


if __name__ == "__main__":
    unittest.main()
