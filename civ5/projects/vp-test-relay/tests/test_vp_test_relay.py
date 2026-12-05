import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional, Tuple
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


RELAY_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RELAY_DIR))

import vp_test_relay  # noqa: E402
from vp_test_relay import RelayConfig, create_server  # noqa: E402


class MockBridgeHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    requests = []

    def do_GET(self):
        body = json.dumps(
            {"success": True, "dll_connected": True, "uptime": 10}
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        self.requests.append(payload)
        if payload["script"] == "deliberate-error":
            response = {
                "success": False,
                "error": {"code": "LUA_EXECUTION_ERROR", "message": "mock error"},
            }
        else:
            response = {"success": True, "result": 4}
        body = json.dumps(response).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format_string, *args):
        pass


class RelayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        MockBridgeHandler.requests = []
        cls.mock_bridge = ThreadingHTTPServer(("127.0.0.1", 0), MockBridgeHandler)
        cls.mock_thread = threading.Thread(target=cls.mock_bridge.serve_forever, daemon=True)
        cls.mock_thread.start()
        cls.mock_bridge_url = "http://127.0.0.1:%d" % cls.mock_bridge.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.mock_bridge.shutdown()
        cls.mock_bridge.server_close()
        cls.mock_thread.join(timeout=2)

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.log_dir = Path(self.temp_dir.name)
        self.servers = []

    def tearDown(self):
        for server, thread in self.servers:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
        self.temp_dir.cleanup()

    def start_relay(
        self,
        bridge_url: str = "http://127.0.0.1:1",
        token: Optional[str] = None,
        max_response_bytes: int = 65536,
        backend: str = "bridge",
        game_controller=None,
    ) -> Tuple[str, object]:
        config = RelayConfig(
            bind="127.0.0.1",
            port=0,
            token=token,
            bridge_url=bridge_url,
            log_dir=self.log_dir,
            max_response_bytes=max_response_bytes,
            backend=backend,
        )
        server = create_server(config, game_controller=game_controller)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.servers.append((server, thread))
        return "http://127.0.0.1:%d" % server.server_address[1], server

    @staticmethod
    def call(url, method="GET", body=None, token=None):
        headers = {}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if token is not None:
            headers["Authorization"] = "Bearer " + token
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=4) as response:
                return response.status, response.headers, response.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers, exc.read()

    def test_health_when_bridge_is_absent(self):
        base, _ = self.start_relay()
        status, _, body = self.call(base + "/health")
        result = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(result["relay"], "ok")
        self.assertFalse(result["bridge"]["reachable"])
        self.assertTrue(result["log_directory"]["exists"])
        self.assertFalse(result["logs"]["lua"])

    def test_exit_confirmation_uses_existing_firetuner_and_current_context_ids(self):
        class FakeFireTuner:
            def __init__(self):
                self.calls = []

            def health(self):
                return {
                    "connected": True,
                    "session_ready": True,
                    "states": [
                        {"id": 91, "name": "MainMenu"},
                        {"id": 14, "name": "InGame"},
                        {"id": 7, "name": "ExitConfirm"},
                    ],
                }

            def execute(self, script, timeout=None, state=None, state_id=None):
                self.calls.append((script, timeout, state, state_id))
                return state_id == 91

        app = object.__new__(vp_test_relay.RelayApplication)
        app.firetuner = FakeFireTuner()

        self.assertTrue(app._confirm_exit_with_firetuner())
        self.assertEqual([call[3] for call in app.firetuner.calls], [7, 91])
        self.assertTrue(all(call[2] is None for call in app.firetuner.calls))
        self.assertTrue(all(call[0] == vp_test_relay.EXIT_CONFIRMATION_SCRIPT for call in app.firetuner.calls))
        self.assertTrue(
            all(call[1] == vp_test_relay.EXIT_CONFIRM_TIMEOUT_SECONDS for call in app.firetuner.calls)
        )
        self.assertIn("not ContextPtr:IsHidden()", vp_test_relay.EXIT_CONFIRMATION_SCRIPT)
        self.assertIn("OnYes()", vp_test_relay.EXIT_CONFIRMATION_SCRIPT)
        self.assertEqual(vp_test_relay.EXIT_CONFIRM_STATE_NAMES, {"ExitConfirm", "MainMenu"})

    def test_exit_confirmation_skips_disconnected_or_missing_context(self):
        class FakeFireTuner:
            def __init__(self, snapshot):
                self.snapshot = snapshot
                self.execute_calls = 0

            def health(self):
                return self.snapshot

            def execute(self, *args, **kwargs):
                self.execute_calls += 1
                return True

        app = object.__new__(vp_test_relay.RelayApplication)
        for snapshot in (
            {"connected": False, "session_ready": False, "states": [{"id": 1, "name": "MainMenu"}]},
            {"connected": True, "session_ready": True, "states": []},
        ):
            app.firetuner = FakeFireTuner(snapshot)
            self.assertFalse(app._confirm_exit_with_firetuner())
            self.assertEqual(app.firetuner.execute_calls, 0)

    def test_lua_reports_bridge_unreachable(self):
        base, _ = self.start_relay()
        status, _, body = self.call(base + "/lua", method="POST", body={"script": "return 4"})
        result = json.loads(body)
        self.assertEqual(status, 502)
        self.assertEqual(result["error"]["code"], "BRIDGE_UNREACHABLE")

    def test_lua_forwards_and_preserves_structured_errors(self):
        MockBridgeHandler.requests = []
        base, _ = self.start_relay(bridge_url=self.mock_bridge_url)

        status, _, body = self.call(base + "/lua", method="POST", body={"script": "return 2 + 2"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"success": True, "result": 4})
        self.assertEqual(MockBridgeHandler.requests[-1], {"script": "return 2 + 2"})

        status, _, body = self.call(base + "/lua", method="POST", body={"script": "deliberate-error"})
        self.assertEqual(status, 200)
        self.assertEqual(
            json.loads(body),
            {"success": False, "error": {"code": "LUA_EXECUTION_ERROR", "message": "mock error"}},
        )

    def test_bearer_token_acceptance_and_rejection(self):
        base, _ = self.start_relay(bridge_url=self.mock_bridge_url, token="shared-secret")
        self.assertEqual(self.call(base + "/health")[0], 401)
        self.assertEqual(self.call(base + "/health", token="wrong")[0], 401)
        status, _, body = self.call(base + "/health", token="shared-secret")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["relay"], "ok")
        self.assertEqual(
            self.call(base + "/lua", method="POST", body={"script": "return 4"})[0],
            401,
        )
        self.assertEqual(
            self.call(
                base + "/lua",
                method="POST",
                body={"script": "return 4"},
                token="shared-secret",
            )[0],
            200,
        )

    def test_whitelisted_logs_and_rejects_other_names_or_paths(self):
        (self.log_dir / "Lua.log").write_bytes(b"lua log\n")
        (self.log_dir / "Database.log").write_bytes(b"database log\n")
        (self.log_dir / "xml.log").write_bytes(b"xml log\n")
        (self.log_dir / "connection.log").write_bytes(b"connection log\n")
        (self.log_dir / "connection-pipe.log").write_bytes(b"connection pipe log\n")
        base, _ = self.start_relay()

        for name, expected in (
            ("lua", "lua log"),
            ("database", "database log"),
            ("xml", "xml log"),
            ("connection", "connection log"),
            ("connection-pipe", "connection pipe log"),
        ):
            status, _, body = self.call(base + "/logs/" + name)
            self.assertEqual(status, 200)
            self.assertIn(expected, json.loads(body)["text"])

        self.assertEqual(self.call(base + "/logs/secrets")[0], 404)
        self.assertEqual(self.call(base + "/logs/%2e%2e%2fsecrets")[0], 404)
        self.assertEqual(self.call(base + "/logs/lua?path=%2Fetc%2Fpasswd")[0], 400)
        self.assertEqual(self.call(base + "/file?path=%2Fetc%2Fpasswd")[0], 404)

    def test_incremental_cursor_and_truncation_reset(self):
        log_path = self.log_dir / "Lua.log"
        log_path.write_bytes(b"first line\n")
        base, _ = self.start_relay()

        status, _, body = self.call(base + "/logs/lua")
        initial = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(initial["text"], "first line\n")
        self.assertEqual(initial["cursor"], len(b"first line\n"))

        with log_path.open("ab") as stream:
            stream.write(b"second line\n")
        status, _, body = self.call(base + "/logs/lua?cursor=%d" % initial["cursor"])
        incremental = json.loads(body)
        self.assertEqual(status, 200)
        self.assertFalse(incremental["reset"])
        self.assertEqual(incremental["text"], "second line\n")

        log_path.write_bytes(b"x\n")
        status, _, body = self.call(base + "/logs/lua?cursor=%d" % incremental["cursor"])
        reset = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(reset["reset"])
        self.assertEqual(reset["text"], "x\n")

    def test_recreated_log_detected_even_if_new_file_is_longer(self):
        log_path = self.log_dir / "Lua.log"
        log_path.write_bytes(b"old contents\n")
        base, _ = self.start_relay()
        _, _, body = self.call(base + "/logs/lua")
        previous_cursor = json.loads(body)["cursor"]

        replacement = self.log_dir / "Lua-new.log"
        replacement.write_bytes(b"replacement contents longer than old\n")
        os.replace(str(replacement), str(log_path))

        status, _, body = self.call(base + "/logs/lua?cursor=%d" % previous_cursor)
        result = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(result["reset"])
        self.assertIn("replacement", result["text"])

    def test_missing_log_returns_structured_error(self):
        base, _ = self.start_relay()
        status, _, body = self.call(base + "/logs/lua")
        self.assertEqual(status, 404)
        self.assertEqual(json.loads(body)["error"]["code"], "LOG_NOT_FOUND")

    def test_maximum_complete_log_response_size(self):
        log_path = self.log_dir / "Lua.log"
        log_path.write_bytes((b'line "quoted"\\\n' * 200))
        base, _ = self.start_relay(max_response_bytes=512)
        status, _, body = self.call(base + "/logs/lua?cursor=0")
        result = json.loads(body)
        self.assertEqual(status, 200)
        self.assertLessEqual(len(body), 512)
        self.assertLess(len(result["text"].encode("utf-8")), log_path.stat().st_size)
        self.assertLess(result["cursor"], log_path.stat().st_size)

    def test_reads_log_while_another_process_has_it_open_for_writing(self):
        log_path = self.log_dir / "Lua.log"
        script = (
            "import sys,time; "
            "f=open(sys.argv[1], 'ab', buffering=0); "
            "f.write(b'writer-open\\n'); print('READY', flush=True); time.sleep(10)"
        )
        process = subprocess.Popen(
            [sys.executable, "-c", script, str(log_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            ready = process.stdout.readline().decode("ascii", errors="replace").strip()
            self.assertEqual(ready, "READY")
            base, _ = self.start_relay()
            status, _, body = self.call(base + "/logs/lua")
            self.assertEqual(status, 200)
            self.assertIn("writer-open", json.loads(body)["text"])
        finally:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)
            if process.stdout:
                process.stdout.close()
            if process.stderr:
                process.stderr.close()

    def test_non_loopback_configuration_requires_token(self):
        from unittest.mock import patch
        from vp_test_relay import ConfigurationError

        environment = {
            "VP_RELAY_BIND": "0.0.0.0",
            "VP_RELAY_PORT": "8765",
            "VP_RELAY_TOKEN": "",
            "VP_BRIDGE_URL": "http://127.0.0.1:5000",
            "VP_CIV5_LOG_DIR": str(self.log_dir),
            "VP_RELAY_MAX_RESPONSE_BYTES": "65536",
        }
        with patch.dict(os.environ, environment, clear=False):
            with self.assertRaises(ConfigurationError):
                RelayConfig.from_env()

    def test_environment_defaults_to_wsl_firetuner_and_loads_persistent_token(self):
        from unittest.mock import patch

        config_path = self.log_dir / "relay.json"
        config_path.write_text(json.dumps({"token": "persistent-test-token-0123456789abcdef"}), encoding="utf-8")
        with patch.dict(os.environ, {"VP_RELAY_CONFIG_PATH": str(config_path)}, clear=True), patch(
            "vp_test_relay._discover_wsl_ipv4", return_value="172.22.64.1"
        ):
            config = RelayConfig.from_env()
        self.assertEqual(config.bind, "172.22.64.1")
        self.assertFalse(config.bind_discovery_fallback)
        self.assertEqual(config.port, 8765)
        self.assertEqual(config.bridge_url, "http://127.0.0.1:5000")
        self.assertEqual(config.backend, "firetuner")
        self.assertEqual(config.token, "persistent-test-token-0123456789abcdef")
        self.assertFalse(config.is_loopback)

    def test_wsl_address_discovery_falls_back_to_loopback_only(self):
        from unittest.mock import patch

        config_path = self.log_dir / "relay.json"
        config_path.write_text(json.dumps({"token": "persistent-test-token-0123456789abcdef"}), encoding="utf-8")
        for discovered in (None, "0.0.0.0", "169.254.32.1"):
            with self.subTest(discovered=discovered), patch.dict(
                os.environ, {"VP_RELAY_CONFIG_PATH": str(config_path)}, clear=True
            ), patch("vp_test_relay._discover_wsl_ipv4", return_value=discovered):
                config = RelayConfig.from_env()
            self.assertEqual(config.bind, "127.0.0.1")
            self.assertTrue(config.bind_discovery_fallback)
            self.assertTrue(config.is_loopback)

    def test_wsl_adapter_alias_variants_are_recognized(self):
        preferred = vp_test_relay.IP_DAD_STATE_PREFERRED
        description = "Hyper-V Virtual Ethernet Adapter"
        for alias in ("vEthernet (WSL)", "vEthernet (WSL (Hyper-V firewall))"):
            with self.subTest(alias=alias):
                self.assertEqual(
                    vp_test_relay._select_wsl_ipv4(
                        [(alias, description, 1, [("172.18.32.1", preferred)])]
                    ),
                    "172.18.32.1",
                )

    def test_wsl_discovery_rejects_unrelated_hyperv_adapter_and_apipa(self):
        preferred = vp_test_relay.IP_DAD_STATE_PREFERRED
        description = "Hyper-V Virtual Ethernet Adapter"
        self.assertIsNone(
            vp_test_relay._select_wsl_ipv4(
                [("vEthernet (Default Switch)", description, 1, [("172.18.32.1", preferred)])]
            )
        )
        self.assertIsNone(
            vp_test_relay._select_wsl_ipv4(
                [("vEthernet (WSL)", description, 1, [("169.254.32.1", preferred)])]
            )
        )
        self.assertIsNone(
            vp_test_relay._select_wsl_ipv4(
                [("vEthernet (WSL)", description, 1, [("0.0.0.0", preferred)])]
            )
        )
        self.assertIsNone(
            vp_test_relay._select_wsl_ipv4(
                [("vEthernet (WSL)", description, 2, [("172.18.32.1", preferred)])]
            )
        )

    def test_wsl_discovery_prefers_preferred_address(self):
        self.assertEqual(
            vp_test_relay._select_wsl_ipv4(
                [
                    (
                        "vEthernet (WSL)",
                        "Hyper-V Virtual Ethernet Adapter",
                        1,
                        [
                            ("172.18.32.9", vp_test_relay.IP_DAD_STATE_DEPRECATED),
                            ("172.18.32.1", vp_test_relay.IP_DAD_STATE_PREFERRED),
                        ],
                    )
                ]
            ),
            "172.18.32.1",
        )

    def test_ambiguous_wsl_adapter_candidates_fall_back(self):
        preferred = vp_test_relay.IP_DAD_STATE_PREFERRED
        description = "Hyper-V Virtual Ethernet Adapter"
        self.assertIsNone(
            vp_test_relay._select_wsl_ipv4(
                [
                    ("vEthernet (WSL)", description, 1, [("172.18.32.1", preferred)]),
                    ("vEthernet (WSL (Hyper-V firewall))", description, 1, [("169.254.40.1", preferred)]),
                ]
            )
        )

    def test_numeric_local_bind_is_preserved_as_an_explicit_override(self):
        from unittest.mock import patch

        config_path = self.log_dir / "relay.json"
        config_path.write_text(
            json.dumps({"token": "persistent-test-token-0123456789abcdef", "bind": "172.18.32.1"}),
            encoding="utf-8",
        )
        with patch.dict(os.environ, {"VP_RELAY_CONFIG_PATH": str(config_path)}, clear=True), patch(
            "vp_test_relay._discover_wsl_ipv4", side_effect=AssertionError("explicit bind must bypass discovery")
        ):
            config = RelayConfig.from_env()
        self.assertEqual(config.bind, "172.18.32.1")

    def test_numeric_local_bind_remains_an_explicit_override(self):
        from unittest.mock import patch

        config_path = self.log_dir / "relay.json"
        config_path.write_text(
            json.dumps(
                {
                    "token": "persistent-test-token-0123456789abcdef",
                    "bind": "192.168.50.20",
                }
            ),
            encoding="utf-8",
        )
        with patch.dict(os.environ, {"VP_RELAY_CONFIG_PATH": str(config_path)}, clear=True), patch(
            "vp_test_relay._discover_wsl_ipv4", side_effect=AssertionError("explicit bind must bypass discovery")
        ):
            config = RelayConfig.from_env()
        self.assertEqual(config.bind, "192.168.50.20")
        self.assertFalse(config.bind_discovery_fallback)

    def test_environment_selects_firetuner_backend_explicitly(self):
        from unittest.mock import patch

        with patch.dict(
            os.environ,
            {"VP_RELAY_BACKEND": "firetuner", "VP_RELAY_TOKEN": "x" * 32},
            clear=True,
        ):
            config = RelayConfig.from_env()
        self.assertEqual(config.backend, "firetuner")

        with patch.dict(
            os.environ,
            {"VP_RELAY_BACKEND": "unknown", "VP_RELAY_TOKEN": "x" * 32},
            clear=True,
        ):
            with self.assertRaises(vp_test_relay.ConfigurationError):
                RelayConfig.from_env()

    def test_environment_overrides_persistent_config(self):
        from unittest.mock import patch

        config_path = self.log_dir / "relay.json"
        config_path.write_text(
            json.dumps({"token": "file-token", "bind": "172.18.32.1", "backend": "firetuner"}),
            encoding="utf-8",
        )
        environment = {
            "VP_RELAY_CONFIG_PATH": str(config_path),
            "VP_RELAY_TOKEN": "environment-token",
            "VP_RELAY_BIND": "127.0.0.1",
            "VP_RELAY_BACKEND": "bridge",
        }
        with patch.dict(os.environ, environment, clear=True):
            config = RelayConfig.from_env()
        self.assertEqual(config.token, "environment-token")
        self.assertEqual(config.bind, "127.0.0.1")
        self.assertEqual(config.backend, "bridge")

    def test_missing_persistent_token_fails_for_wsl_bind(self):
        from unittest.mock import patch
        from vp_test_relay import ConfigurationError

        with patch.dict(os.environ, {}, clear=True), patch(
            "vp_test_relay._discover_wsl_ipv4", return_value="172.22.64.1"
        ):
            with self.assertRaisesRegex(ConfigurationError, "configure-vp-relay.cmd"):
                RelayConfig.from_env()

    def test_local_config_with_non_string_path_value_is_rejected(self):
        from unittest.mock import patch
        from vp_test_relay import ConfigurationError

        config_path = self.log_dir / "relay.json"
        config_path.write_text(json.dumps({"token": "x" * 32, "civ5_install_dir": []}), encoding="utf-8")
        with patch.dict(os.environ, {"VP_RELAY_CONFIG_PATH": str(config_path)}, clear=True):
            with self.assertRaises(ConfigurationError):
                RelayConfig.from_env()

    def test_firetuner_backend_keeps_lua_contract_and_health_uses_owned_client(self):
        from unittest.mock import patch
        from firetuner_client import FireTunerLuaError

        class MockFireTunerClient:
            def __init__(self):
                self.closed = False

            def health(self):
                return {
                    "connected": True,
                    "session_ready": True,
                    "ready": True,
                    "state_id": 245,
                    "state_name": "InGame",
                    "default_state_name": "InGame",
                    "default_state_available": True,
                    "default_state_count": 1,
                    "default_state_ambiguous": False,
                    "default_state_id": 245,
                    "states": [{"id": 0, "name": "Main State"}, {"id": 245, "name": "InGame"}],
                }

            def execute(self, script, timeout=None, state=None, state_id=None):
                if script == "deliberate-error":
                    raise FireTunerLuaError("ERR: mock Lua error")
                if script == "return {turn=5, player={alive=true}}":
                    return {"turn": 5, "player": {"alive": True}}
                return 4

            def close(self):
                self.closed = True

        firetuner = MockFireTunerClient()
        with patch.object(vp_test_relay, "FireTunerClient", return_value=firetuner):
            base, server = self.start_relay(backend="firetuner", token="shared-secret")

        status, _, body = self.call(base + "/health", token="shared-secret")
        health = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(health["backend"], "firetuner")
        self.assertIn("bridge", health)
        self.assertEqual(health["firetuner"]["state_id"], 245)
        self.assertTrue(health["firetuner"]["connected"])
        self.assertTrue(health["firetuner"]["ready"])
        self.assertTrue(health["firetuner"]["default_state_available"])
        self.assertEqual(len(health["firetuner"]["states"]), 2)
        self.assertTrue(health["log_directory"]["exists"])
        self.assertEqual(self.call(base + "/health")[0], 401)
        self.assertEqual(self.call(base + "/logs/lua")[0], 401)

        status, _, body = self.call(
            base + "/lua",
            method="POST",
            body={"script": "return 2 + 2"},
            token="shared-secret",
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"success": True, "result": 4})

        status, _, body = self.call(
            base + "/lua",
            method="POST",
            body={"script": "return {turn=5, player={alive=true}}"},
            token="shared-secret",
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            json.loads(body),
            {"success": True, "result": {"turn": 5, "player": {"alive": True}}},
        )

        status, _, body = self.call(
            base + "/lua",
            method="POST",
            body={"script": "deliberate-error"},
            token="shared-secret",
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            json.loads(body),
            {"success": False, "error": {"code": "LUA_EXECUTION_ERROR", "message": "ERR: mock Lua error"}},
        )

        server.server_close()
        self.assertTrue(firetuner.closed)

    def test_firetuner_health_distinguishes_connected_not_ready(self):
        from unittest.mock import patch

        class NoInGameClient:
            def health(self):
                return {
                    "connected": True,
                    "session_ready": True,
                    "ready": False,
                    "state_id": None,
                    "state_name": None,
                    "states": [{"id": 0, "name": "Main State"}],
                    "default_state_name": "InGame",
                    "default_state_available": False,
                    "default_state_count": 0,
                    "default_state_ambiguous": False,
                    "default_state_id": None,
                }
            def execute(self, script, timeout=None, state=None, state_id=None):
                raise AssertionError("not used")
            def close(self):
                pass

        with patch.object(vp_test_relay, "FireTunerClient", NoInGameClient):
            base, _ = self.start_relay(backend="firetuner")
        status, _, body = self.call(base + "/health")
        result = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(result["firetuner"]["connected"])
        self.assertFalse(result["firetuner"]["ready"])
        self.assertTrue(result["firetuner"]["session_ready"])
        self.assertFalse(result["firetuner"]["default_state_available"])

    def test_firetuner_lua_unavailable_and_not_ready_are_structured(self):
        from unittest.mock import patch
        from firetuner_client import FireTunerNotReady, FireTunerUnavailable

        class UnavailableClient:
            def health(self):
                return {"connected": False, "ready": False, "state_id": None, "state_name": None}
            def execute(self, script, timeout=None, state=None, state_id=None):
                raise FireTunerUnavailable("FireTuner is disconnected")
            def close(self):
                pass

        with patch.object(vp_test_relay, "FireTunerClient", UnavailableClient):
            base, _ = self.start_relay(backend="firetuner")
        status, _, body = self.call(base + "/lua", method="POST", body={"script": "return 4"})
        self.assertEqual(status, 503)
        self.assertEqual(json.loads(body)["error"]["code"], "FIRETUNER_UNAVAILABLE")

        class NotReadyClient(UnavailableClient):
            def execute(self, script, timeout=None, state=None, state_id=None):
                raise FireTunerNotReady("No InGame context")

        with patch.object(vp_test_relay, "FireTunerClient", NotReadyClient):
            base, _ = self.start_relay(backend="firetuner")
        status, _, body = self.call(base + "/lua", method="POST", body={"script": "return 4"})
        self.assertEqual(status, 503)
        self.assertEqual(json.loads(body)["error"]["code"], "FIRETUNER_NOT_READY")

    def test_firetuner_states_endpoint_exposes_latest_snapshot_and_auth(self):
        from unittest.mock import patch

        class SnapshotClient:
            def __init__(self):
                self.snapshot = {
                    "connected": True,
                    "session_ready": True,
                    "states": [{"id": 0, "name": "Main State"}, {"id": 245, "name": "InGame"}],
                    "default_state_name": "InGame",
                    "default_state_available": True,
                    "default_state_count": 1,
                    "default_state_ambiguous": False,
                    "default_state_id": 245,
                }

            def health(self):
                return self.snapshot

            def execute(self, script, timeout=None, state=None, state_id=None):
                return 4

            def close(self):
                pass

        client = SnapshotClient()
        with patch.object(vp_test_relay, "FireTunerClient", return_value=client):
            base, _ = self.start_relay(backend="firetuner", token="shared-secret")

        self.assertEqual(self.call(base + "/firetuner/states")[0], 401)
        status, _, body = self.call(base + "/firetuner/states", token="shared-secret")
        response = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(response["backend"], "firetuner")
        self.assertTrue(response["connected"])
        self.assertEqual(response["states"], client.snapshot["states"])
        self.assertEqual(response["default_state"]["state_id"], 245)

        client.snapshot["states"] = [
            {"id": 0, "name": "Main State"},
            {"id": 811, "name": "InGame"},
        ]
        client.snapshot["default_state_id"] = 811
        status, _, body = self.call(base + "/firetuner/states", token="shared-secret")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["states"][-1], {"id": 811, "name": "InGame"})
        self.assertEqual(self.call(base + "/firetuner/states?extra=1", token="shared-secret")[0], 400)

        client.snapshot.update(
            states=[{"id": 0, "name": "Main State"}],
            default_state_available=False,
            default_state_count=0,
            default_state_ambiguous=False,
            default_state_id=None,
        )
        status, _, body = self.call(base + "/firetuner/states", token="shared-secret")
        response = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(response["connected"])
        self.assertEqual(response["states"], [{"id": 0, "name": "Main State"}])
        self.assertFalse(response["default_state"]["available"])

    def test_firetuner_lua_selectors_and_default_shorthand(self):
        from unittest.mock import patch

        class SelectorClient:
            def __init__(self):
                self.calls = []

            def health(self):
                return {"connected": True, "session_ready": True, "states": []}

            def execute(self, script, timeout=None, state=None, state_id=None):
                self.calls.append((script, state, state_id))
                return {"state": state, "state_id": state_id}

            def close(self):
                pass

        client = SelectorClient()
        with patch.object(vp_test_relay, "FireTunerClient", return_value=client):
            base, _ = self.start_relay(backend="firetuner")

        for payload in (
            {"script": "return Game.GetGameTurn()"},
            {"script": "return 1", "state": "Main State"},
            {"script": "return 2", "state_id": 245},
        ):
            self.assertEqual(self.call(base + "/lua", method="POST", body=payload)[0], 200)
        self.assertEqual(
            client.calls,
            [
                ("return Game.GetGameTurn()", None, None),
                ("return 1", "Main State", None),
                ("return 2", None, 245),
            ],
        )

    def test_firetuner_selector_errors_are_structured(self):
        from unittest.mock import patch
        from firetuner_client import FireTunerAmbiguousState, FireTunerStateNotFound

        class SelectorErrorClient:
            def health(self):
                return {"connected": True, "session_ready": True, "states": []}

            def execute(self, script, timeout=None, state=None, state_id=None):
                if state == "missing" or state_id == 404:
                    raise FireTunerStateNotFound("requested Lua state is not available")
                if state == "duplicate":
                    raise FireTunerAmbiguousState("Multiple Lua states are named 'duplicate'; specify state_id")
                return 1

            def close(self):
                pass

        with patch.object(vp_test_relay, "FireTunerClient", SelectorErrorClient):
            base, _ = self.start_relay(backend="firetuner")

        for payload, status, code in (
            ({"script": "return 1", "state": "missing"}, 404, "FIRETUNER_STATE_NOT_FOUND"),
            ({"script": "return 1", "state_id": 404}, 404, "FIRETUNER_STATE_NOT_FOUND"),
            ({"script": "return 1", "state": "duplicate"}, 409, "FIRETUNER_AMBIGUOUS_STATE"),
        ):
            actual_status, _, body = self.call(base + "/lua", method="POST", body=payload)
            self.assertEqual(actual_status, status)
            self.assertEqual(json.loads(body)["error"]["code"], code)

        for payload in (
            {"script": "return 1", "state": "InGame", "state_id": 245},
            {"script": "return 1", "state": ""},
            {"script": "return 1", "state_id": True},
        ):
            actual_status, _, body = self.call(base + "/lua", method="POST", body=payload)
            self.assertEqual(actual_status, 400)
            self.assertEqual(json.loads(body)["error"]["code"], "INVALID_STATE_SELECTOR")

    def test_firetuner_states_is_unavailable_when_bridge_backend_selected(self):
        base, _ = self.start_relay()
        status, _, body = self.call(base + "/firetuner/states")
        self.assertEqual(status, 503)
        self.assertEqual(json.loads(body)["error"]["code"], "FIRETUNER_DISABLED")

    def test_bridge_backend_rejects_firetuner_state_selectors(self):
        base, _ = self.start_relay(bridge_url=self.mock_bridge_url)
        status, _, body = self.call(
            base + "/lua", method="POST", body={"script": "return 4", "state": "Main State"}
        )
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body)["error"]["code"], "STATE_SELECTOR_UNSUPPORTED")

    def test_game_status_and_fixed_lifecycle_endpoints_require_auth(self):
        class FakeGameController:
            def __init__(self):
                self.calls = []

            def status(self, firetuner=None):
                return {
                    "game": "civilization-v",
                    "configured": True,
                    "running": False,
                    "starting": False,
                    "operation": "idle",
                    "firetuner": {
                        "connected": bool((firetuner or {}).get("connected")),
                        "ready": bool((firetuner or {}).get("session_ready")),
                        "ingame_available": False,
                    },
                }

            def start(self):
                self.calls.append("start")
                return {"success": True, "action": "start", "status": "launch_requested"}

            def stop(self):
                self.calls.append("stop")
                return {"success": True, "action": "stop", "status": "stopped"}

            def restart(self):
                self.calls.append("restart")
                return {"success": True, "action": "restart", "status": "launch_requested"}

        game = FakeGameController()
        base, _ = self.start_relay(token="lifecycle-secret", game_controller=game)
        for path, method in (
            ("/game/status", "GET"),
            ("/game/start", "POST"),
            ("/game/stop", "POST"),
            ("/game/restart", "POST"),
        ):
            self.assertEqual(self.call(base + path, method=method)[0], 401)

        status, _, body = self.call(base + "/game/status", token="lifecycle-secret")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["game"], "civilization-v")
        self.assertFalse(json.loads(body)["running"])

        for action in ("start", "stop", "restart"):
            status, _, body = self.call(
                base + "/game/" + action,
                method="POST",
                token="lifecycle-secret",
            )
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body)["action"], action)
        self.assertEqual(game.calls, ["start", "stop", "restart"])

    def test_game_lifecycle_rejects_bodies_queries_and_unknown_control_routes(self):
        class FakeGameController:
            def __init__(self):
                self.calls = []

            def status(self, firetuner=None):
                return {"running": False}

            def start(self):
                self.calls.append("start")
                return {"success": True}

            stop = start
            restart = start

        game = FakeGameController()
        base, _ = self.start_relay(token="lifecycle-secret", game_controller=game)
        for action in ("start", "stop", "restart"):
            status, _, body = self.call(
                base + "/game/" + action,
                method="POST",
                body={"executable": "C:\\anything.exe", "path": "C:\\", "pid": 123, "args": ["x"]},
                token="lifecycle-secret",
            )
            self.assertEqual(status, 400)
            self.assertEqual(json.loads(body)["error"]["code"], "UNEXPECTED_BODY")
        self.assertEqual(game.calls, [])
        self.assertEqual(self.call(base + "/game/status?pid=123", token="lifecycle-secret")[0], 400)
        self.assertEqual(self.call(base + "/game/start?exe=x", method="POST", token="lifecycle-secret")[0], 400)
        for route in ("/exec", "/process", "/game/launch"):
            self.assertEqual(self.call(base + route, method="POST", token="lifecycle-secret")[0], 404)
        self.assertEqual(game.calls, [])

    def test_game_lifecycle_requires_auth_even_on_loopback_without_a_token(self):
        base, _ = self.start_relay()
        status, _, body = self.call(base + "/game/start", method="POST")
        self.assertEqual(status, 503)
        self.assertEqual(json.loads(body)["error"]["code"], "AUTHENTICATION_NOT_CONFIGURED")


if __name__ == "__main__":
    unittest.main()
