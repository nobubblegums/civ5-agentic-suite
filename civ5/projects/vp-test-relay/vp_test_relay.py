#!/usr/bin/env python3
"""Narrow Windows-side HTTP relay for Civ5 Lua execution and whitelisted logs."""

from __future__ import annotations

import argparse
import ctypes
import hmac
import ipaddress
import json
import os
import re
import socket
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, Mapping, Optional, Tuple

from firetuner_client import FireTunerClient, FireTunerClientError
from game_lifecycle import Civ5LifecycleController, GameControlError


LOG_FILES = {
    "lua": "Lua.log",
    "database": "Database.log",
    "xml": "xml.log",
    "connection": "connection.log",
    "connection-pipe": "connection-pipe.log",
}

MAX_LUA_REQUEST_BYTES = 1024 * 1024
MAX_BRIDGE_RESPONSE_BYTES = 8 * 1024 * 1024
HEALTH_TIMEOUT_SECONDS = 2.0
LUA_TIMEOUT_SECONDS = 300.0
DEFAULT_RELAY_BIND = "auto"
LEGACY_STATIC_RELAY_BIND = "172.18.32.1"
LOOPBACK_BIND_FALLBACK = "127.0.0.1"
IP_DAD_STATE_DEPRECATED = 3
IP_DAD_STATE_PREFERRED = 4
DEFAULT_RELAY_PORT = 8765
DEFAULT_RELAY_BACKEND = "firetuner"
LOCAL_CONFIG_FILENAME = "relay.json"
LOCAL_CONFIG_ENV = "VP_RELAY_CONFIG_PATH"

# This is the install root observed in the successful FireTuner APP response.
# Windows setup verifies it locally and permits a trusted local override.
DEFAULT_CIV5_INSTALL_DIR = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common\Sid Meier's Civilization V"
)
EXIT_CONFIRM_STATE_NAMES = frozenset(("ExitConfirm", "MainMenu"))
EXIT_CONFIRM_TIMEOUT_SECONDS = 1.0
# Assets/UI/FrontEnd/ExitConfirm.lua registers OnYes on Controls.Yes. OnYes
# pops this context and calls UI.ExitGame(). Check visibility in the same Lua
# command so a hidden context can never accidentally close the game.
# ExitConfirm.xml's root Context is named MainMenu, so accept either the file
# label or that source-defined context label in FireTuner's state list.
EXIT_CONFIRMATION_SCRIPT = (
    'if ContextPtr ~= nil and not ContextPtr:IsHidden() '
    'and type(OnYes) == "function" then OnYes(); return true end; return false'
)


class ConfigurationError(ValueError):
    pass


class LogReadError(Exception):
    def __init__(self, code: str, message: str, status: int) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


def default_local_config_path(environ: Optional[Mapping[str, str]] = None) -> Optional[Path]:
    values = os.environ if environ is None else environ
    explicit = values.get(LOCAL_CONFIG_ENV)
    if explicit:
        return Path(explicit).expanduser()
    if os.name != "nt":
        return None
    local_app_data = values.get("LOCALAPPDATA")
    if not local_app_data:
        profile = values.get("USERPROFILE")
        if not profile:
            raise ConfigurationError("Could not resolve the Windows local application-data directory")
        local_app_data = str(Path(profile) / "AppData" / "Local")
    return Path(local_app_data) / "vp-test-relay" / LOCAL_CONFIG_FILENAME


def _read_local_config(path: Optional[Path]) -> dict:
    if path is None or not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as stream:
            config = json.load(stream)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ConfigurationError("Could not read trusted relay configuration at %s" % path) from exc
    if not isinstance(config, dict):
        raise ConfigurationError("Trusted relay configuration must contain a JSON object")
    allowed = {
        "token",
        "bind",
        "port",
        "backend",
        "bridge_url",
        "log_dir",
        "max_response_bytes",
        "civ5_install_dir",
    }
    unknown = set(config) - allowed
    if unknown:
        raise ConfigurationError("Trusted relay configuration has unknown keys: %s" % ", ".join(sorted(unknown)))
    return config


def _configured_value(
    environ: Mapping[str, str], local: dict, env_name: str, config_name: str, default: object
) -> object:
    if env_name in environ:
        return environ[env_name]
    return local.get(config_name, default)


def _select_wsl_ipv4(adapters) -> Optional[str]:
    """Choose one usable address from a uniquely identified active WSL adapter."""
    matching_adapters = []
    for friendly_name, description, oper_status, addresses in adapters:
        name = str(friendly_name).strip()
        is_wsl_vethernet = (
            re.match(r"^vEthernet\s*\(", name, re.IGNORECASE) is not None
            and re.search(r"\bWSL\b", name, re.IGNORECASE) is not None
        )
        is_hyperv_ethernet = "hyper-v virtual ethernet adapter" in str(description).casefold()
        if not is_wsl_vethernet or not is_hyperv_ethernet or oper_status != 1:
            continue
        matching_adapters.append(addresses)

    # A duplicate WSL-marked Hyper-V adapter is ambiguous; do not guess which
    # one is the WSL host-side interface.
    if len(matching_adapters) != 1:
        return None

    addresses = []
    for value, dad_state in matching_adapters[0]:
        if dad_state not in (IP_DAD_STATE_DEPRECATED, IP_DAD_STATE_PREFERRED):
            continue
        try:
            address = ipaddress.ip_address(value)
        except ValueError:
            continue
        if (
            isinstance(address, ipaddress.IPv4Address)
            and not address.is_loopback
            and not address.is_link_local
            and not address.is_unspecified
            and not address.is_multicast
        ):
            addresses.append((address, dad_state))
    if not addresses:
        return None

    preferred = [item for item in addresses if item[1] == IP_DAD_STATE_PREFERRED]
    selected_pool = preferred or addresses
    return str(sorted((item[0] for item in selected_pool), key=int)[0])


def _discover_wsl_ipv4() -> Optional[str]:
    """Read the IPv4 address from the uniquely identified Windows WSL adapter."""
    if os.name != "nt":
        return None

    from ctypes import wintypes

    class SOCKET_ADDRESS(ctypes.Structure):
        _fields_ = [("lpSockaddr", ctypes.c_void_p), ("iSockaddrLength", ctypes.c_int)]

    class IP_ADAPTER_UNICAST_ADDRESS(ctypes.Structure):
        pass

    IP_ADAPTER_UNICAST_ADDRESS._fields_ = [
        ("Length", wintypes.ULONG),
        ("Flags", wintypes.DWORD),
        ("Next", ctypes.POINTER(IP_ADAPTER_UNICAST_ADDRESS)),
        ("Address", SOCKET_ADDRESS),
        ("PrefixOrigin", ctypes.c_int),
        ("SuffixOrigin", ctypes.c_int),
        ("DadState", ctypes.c_int),
        ("ValidLifetime", wintypes.ULONG),
        ("PreferredLifetime", wintypes.ULONG),
        ("LeaseLifetime", wintypes.ULONG),
        ("OnLinkPrefixLength", ctypes.c_ubyte),
    ]

    class IP_ADAPTER_ADDRESSES(ctypes.Structure):
        pass

    IP_ADAPTER_ADDRESSES._fields_ = [
        ("Length", wintypes.ULONG),
        ("IfIndex", wintypes.DWORD),
        ("Next", ctypes.POINTER(IP_ADAPTER_ADDRESSES)),
        ("AdapterName", ctypes.c_char_p),
        ("FirstUnicastAddress", ctypes.POINTER(IP_ADAPTER_UNICAST_ADDRESS)),
        ("FirstAnycastAddress", ctypes.c_void_p),
        ("FirstMulticastAddress", ctypes.c_void_p),
        ("FirstDnsServerAddress", ctypes.c_void_p),
        ("DnsSuffix", wintypes.LPWSTR),
        ("Description", wintypes.LPWSTR),
        ("FriendlyName", wintypes.LPWSTR),
        ("PhysicalAddress", ctypes.c_ubyte * 8),
        ("PhysicalAddressLength", wintypes.DWORD),
        ("Flags", wintypes.DWORD),
        ("Mtu", wintypes.DWORD),
        ("IfType", wintypes.DWORD),
        ("OperStatus", wintypes.DWORD),
        ("Ipv6IfIndex", wintypes.DWORD),
        ("ZoneIndices", wintypes.DWORD * 16),
        ("FirstPrefix", ctypes.c_void_p),
    ]

    try:
        iphlpapi = ctypes.WinDLL("iphlpapi", use_last_error=True)
        get_adapters = iphlpapi.GetAdaptersAddresses
    except (AttributeError, OSError):
        return None
    adapter_pointer = ctypes.POINTER(IP_ADAPTER_ADDRESSES)
    get_adapters.argtypes = [
        wintypes.ULONG,
        wintypes.ULONG,
        ctypes.c_void_p,
        adapter_pointer,
        ctypes.POINTER(wintypes.ULONG),
    ]
    get_adapters.restype = wintypes.ULONG

    buffer_size = wintypes.ULONG(0)
    result = get_adapters(socket.AF_INET, 0x0002 | 0x0004 | 0x0008, None, None, ctypes.byref(buffer_size))
    if result not in (0, 111) or buffer_size.value == 0:  # NO_ERROR / ERROR_BUFFER_OVERFLOW
        return None
    buffer = ctypes.create_string_buffer(buffer_size.value)
    result = get_adapters(
        socket.AF_INET,
        0x0002 | 0x0004 | 0x0008,
        None,
        ctypes.cast(buffer, adapter_pointer),
        ctypes.byref(buffer_size),
    )
    if result != 0:
        return None

    adapters = []
    current = ctypes.cast(buffer, adapter_pointer)
    while current:
        adapter = current.contents
        addresses = []
        unicast = adapter.FirstUnicastAddress
        while unicast:
            unicast_address = unicast.contents
            sockaddr = unicast_address.Address
            if sockaddr.lpSockaddr and sockaddr.iSockaddrLength >= 8:
                raw = ctypes.string_at(sockaddr.lpSockaddr, sockaddr.iSockaddrLength)
                family = int.from_bytes(raw[:2], byteorder=sys.byteorder)
                if family == socket.AF_INET:
                    addresses.append((socket.inet_ntoa(raw[4:8]), unicast_address.DadState))
            unicast = unicast_address.Next
        adapters.append((adapter.FriendlyName, adapter.Description, adapter.OperStatus, addresses))
        current = adapter.Next
    return _select_wsl_ipv4(adapters)


def _resolve_relay_bind(environ: Mapping[str, str], local: dict) -> Tuple[str, bool]:
    """Resolve explicit overrides or discover WSL; otherwise bind loopback."""
    if "VP_RELAY_BIND" in environ:
        raw_bind = environ["VP_RELAY_BIND"]
    else:
        raw_bind = local.get("bind", DEFAULT_RELAY_BIND)

    if not isinstance(raw_bind, str):
        raise ConfigurationError("VP_RELAY_BIND must be 'auto' or a numeric IPv4 or IPv6 address")
    raw_bind = raw_bind.strip()
    if raw_bind.lower() == "auto":
        try:
            discovered = _discover_wsl_ipv4()
            if discovered:
                address = ipaddress.ip_address(discovered)
                if (
                    isinstance(address, ipaddress.IPv4Address)
                    and not address.is_loopback
                    and not address.is_link_local
                    and not address.is_unspecified
                    and not address.is_multicast
                ):
                    return str(address), False
        except (OSError, ValueError):
            pass
        return LOOPBACK_BIND_FALLBACK, True

    try:
        return str(ipaddress.ip_address(raw_bind)), False
    except ValueError as exc:
        raise ConfigurationError("VP_RELAY_BIND must be 'auto' or a numeric IPv4 or IPv6 address") from exc


def _documents_directory() -> Path:
    """Resolve the Windows known Documents folder, including folder redirection."""
    if os.name == "nt":
        try:
            buffer = ctypes.create_unicode_buffer(32768)
            # CSIDL_PERSONAL is the Windows Documents known folder and honors
            # the user's redirected Documents location.
            result = ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer)
            if result == 0 and buffer.value:
                return Path(buffer.value)
        except (AttributeError, OSError):
            pass

        profile = os.environ.get("USERPROFILE")
        if profile:
            return Path(profile) / "Documents"
        raise ConfigurationError("Could not resolve the Windows Documents directory")

    # This fallback keeps local development and unit tests usable off Windows.
    return Path.home() / "Documents"


def default_civ5_log_directory() -> Path:
    return _documents_directory() / "My Games" / "Sid Meier's Civilization 5" / "Logs"


def _validate_bridge_url(value: str) -> str:
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ConfigurationError("VP_BRIDGE_URL must be an http(s) base URL")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ConfigurationError("VP_BRIDGE_URL cannot contain credentials, a query, or a fragment")
    return value.rstrip("/")


@dataclass(frozen=True)
class RelayConfig:
    bind: str = LOOPBACK_BIND_FALLBACK
    port: int = DEFAULT_RELAY_PORT
    token: Optional[str] = None
    bridge_url: str = "http://127.0.0.1:5000"
    log_dir: Path = Path(".")
    max_response_bytes: int = 65536
    backend: str = DEFAULT_RELAY_BACKEND
    civ5_install_dir: Optional[Path] = None
    config_path: Optional[Path] = None
    bind_discovery_fallback: bool = False

    @property
    def is_loopback(self) -> bool:
        return ipaddress.ip_address(self.bind).is_loopback

    @classmethod
    def from_env(cls, environ: Optional[Mapping[str, str]] = None) -> "RelayConfig":
        values = os.environ if environ is None else environ
        config_path = default_local_config_path(values)
        local = _read_local_config(config_path)

        bind, bind_discovery_fallback = _resolve_relay_bind(values, local)

        try:
            port = int(_configured_value(values, local, "VP_RELAY_PORT", "port", DEFAULT_RELAY_PORT))
        except (TypeError, ValueError) as exc:
            raise ConfigurationError("VP_RELAY_PORT must be an integer") from exc
        if port < 1 or port > 65535:
            raise ConfigurationError("VP_RELAY_PORT must be between 1 and 65535")

        raw_token = _configured_value(values, local, "VP_RELAY_TOKEN", "token", None)
        if raw_token is not None and not isinstance(raw_token, str):
            raise ConfigurationError("The configured bearer token must be a string")
        token = raw_token or None
        if not ipaddress.ip_address(bind).is_loopback and not token:
            raise ConfigurationError(
                "A bearer token is required for the WSL-reachable bind. Run configure-vp-relay.cmd first."
            )
        if not ipaddress.ip_address(bind).is_loopback and len(token) < 32:
            raise ConfigurationError("The bearer token must contain at least 32 characters for a WSL-reachable bind")

        raw_bridge_url = _configured_value(
            values, local, "VP_BRIDGE_URL", "bridge_url", "http://127.0.0.1:5000"
        )
        if not isinstance(raw_bridge_url, str):
            raise ConfigurationError("VP_BRIDGE_URL must be an http(s) base URL")
        bridge_url = _validate_bridge_url(raw_bridge_url.strip())

        raw_backend = _configured_value(values, local, "VP_RELAY_BACKEND", "backend", DEFAULT_RELAY_BACKEND)
        if not isinstance(raw_backend, str):
            raise ConfigurationError("VP_RELAY_BACKEND must be 'bridge' or 'firetuner'")
        backend = raw_backend.strip().lower()
        if backend not in ("bridge", "firetuner"):
            raise ConfigurationError("VP_RELAY_BACKEND must be 'bridge' or 'firetuner'")

        configured_log_dir = _configured_value(values, local, "VP_CIV5_LOG_DIR", "log_dir", None)
        if configured_log_dir is not None and not isinstance(configured_log_dir, str):
            raise ConfigurationError("VP_CIV5_LOG_DIR must be a path string")
        log_dir = (
            Path(configured_log_dir).expanduser()
            if configured_log_dir
            else default_civ5_log_directory()
        )

        try:
            max_response_bytes = int(
                _configured_value(values, local, "VP_RELAY_MAX_RESPONSE_BYTES", "max_response_bytes", "65536")
            )
        except (TypeError, ValueError) as exc:
            raise ConfigurationError("VP_RELAY_MAX_RESPONSE_BYTES must be an integer") from exc
        if max_response_bytes < 256 or max_response_bytes > 16 * 1024 * 1024:
            raise ConfigurationError(
                "VP_RELAY_MAX_RESPONSE_BYTES must be between 256 and 16777216"
            )

        raw_install_dir = _configured_value(
            values, local, "VP_CIV5_INSTALL_DIR", "civ5_install_dir", None
        )
        if raw_install_dir is not None and not isinstance(raw_install_dir, str):
            raise ConfigurationError("The configured Civ V installation directory must be a string")
        install_dir = Path(raw_install_dir).expanduser() if raw_install_dir else None

        return cls(
            bind=bind,
            port=port,
            token=token,
            bridge_url=bridge_url,
            log_dir=log_dir,
            max_response_bytes=max_response_bytes,
            backend=backend,
            civ5_install_dir=install_dir,
            config_path=config_path,
            bind_discovery_fallback=bind_discovery_fallback,
        )


class LogReader:
    """Read only the fixed Civ5 log names, with byte-offset cursors."""

    def __init__(self, log_dir: Path, max_response_bytes: int) -> None:
        self._log_dir = log_dir
        self._max_response_bytes = max_response_bytes
        self._identity_lock = threading.Lock()
        self._identities: Dict[str, Tuple[int, int]] = {}

    def log_presence(self) -> Dict[str, bool]:
        present: Dict[str, bool] = {}
        for name, filename in LOG_FILES.items():
            try:
                present[name] = (self._log_dir / filename).is_file()
            except OSError:
                present[name] = False
        return present

    def read(self, name: str, cursor: Optional[int]) -> Tuple[dict, bytes]:
        filename = LOG_FILES.get(name)
        if filename is None:
            raise LogReadError("UNKNOWN_LOG", "That log name is not available", 404)

        path = self._log_dir / filename
        try:
            # Binary reads keep cursors stable as byte offsets. Civ5 may keep
            # appending to this handle; the initial file size bounds this read.
            with path.open("rb", buffering=0) as stream:
                stat = os.fstat(stream.fileno())
                size = stat.st_size
                identity = (int(stat.st_dev), int(stat.st_ino))

                with self._identity_lock:
                    previous_identity = self._identities.get(name)
                    self._identities[name] = identity

                reset = False
                if cursor is not None:
                    if cursor > size or (previous_identity is not None and previous_identity != identity):
                        reset = True

                if cursor is None:
                    # An initial read is a tail. The response builder may trim
                    # its beginning further to fit the configured JSON limit.
                    start = max(0, size - self._max_response_bytes)
                    stream.seek(start)
                    raw = stream.read(size - start)
                    response_cursor = start + len(raw)
                    body = self._bounded_log_body(name, raw, response_cursor, reset, tail=True)
                else:
                    start = 0 if reset else cursor
                    start = min(start, size)
                    stream.seek(start)
                    raw = stream.read(min(self._max_response_bytes, size - start))
                    body = self._bounded_log_body(name, raw, start, reset, tail=False)
        except FileNotFoundError as exc:
            raise LogReadError("LOG_NOT_FOUND", "The requested Civ5 log does not exist", 404) from exc
        except OSError as exc:
            raise LogReadError("LOG_READ_FAILED", "The requested Civ5 log could not be read", 500) from exc

        return body, _json_bytes(body)

    def _bounded_log_body(
        self,
        name: str,
        raw: bytes,
        start_or_cursor: int,
        reset: bool,
        tail: bool,
    ) -> dict:
        def build(length: int) -> Tuple[dict, bytes]:
            if tail:
                text_bytes = raw[len(raw) - length :] if length else b""
                next_cursor = start_or_cursor
            else:
                text_bytes = raw[:length]
                next_cursor = start_or_cursor + length
            body = {
                "log": name,
                "cursor": next_cursor,
                "reset": reset,
                "text": text_bytes.decode("utf-8", errors="replace"),
            }
            return body, _json_bytes(body)

        # JSON escaping can make a byte of log text larger on the wire. Binary
        # search for the largest prefix (or tail) whose complete HTTP body stays
        # under the configured response limit.
        low, high = 0, len(raw)
        best_body, _ = build(0)
        while low <= high:
            middle = (low + high) // 2
            candidate_body, candidate_encoded = build(middle)
            if len(candidate_encoded) <= self._max_response_bytes:
                best_body = candidate_body
                low = middle + 1
            else:
                high = middle - 1
        return best_body


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


class BridgeClient:
    def __init__(self, bridge_url: str) -> None:
        self._base_url = bridge_url.rstrip("/")
        self._opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _NoRedirectHandler()
        )

    def health(self) -> dict:
        request = urllib.request.Request(self._base_url + "/health", method="GET")
        try:
            with self._opener.open(request, timeout=HEALTH_TIMEOUT_SECONDS) as response:
                status = response.status
                payload = response.read(65536)
        except urllib.error.HTTPError as exc:
            # An HTTP status proves that the configured bridge host answered.
            status = exc.code
            try:
                payload = exc.read(65536)
            except OSError:
                payload = b""
        except (urllib.error.URLError, TimeoutError, OSError):
            return {"reachable": False, "dll_connected": None}

        dll_connected = None
        try:
            decoded = json.loads(payload.decode("utf-8"))
            result = decoded.get("result", decoded) if isinstance(decoded, dict) else {}
            if isinstance(result, dict) and isinstance(result.get("dll_connected"), bool):
                dll_connected = result["dll_connected"]
        except (UnicodeDecodeError, json.JSONDecodeError):
            pass
        return {"reachable": True, "http_status": status, "dll_connected": dll_connected}

    def execute(self, script: str) -> Tuple[int, bytes, str]:
        payload = _json_bytes({"script": script})
        request = urllib.request.Request(
            self._base_url + "/lua/execute",
            data=payload,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )

        try:
            with self._opener.open(request, timeout=LUA_TIMEOUT_SECONDS) as response:
                status = response.status
                content_type = response.headers.get("Content-Type", "application/json")
                body = response.read(MAX_BRIDGE_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as exc:
            status = exc.code
            content_type = exc.headers.get("Content-Type", "application/json")
            try:
                body = exc.read(MAX_BRIDGE_RESPONSE_BYTES + 1)
            except OSError as read_error:
                raise ConnectionError("Could not read the Vox Deorum bridge response") from read_error
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ConnectionError("The Vox Deorum bridge could not be reached") from exc

        if len(body) > MAX_BRIDGE_RESPONSE_BYTES:
            raise OverflowError("The Vox Deorum bridge response exceeded the relay limit")
        return status, body, content_type


class RelayApplication:
    def __init__(self, config: RelayConfig, game_controller=None) -> None:
        self.config = config
        self.logs = LogReader(config.log_dir, config.max_response_bytes)
        self.bridge = BridgeClient(config.bridge_url)
        self.firetuner = FireTunerClient() if config.backend == "firetuner" else None
        self.game = game_controller or Civ5LifecycleController(
            config.civ5_install_dir,
            on_start=self._request_firetuner_reconnect,
            on_exit_confirm=self._confirm_exit_with_firetuner,
        )

    def _confirm_exit_with_firetuner(self) -> bool:
        client = self.firetuner
        if client is None:
            return False
        snapshot = client.health()
        if not snapshot.get("connected") or not snapshot.get("session_ready"):
            return False

        state_ids = sorted(
            {
                state.get("id")
                for state in snapshot.get("states", [])
                if isinstance(state, dict)
                and state.get("name") in EXIT_CONFIRM_STATE_NAMES
                and isinstance(state.get("id"), int)
                and not isinstance(state.get("id"), bool)
            }
        )
        for state_id in state_ids:
            try:
                confirmed = client.execute(
                    EXIT_CONFIRMATION_SCRIPT,
                    timeout=EXIT_CONFIRM_TIMEOUT_SECONDS,
                    state_id=state_id,
                )
            except FireTunerClientError:
                # The state can disappear during shutdown. The lifecycle
                # controller will continue waiting, then use its verified
                # process fallback if the game remains alive.
                return False
            if confirmed is True:
                return True
        return False

    def _request_firetuner_reconnect(self) -> None:
        if self.firetuner is not None:
            request = getattr(self.firetuner, "request_reconnect", None)
            if callable(request):
                request()

    def health(self) -> dict:
        try:
            log_dir_exists = self.config.log_dir.is_dir()
        except OSError:
            log_dir_exists = False
        response = {
            "relay": "ok",
            "backend": self.config.backend,
            # Keep the original field available during the transition even
            # when FireTuner is selected for Lua execution.
            "bridge": self.bridge.health(),
            "log_directory": {"exists": log_dir_exists},
            "logs": self.logs.log_presence(),
        }
        if self.config.backend == "firetuner" and self.firetuner is not None:
            response["firetuner"] = self.firetuner.health()
        return response

    def game_status(self) -> dict:
        firetuner_snapshot = self.firetuner.health() if self.firetuner is not None else {}
        return self.game.status(firetuner_snapshot)

    def close(self) -> None:
        if self.firetuner is not None:
            self.firetuner.close()

class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Keep bridge traffic on the explicitly configured endpoint."""

    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


class RelayRequestHandler(BaseHTTPRequestHandler):
    server_version = "VPTestRelay/1.0"
    protocol_version = "HTTP/1.1"

    @property
    def app(self) -> RelayApplication:
        return self.server.app  # type: ignore[attr-defined]

    def do_GET(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path == "/game/status":
            if not self._authorized(require_token=True):
                return
            if parsed.query:
                self._send_error(400, "INVALID_QUERY", "GET /game/status does not accept query parameters")
                return
            self._send_json(200, self.app.game_status())
            return
        if not self._authorized():
            return
        if parsed.path == "/health":
            self._send_json(200, self.app.health())
            return
        if parsed.path == "/firetuner/states":
            self._get_firetuner_states(parsed)
            return
        if parsed.path.startswith("/logs/"):
            self._get_log(parsed)
            return
        self._send_error(404, "NOT_FOUND", "The requested relay endpoint does not exist")

    def do_POST(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        lifecycle_actions = {
            "/game/start": self.app.game.start,
            "/game/stop": self.app.game.stop,
            "/game/restart": self.app.game.restart,
        }
        if parsed.path in lifecycle_actions:
            if not self._authorized(require_token=True):
                return
            if parsed.query:
                self._send_error(400, "INVALID_QUERY", "Game lifecycle endpoints do not accept query parameters")
                return
            if not self._require_empty_body():
                return
            try:
                self._send_json(200, lifecycle_actions[parsed.path]())
            except GameControlError as exc:
                self._send_json(
                    exc.http_status,
                    {"success": False, "error": {"code": exc.code, "message": str(exc)}},
                )
            return

        if not self._authorized():
            return
        if parsed.path != "/lua":
            self._send_error(404, "NOT_FOUND", "The requested relay endpoint does not exist")
            return

        try:
            request_body = self._read_request_body()
            request_json = json.loads(request_body.decode("utf-8"))
        except ValueError:
            self._send_error(400, "INVALID_JSON", "Request body must be valid UTF-8 JSON")
            return
        except OverflowError:
            self._send_error(413, "REQUEST_TOO_LARGE", "Lua request exceeds the relay limit")
            return
        except OSError:
            self._send_error(400, "INVALID_REQUEST", "Could not read the request body")
            return

        if not isinstance(request_json, dict) or not isinstance(request_json.get("script"), str):
            self._send_error(400, "INVALID_SCRIPT", "Request JSON must contain a string 'script'")
            return

        has_state = "state" in request_json
        has_state_id = "state_id" in request_json
        if has_state and has_state_id:
            self._send_error(400, "INVALID_STATE_SELECTOR", "Specify either 'state' or 'state_id', not both")
            return

        state: Optional[str] = None
        state_id: Optional[int] = None
        if has_state:
            raw_state = request_json["state"]
            if not isinstance(raw_state, str) or not raw_state or len(raw_state) > 256:
                self._send_error(
                    400,
                    "INVALID_STATE_SELECTOR",
                    "state must be a non-empty exact name of at most 256 characters",
                )
                return
            state = raw_state
        elif has_state_id:
            raw_state_id = request_json["state_id"]
            if (
                isinstance(raw_state_id, bool)
                or not isinstance(raw_state_id, int)
                or raw_state_id < 0
                or raw_state_id > 2147483647
            ):
                self._send_error(
                    400,
                    "INVALID_STATE_SELECTOR",
                    "state_id must be a non-negative 32-bit integer",
                )
                return
            state_id = raw_state_id

        if self.app.config.backend == "bridge":
            if has_state or has_state_id:
                self._send_error(
                    400,
                    "STATE_SELECTOR_UNSUPPORTED",
                    "state and state_id selectors are available only with the FireTuner backend",
                )
                return
            try:
                status, body, content_type = self.app.bridge.execute(request_json["script"])
            except ConnectionError as exc:
                self._send_error(502, "BRIDGE_UNREACHABLE", str(exc))
                return
            except OverflowError as exc:
                self._send_error(502, "BRIDGE_RESPONSE_TOO_LARGE", str(exc))
                return
            self._send_bytes(status, body, content_type)
            return

        assert self.app.firetuner is not None
        try:
            result = self.app.firetuner.execute(
                request_json["script"], state=state, state_id=state_id
            )
        except FireTunerClientError as exc:
            self._send_json(
                exc.http_status,
                {"success": False, "error": {"code": exc.code, "message": str(exc)}},
            )
            return
        self._send_json(200, {"success": True, "result": result})

    def _get_firetuner_states(self, parsed: urllib.parse.SplitResult) -> None:
        if parsed.query:
            self._send_error(400, "INVALID_QUERY", "GET /firetuner/states does not accept query parameters")
            return
        if self.app.firetuner is None:
            self._send_error(
                503,
                "FIRETUNER_DISABLED",
                "The relay is configured to use the bridge backend",
            )
            return

        snapshot = self.app.firetuner.health()
        self._send_json(
            200,
            {
                "backend": "firetuner",
                "connected": bool(snapshot.get("connected", False)),
                "session_ready": bool(snapshot.get("session_ready", snapshot.get("connected", False))),
                "states": snapshot.get("states", []),
                "default_state": {
                    "name": snapshot.get("default_state_name", "InGame"),
                    "available": bool(snapshot.get("default_state_available", False)),
                    "count": int(snapshot.get("default_state_count", 0)),
                    "ambiguous": bool(snapshot.get("default_state_ambiguous", False)),
                    "state_id": snapshot.get("default_state_id"),
                },
                "last_error": snapshot.get("last_error"),
            },
        )

    def do_PUT(self) -> None:
        self._method_not_allowed()

    def do_DELETE(self) -> None:
        self._method_not_allowed()

    def do_PATCH(self) -> None:
        self._method_not_allowed()

    def do_OPTIONS(self) -> None:
        self._method_not_allowed()

    def do_HEAD(self) -> None:
        if not self._authorized():
            return
        body = _json_bytes(
            {"error": {"code": "METHOD_NOT_ALLOWED", "message": "HEAD is not supported"}}
        )
        self.send_response(405)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()

    def _authorized(self, require_token: bool = False) -> bool:
        token = self.app.config.token
        if token is None:
            if require_token:
                self._send_error(
                    503,
                    "AUTHENTICATION_NOT_CONFIGURED",
                    "Bearer authentication must be configured before using game lifecycle endpoints",
                )
                return False
            return True
        expected = "Bearer " + token
        supplied = self.headers.get("Authorization", "")
        if hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8")):
            return True
        self.close_connection = True
        self._send_json(
            401,
            {"error": {"code": "UNAUTHORIZED", "message": "A valid bearer token is required"}},
            headers={"WWW-Authenticate": "Bearer"},
        )
        return False

    def _require_empty_body(self) -> bool:
        if self.headers.get("Transfer-Encoding") is not None:
            self.close_connection = True
            self._send_error(400, "UNEXPECTED_BODY", "Game lifecycle requests must not contain a body")
            return False
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            return True
        if not raw_length.isascii() or not raw_length.isdigit():
            self.close_connection = True
            self._send_error(400, "INVALID_CONTENT_LENGTH", "Content-Length must be zero")
            return False
        if len(raw_length) > 10 or int(raw_length) != 0:
            self.close_connection = True
            self._send_error(400, "UNEXPECTED_BODY", "Game lifecycle requests must not contain a body")
            return False
        return True

    def _get_log(self, parsed: urllib.parse.SplitResult) -> None:
        name = urllib.parse.unquote(parsed.path[len("/logs/") :])
        if not name or "/" in name:
            self._send_error(404, "UNKNOWN_LOG", "That log name is not available")
            return

        try:
            query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True, strict_parsing=True)
        except ValueError:
            self._send_error(400, "INVALID_QUERY", "The log query string is invalid")
            return
        if set(query) - {"cursor"} or len(query.get("cursor", [])) > 1:
            self._send_error(400, "INVALID_QUERY", "Only one 'cursor' parameter is supported")
            return

        cursor: Optional[int] = None
        if "cursor" in query:
            raw_cursor = query["cursor"][0]
            if not raw_cursor.isascii() or not raw_cursor.isdigit():
                self._send_error(400, "INVALID_CURSOR", "cursor must be a non-negative byte offset")
                return
            try:
                cursor = int(raw_cursor)
            except ValueError:
                self._send_error(400, "INVALID_CURSOR", "cursor is outside the supported range")
                return

        try:
            _, encoded = self.app.logs.read(name, cursor)
        except LogReadError as exc:
            self._send_error(exc.status, exc.code, str(exc))
            return
        self._send_bytes(200, encoded, "application/json; charset=utf-8")

    def _read_request_body(self) -> bytes:
        raw_length = self.headers.get("Content-Length")
        if raw_length is None or not raw_length.isascii() or not raw_length.isdigit():
            raise ValueError("missing or invalid Content-Length")
        if len(raw_length) > 10:
            raise OverflowError("request too large")
        length = int(raw_length)
        if length > MAX_LUA_REQUEST_BYTES:
            raise OverflowError("request too large")
        body = self.rfile.read(length)
        if len(body) != length:
            raise OSError("incomplete request body")
        return body

    def _method_not_allowed(self) -> None:
        if not self._authorized():
            return
        self._send_error(405, "METHOD_NOT_ALLOWED", "This relay endpoint is read-only except for POST /lua")

    def _send_error(self, status: int, code: str, message: str) -> None:
        self._send_json(status, {"error": {"code": code, "message": message}})

    def _send_json(self, status: int, value: object, headers: Optional[dict] = None) -> None:
        self._send_bytes(status, _json_bytes(value), "application/json; charset=utf-8", headers)

    def _send_bytes(
        self,
        status: int,
        body: bytes,
        content_type: str,
        headers: Optional[dict] = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if headers:
            for name, value in headers.items():
                self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format_string: str, *args: object) -> None:
        # Keep request diagnostics on the Windows console; never log request bodies.
        sys.stderr.write("vp-test-relay: %s\n" % (format_string % args))


class RelayHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: Tuple[str, int], app: RelayApplication) -> None:
        address_family = socket.AF_INET6 if ipaddress.ip_address(address[0]).version == 6 else socket.AF_INET
        self.address_family = address_family
        super().__init__(address, RelayRequestHandler)
        self.app = app

    def server_close(self) -> None:
        try:
            super().server_close()
        finally:
            self.app.close()


def create_server(config: RelayConfig, game_controller=None) -> RelayHTTPServer:
    app = RelayApplication(config, game_controller=game_controller)
    try:
        return RelayHTTPServer((config.bind, config.port), app)
    except Exception:
        app.close()
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()

    try:
        config = RelayConfig.from_env()
        if config.bind_discovery_fallback:
            print(
                "vp-test-relay: WSL adapter address was not found; binding to loopback only. "
                "Set VP_RELAY_BIND or the local config bind value to override.",
                file=sys.stderr,
                flush=True,
            )
        server = create_server(config)
    except (ConfigurationError, OSError) as exc:
        print("vp-test-relay: configuration/startup error: %s" % exc, file=sys.stderr)
        return 2

    auth_state = "bearer token required" if config.token else "authentication disabled for loopback-only bind"
    print(
        "vp-test-relay listening on %s:%s (%s); backend=%s; logs=%s"
        % (config.bind, server.server_address[1], auth_state, config.backend, config.log_dir),
        flush=True,
    )
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print("\nvp-test-relay: shutting down", flush=True)
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
