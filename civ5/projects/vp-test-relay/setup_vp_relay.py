#!/usr/bin/env python3
"""One-time Windows-local configuration for start-vp-relay.cmd."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import secrets
import string
import sys
import tempfile
from pathlib import Path

from game_lifecycle import PROCESS_NAMES
from vp_test_relay import (
    DEFAULT_RELAY_BACKEND,
    DEFAULT_RELAY_PORT,
    LEGACY_STATIC_RELAY_BIND,
    default_local_config_path,
)


def _has_civ5_executable(root: Path) -> bool:
    candidates = [root / name for name in PROCESS_NAMES]
    candidates.extend(root / "Debug" / name for name in PROCESS_NAMES)
    return any(path.is_file() for path in candidates)


def _choose_install_dir() -> Path:
    configured = os.environ.get("VP_CIV5_INSTALL_DIR")
    if configured:
        candidate = Path(configured).expanduser()
        if _has_civ5_executable(candidate):
            return candidate
        raise RuntimeError("VP_CIV5_INSTALL_DIR does not contain a supported Civ V executable")

    program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    default = Path(program_files_x86) / "Steam" / "steamapps" / "common" / "Sid Meier's Civilization V"
    if _has_civ5_executable(default):
        return default

    print("Civ V was not found in the observed Steam installation directory.")
    print("Enter the Civ V installation directory that contains CivilizationV.exe or CivilizationV_DX11.exe.")
    while True:
        raw_path = input("Civ V install directory: ").strip().strip('"')
        if not raw_path:
            raise RuntimeError("A verified local Civ V install directory is required for lifecycle control")
        candidate = Path(raw_path).expanduser()
        if _has_civ5_executable(candidate):
            return candidate
        print("No supported Civ V executable was found there or in its Debug subdirectory.")


def _write_config(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix="relay-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(value, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, path)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass


def _configuration_is_ready(path: Path) -> bool:
    try:
        with path.open("r", encoding="utf-8") as stream:
            config = json.load(stream)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False
    if not isinstance(config, dict):
        return False
    if config.get("bind") == LEGACY_STATIC_RELAY_BIND:
        return False
    token = os.environ.get("VP_RELAY_TOKEN") or config.get("token")
    install = os.environ.get("VP_CIV5_INSTALL_DIR") or config.get("civ5_install_dir")
    if not isinstance(token, str) or len(token) < 32 or not isinstance(install, str) or not install:
        return False
    safe_characters = set(string.ascii_letters + string.digits + "_.+/=-")
    return set(token) <= safe_characters and _has_civ5_executable(Path(install).expanduser())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit nonzero if first-time setup is needed")
    args = parser.parse_args()
    if os.name != "nt":
        if args.check:
            return 1
        print("configure-vp-relay.cmd must be run on Windows", file=sys.stderr)
        return 2
    path = default_local_config_path()
    if path is None:
        if args.check:
            return 1
        print("Could not determine the Windows-local relay config path", file=sys.stderr)
        return 2
    if args.check:
        return 0 if _configuration_is_ready(path) else 1

    existing = {}
    try:
        with path.open("r", encoding="utf-8") as stream:
            parsed = json.load(stream)
            if isinstance(parsed, dict):
                existing = parsed
    except (OSError, UnicodeError, json.JSONDecodeError):
        pass

    token = os.environ.get("VP_RELAY_TOKEN") or existing.get("token")
    if token is not None and not isinstance(token, str):
        print("The saved bearer token must be a string", file=sys.stderr)
        return 2
    generated = False
    if not token:
        token = getpass.getpass("Paste the existing WSL token (blank to generate a new token): ").strip()
    if not token:
        token = secrets.token_urlsafe(32)
        generated = True
    if len(token) < 32:
        print("The bearer token must contain at least 32 characters", file=sys.stderr)
        return 2
    safe_characters = set(string.ascii_letters + string.digits + "_.+/=-")
    if not set(token) <= safe_characters:
        print("Use a URL-safe token containing only letters, digits, _ . + / = and -", file=sys.stderr)
        return 2

    existing_install = existing.get("civ5_install_dir")
    if os.environ.get("VP_CIV5_INSTALL_DIR"):
        install_dir = _choose_install_dir()
    elif isinstance(existing_install, str) and existing_install and _has_civ5_executable(Path(existing_install)):
        install_dir = Path(existing_install)
    else:
        install_dir = _choose_install_dir()
    config = {
        "token": token,
        "port": DEFAULT_RELAY_PORT,
        "backend": DEFAULT_RELAY_BACKEND,
        "civ5_install_dir": str(install_dir),
    }
    existing_bind = existing.get("bind")
    if (
        isinstance(existing_bind, str)
        and existing_bind.strip().lower() != "auto"
        and existing_bind != LEGACY_STATIC_RELAY_BIND
    ):
        config["bind"] = existing_bind
    _write_config(path, config)
    print("Saved relay configuration to %s" % path)
    print("The token is stored locally and will not be printed by normal relay startup.")
    if generated:
        print("One-time WSL token (save it to ~/.config/vp-test/token):")
        print(token)
    else:
        print("The existing WSL token was saved; no token value was displayed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
