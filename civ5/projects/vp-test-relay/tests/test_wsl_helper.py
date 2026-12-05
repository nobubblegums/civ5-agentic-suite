import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


RELAY_DIR = Path(__file__).resolve().parents[1]
HELPER = RELAY_DIR / "vp-live-test"


class WslHelperTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.bin = self.root / "bin"
        self.home.mkdir()
        self.bin.mkdir()
        self.args_file = self.root / "curl-args.json"
        self._script(
            self.bin / "ip",
            "#!/bin/sh\nprintf '%s\\n' 'default via 172.18.32.1 dev eth0'\n",
        )
        self._script(
            self.bin / "curl",
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "open(os.environ['VP_TEST_CURL_ARGS'], 'w').write(json.dumps({'args': sys.argv[1:], 'stdin': sys.stdin.read()}))\n"
            "print('{\"mock\":true}')\n",
        )

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def _script(path, text):
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755)

    def _run(self, *arguments, **extra):
        environment = os.environ.copy()
        environment.pop("VP_RELAY_TOKEN", None)
        environment.update(
            {
                "HOME": str(self.home),
                "PATH": str(self.bin) + os.pathsep + "/usr/bin:/bin",
                "VP_TEST_CURL_ARGS": str(self.args_file),
            }
        )
        environment.update(extra)
        return subprocess.run(
            [str(HELPER), *(arguments or ("health",))],
            text=True,
            capture_output=True,
            env=environment,
            timeout=5,
        )

    def test_reads_token_file_and_discovers_windows_host_automatically(self):
        token_path = self.home / ".config" / "vp-test" / "token"
        token_path.parent.mkdir(parents=True)
        token_path.write_text("wsl-token\n", encoding="utf-8")
        result = self._run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), '{"mock":true}')
        request = json.loads(self.args_file.read_text(encoding="utf-8"))
        self.assertIn("Authorization: Bearer wsl-token", request["stdin"])
        self.assertNotIn("wsl-token", " ".join(request["args"]))
        args = request["args"]
        self.assertIn("http://172.18.32.1:8765/health", args)
        self.assertNotIn("wsl-token", result.stdout)

    def test_environment_token_overrides_file_token(self):
        token_path = self.home / ".config" / "vp-test" / "token"
        token_path.parent.mkdir(parents=True)
        token_path.write_text("file-token\n", encoding="utf-8")
        result = self._run(VP_RELAY_TOKEN="environment-token")
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(self.args_file.read_text(encoding="utf-8"))
        self.assertIn("Authorization: Bearer environment-token", request["stdin"])
        self.assertNotIn("environment-token", " ".join(request["args"]))
        self.assertNotIn("Authorization: Bearer file-token", request["stdin"])

    def test_missing_token_fails_before_network_request(self):
        result = self._run()
        self.assertEqual(result.returncode, 2)
        self.assertIn("no token", result.stderr)
        self.assertFalse(self.args_file.exists())

    def test_log_cursor_helper_issues_only_incremental_read(self):
        token_path = self.home / ".config" / "vp-test" / "token"
        token_path.parent.mkdir(parents=True)
        token_path.write_text("wsl-token\n", encoding="utf-8")
        result = self._run("logs", "lua", "19342")
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(self.args_file.read_text(encoding="utf-8"))
        urls = [arg for arg in request["args"] if arg.startswith("http://")]
        self.assertEqual(urls, ["http://172.18.32.1:8765/logs/lua?cursor=19342"])


if __name__ == "__main__":
    unittest.main()
