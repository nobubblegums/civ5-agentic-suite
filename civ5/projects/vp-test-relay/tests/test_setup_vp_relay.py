import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import setup_vp_relay


class SetupConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.install = self.root / "civ5"
        self.install.mkdir()
        (self.install / "civilizationv.exe").write_bytes(b"test fixture")
        self.config_path = self.root / "relay.json"

    def tearDown(self):
        self.temp.cleanup()

    def test_complete_persistent_configuration_passes_setup_check(self):
        self.config_path.write_text(
            json.dumps(
                {
                    "token": "persisted-test-token-0123456789abcdef",
                    "civ5_install_dir": str(self.install),
                }
            ),
            encoding="utf-8",
        )
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(setup_vp_relay._configuration_is_ready(self.config_path))

    def test_missing_token_or_install_fails_setup_check(self):
        self.config_path.write_text(json.dumps({"civ5_install_dir": str(self.install)}), encoding="utf-8")
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(setup_vp_relay._configuration_is_ready(self.config_path))

        self.config_path.write_text(json.dumps({"token": "x" * 32}), encoding="utf-8")
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(setup_vp_relay._configuration_is_ready(self.config_path))

    def test_old_pinned_wsl_bind_triggers_setup_migration(self):
        self.config_path.write_text(
            json.dumps(
                {
                    "token": "persisted-test-token-0123456789abcdef",
                    "civ5_install_dir": str(self.install),
                    "bind": "172.18.32.1",
                }
            ),
            encoding="utf-8",
        )
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(setup_vp_relay._configuration_is_ready(self.config_path))

    def test_environment_token_and_install_override_saved_values(self):
        other_install = self.root / "other"
        other_install.mkdir()
        (other_install / "civilizationv_dx11.exe").write_bytes(b"test fixture")
        self.config_path.write_text(json.dumps({"token": "old-token", "civ5_install_dir": "missing"}), encoding="utf-8")
        with patch.dict(
            os.environ,
            {"VP_RELAY_TOKEN": "environment-token-0123456789abcdef", "VP_CIV5_INSTALL_DIR": str(other_install)},
            clear=True,
        ):
            self.assertTrue(setup_vp_relay._configuration_is_ready(self.config_path))


if __name__ == "__main__":
    unittest.main()
