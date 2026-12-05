"""Persistent, single-reader client for stock Windows Civ V FireTuner."""

from __future__ import annotations

import json
import queue
import socket
import struct
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple


FIRETUNER_ADDRESS = ("127.0.0.1", 4318)
FRAME_HEADER = struct.Struct("<Ii")  # uint32 payload size, int32 message tag
TAG_COMMAND = 3
TAG_HANDSHAKE = 4
TAG_OUTPUT = -1
MAX_FRAME_BYTES = 16 * 1024 * 1024
MAX_QUERY_RESULT_BYTES = 8 * 1024 * 1024
MAX_LUA_SOURCE_BYTES = 2048
MAX_ERROR_CHARS = 2048
JSON_SENTINEL = "@@HJ@@"
JSON_CHUNK_SIZE = 3500
CONNECT_TIMEOUT_SECONDS = 1.0
HANDSHAKE_TIMEOUT_SECONDS = 3.0
LSQ_QUIET_SECONDS = 0.25
DEFAULT_COMMAND_TIMEOUT_SECONDS = 300.0
RECONNECT_COOLDOWN_SECONDS = 5.0
IDLE_READ_SECONDS = 0.05
MAX_QUEUED_COMMANDS = 32
DEFAULT_STATE_NAME = "InGame"


class FireTunerClientError(RuntimeError):
    code = "FIRETUNER_ERROR"
    http_status = 503


class FireTunerUnavailable(FireTunerClientError):
    code = "FIRETUNER_UNAVAILABLE"


class FireTunerNotReady(FireTunerClientError):
    code = "FIRETUNER_NOT_READY"


class FireTunerStateNotFound(FireTunerClientError):
    code = "FIRETUNER_STATE_NOT_FOUND"
    http_status = 404


class FireTunerAmbiguousState(FireTunerClientError):
    code = "FIRETUNER_AMBIGUOUS_STATE"
    http_status = 409


class FireTunerInvalidStateSelector(FireTunerClientError):
    code = "INVALID_STATE_SELECTOR"
    http_status = 400


class FireTunerStateUnavailable(FireTunerClientError):
    code = "FIRETUNER_STATE_UNAVAILABLE"


class FireTunerBusy(FireTunerClientError):
    code = "FIRETUNER_BUSY"


class FireTunerTimeout(FireTunerClientError):
    code = "FIRETUNER_TIMEOUT"
    http_status = 504


class FireTunerProtocolError(FireTunerClientError):
    code = "FIRETUNER_PROTOCOL_ERROR"
    http_status = 502


class FireTunerCommandTooLarge(FireTunerClientError):
    code = "LUA_SCRIPT_TOO_LARGE"
    http_status = 413


class FireTunerLuaError(FireTunerClientError):
    """A native tag-3 ERR response; the TCP session remains usable."""

    code = "LUA_EXECUTION_ERROR"
    http_status = 200


@dataclass
class _Command:
    script: str
    deadline: float
    state: Optional[str] = None
    state_id: Optional[int] = None
    completed: threading.Event = field(default_factory=threading.Event)
    result: Any = None
    error: Optional[FireTunerClientError] = None


class FireTunerClient:
    """Own one persistent FireTuner session and one socket-reading worker.

    The worker owns all socket reads and writes. HTTP threads submit commands
    through a bounded FIFO queue, so FireTuner's request-less tag-3 replies can
    never be consumed by the wrong HTTP request. Commands resolve an exact
    state name or ID against the latest worker-owned state list. The legacy
    default is the exact name ``InGame``; duplicate names require an ID.
    """

    _JSON_HELPER = r'''
if not __hjson then
function __hjson(v, depth)
  depth = depth or 0
  local t = type(v)
  if t == "nil" then return "null"
  elseif t == "boolean" then return v and "true" or "false"
  elseif t == "number" then
    if v ~= v or v == math.huge or v == -math.huge then return "null" end
    if v == math.floor(v) then return string.format("%d", v) end
    return string.format("%.6g", v)
  elseif t == "string" then
    return '"' .. v:gsub('[%c"\\]', function(c)
      if c == '"' then return '\\"' elseif c == '\\' then return '\\\\'
      elseif c == '\n' then return '\\n' elseif c == '\r' then return '\\r' elseif c == '\t' then return '\\t'
      else return string.format('\\u%04x', c:byte()) end end) .. '"'
  elseif t == "table" then
    if depth > 12 then return '"<deep>"' end
    local n = #v
    local isarr = n > 0 or next(v) == nil
    if isarr then
      local parts = {}
      for i = 1, n do parts[i] = __hjson(v[i], depth + 1) end
      return "[" .. table.concat(parts, ",") .. "]"
    end
    local parts = {}
    for k, val in pairs(v) do
      parts[#parts + 1] = '"' .. tostring(k) .. '":' .. __hjson(val, depth + 1)
    end
    return "{" .. table.concat(parts, ",") .. "}"
  else return '"<' .. t .. '>"' end
end
end
'''

    def __init__(
        self,
        connector: Optional[Callable[..., socket.socket]] = None,
        connect_timeout: float = CONNECT_TIMEOUT_SECONDS,
        handshake_timeout: float = HANDSHAKE_TIMEOUT_SECONDS,
        command_timeout: float = DEFAULT_COMMAND_TIMEOUT_SECONDS,
        reconnect_cooldown: float = RECONNECT_COOLDOWN_SECONDS,
        lsq_quiet_seconds: float = LSQ_QUIET_SECONDS,
        start: bool = True,
    ) -> None:
        self._connector = connector or socket.create_connection
        self._connect_timeout = connect_timeout
        self._handshake_timeout = handshake_timeout
        self._command_timeout = command_timeout
        self._reconnect_cooldown = reconnect_cooldown
        self._lsq_quiet_seconds = lsq_quiet_seconds
        self._socket: Optional[socket.socket] = None
        self._receive_buffer = bytearray()
        self._commands: "queue.Queue[Optional[_Command]]" = queue.Queue(MAX_QUEUED_COMMANDS)
        self._stop = threading.Event()
        self._reconnect_wakeup = threading.Event()
        self._startup_complete = threading.Event()
        self._state_lock = threading.Lock()
        self._snapshot = {
            "connected": False,
            "session_ready": False,
            "ready": False,
            "default_state_name": DEFAULT_STATE_NAME,
            "default_state_available": False,
            "default_state_count": 0,
            "default_state_ambiguous": False,
            "default_state_id": None,
            "state_id": None,
            "state_name": None,
            "states": [],
            "app": None,
            "closing": False,
            "last_error": None,
            "last_event": None,
            "unsolicited_frames": 0,
        }
        self._states: Dict[int, str] = {}
        self._helper_states = set()
        self._active_state_id: Optional[int] = None
        self._active_state_name: Optional[str] = None
        self._active_state_lost = False
        self._last_connect_attempt = 0.0
        self._thread = threading.Thread(
            target=self._worker, name="vp-firetuner-client", daemon=True
        )
        if start:
            self._thread.start()

    def wait_for_startup(self, timeout: float = 8.0) -> bool:
        """Wait for the first connection/APP/LSQ attempt to finish."""
        return self._startup_complete.wait(timeout)

    def health(self) -> dict:
        with self._state_lock:
            return {
                **self._snapshot,
                "states": [dict(item) for item in self._snapshot["states"]],
            }

    def execute(
        self,
        script: str,
        timeout: Optional[float] = None,
        state: Optional[str] = None,
        state_id: Optional[int] = None,
    ) -> Any:
        if state is not None and state_id is not None:
            raise FireTunerInvalidStateSelector("Specify either state or state_id, not both")
        if state is not None and (not isinstance(state, str) or not state or len(state) > 256):
            raise FireTunerInvalidStateSelector("state must be a non-empty exact name of at most 256 characters")
        if state_id is not None and (
            isinstance(state_id, bool)
            or not isinstance(state_id, int)
            or state_id < 0
            or state_id > 2147483647
        ):
            raise FireTunerInvalidStateSelector("state_id must be a non-negative 32-bit integer")
        command_timeout = self._command_timeout if timeout is None else timeout
        if self._stop.is_set():
            raise FireTunerUnavailable("FireTuner client is shutting down")
        command = _Command(script, time.monotonic() + command_timeout, state, state_id)
        try:
            self._commands.put_nowait(command)
        except queue.Full as exc:
            raise FireTunerBusy("FireTuner command queue is full") from exc

        if not command.completed.wait(command_timeout + 2.0):
            raise FireTunerTimeout("Timed out waiting for the serialized FireTuner command")
        if command.error is not None:
            raise command.error
        return command.result

    def close(self) -> None:
        if self._stop.is_set():
            return
        self._stop.set()
        self._reconnect_wakeup.set()
        try:
            self._commands.put_nowait(None)
        except queue.Full:
            pass
        # Wake a worker in a command read without allowing another thread to recv.
        if self._socket is not None:
            try:
                self._socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        if self._thread.is_alive():
            self._thread.join(timeout=2.5)

    def request_reconnect(self) -> None:
        """Wake the socket owner after a local Civ V start/restart request.

        A disconnected worker also retries at the existing cooldown. This
        method never opens or reads a socket from the HTTP handler thread.
        """
        self._reconnect_wakeup.set()

    def _worker(self) -> None:
        try:
            try:
                self._connect_session()
            except (FireTunerClientError, OSError):
                pass
        finally:
            self._startup_complete.set()

        while not self._stop.is_set():
            try:
                command = self._commands.get(timeout=IDLE_READ_SECONDS)
            except queue.Empty:
                command = None

            if command is None:
                if self._stop.is_set():
                    break
                if self._socket is None:
                    self._reconnect_if_due()
                    self._reconnect_wakeup.wait(IDLE_READ_SECONDS)
                    self._reconnect_wakeup.clear()
                else:
                    self._read_ambient_once()
                continue

            if time.monotonic() >= command.deadline:
                command.error = FireTunerTimeout("Command expired while waiting in the FireTuner queue")
                command.completed.set()
                continue

            try:
                self._drain_ready_frames()
                if self._socket is None:
                    self._reconnect_for_request()
                command.result = self._execute_query(command)
            except FireTunerClientError as exc:
                if isinstance(exc, FireTunerProtocolError):
                    self._drop_connection(str(exc))
                command.error = exc
            except OSError as exc:
                self._drop_connection(str(exc))
                command.error = FireTunerUnavailable("FireTuner connection failed: %s" % _bounded(str(exc)))
            except Exception as exc:  # prevent a malformed reply from killing the owner thread
                self._drop_connection("unexpected FireTuner client failure")
                command.error = FireTunerProtocolError(
                    "FireTuner client failed safely: %s" % _bounded(str(exc))
                )
            finally:
                command.completed.set()

        self._drop_connection("relay client stopped", clear_error=False)
        self._startup_complete.set()
        while True:
            try:
                pending = self._commands.get_nowait()
            except queue.Empty:
                break
            if pending is not None:
                pending.error = FireTunerUnavailable("FireTuner client is shutting down")
                pending.completed.set()

    def _reconnect_if_due(self) -> None:
        if self._stop.is_set() or self._socket is not None:
            return
        if time.monotonic() - self._last_connect_attempt < self._reconnect_cooldown:
            return
        try:
            self._connect_session()
        except FireTunerClientError:
            # The same worker owns retries; a failed attempt is rate-limited
            # by _last_connect_attempt and cannot create parallel sockets.
            pass

    def _reconnect_for_request(self) -> None:
        if time.monotonic() - self._last_connect_attempt < self._reconnect_cooldown:
            raise FireTunerUnavailable(
                "FireTuner is disconnected; a reconnect attempt is rate-limited"
            )
        self._connect_session()

    def _connect_session(self) -> None:
        self._last_connect_attempt = time.monotonic()
        self._receive_buffer.clear()
        try:
            sock = self._connector(FIRETUNER_ADDRESS, timeout=self._connect_timeout)
        except (OSError, TimeoutError) as exc:
            self._set_disconnected("FireTuner is unavailable: %s" % _bounded(str(exc)))
            raise FireTunerUnavailable("Could not connect to 127.0.0.1:4318") from exc

        self._socket = sock
        try:
            sock.settimeout(IDLE_READ_SECONDS)
            self._states = {}
            self._helper_states.clear()
            self._apply_state_list({})
            self._set_connected()
            self._send_frame(TAG_HANDSHAKE, "APP:")
            app_payload = self._wait_handshake_frame(self._handshake_timeout)
            app = app_payload.rstrip("\x00").replace("\x00", " | ")

            self._send_frame(TAG_HANDSHAKE, "LSQ:")
            state_payloads = self._collect_lsq(self._handshake_timeout)
            states = _parse_state_frames(state_payloads)
            self._apply_state_list(states, app=app)
            self._set_session_ready()
        except FireTunerClientError:
            self._drop_connection("FireTuner handshake failed")
            raise
        except OSError as exc:
            self._drop_connection(str(exc))
            raise FireTunerUnavailable("FireTuner disconnected during APP/LSQ handshake") from exc
        except Exception as exc:
            self._drop_connection("FireTuner handshake failed")
            raise FireTunerProtocolError("FireTuner handshake failed: %s" % _bounded(str(exc))) from exc

    def _wait_handshake_frame(self, timeout: float) -> str:
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise FireTunerUnavailable("FireTuner did not answer APP:/LSQ: in time")
            frame = self._read_frame(remaining)
            if frame is None:
                raise FireTunerUnavailable("FireTuner did not answer APP:/LSQ: in time")
            tag, payload = frame
            if tag == TAG_HANDSHAKE:
                return payload
            self._dispatch_ambient(frame)

    def _collect_lsq(self, timeout: float) -> List[str]:
        first = self._wait_handshake_frame(timeout)
        payloads = [first]
        overall_deadline = time.monotonic() + timeout
        quiet_deadline = time.monotonic() + self._lsq_quiet_seconds
        while True:
            now = time.monotonic()
            remaining = min(overall_deadline - now, quiet_deadline - now)
            if remaining <= 0:
                return payloads
            frame = self._read_frame(remaining)
            if frame is None:
                return payloads
            tag, payload = frame
            if tag == TAG_HANDSHAKE:
                payloads.append(payload)
                quiet_deadline = time.monotonic() + self._lsq_quiet_seconds
            else:
                self._dispatch_ambient(frame)

    def _execute_query(self, command: _Command) -> Any:
        if self._socket is None:
            raise FireTunerUnavailable("FireTuner is disconnected")
        state_id, state_name = self._resolve_state(command.state, command.state_id)

        if state_id not in self._helper_states:
            self._run_lua_command(state_id, state_name, self._JSON_HELPER, command.deadline)
            self._helper_states.add(state_id)

        for attempt in range(2):
            source = _wrap_query(command.script)
            try:
                chunks = self._run_lua_command(
                    state_id, state_name, source, command.deadline, collect_json=True
                )
            except FireTunerLuaError as exc:
                if attempt == 0 and "__hjson" in str(exc):
                    self._helper_states.discard(state_id)
                    self._run_lua_command(state_id, state_name, self._JSON_HELPER, command.deadline)
                    self._helper_states.add(state_id)
                    continue
                raise
            if chunks is None:
                raise FireTunerProtocolError("FireTuner completed the query without JSON output")
            serialized = "".join(chunks)
            if len(serialized.encode("utf-8")) > MAX_QUERY_RESULT_BYTES:
                raise FireTunerProtocolError("FireTuner structured result exceeded the relay limit")
            try:
                return json.loads(serialized)
            except (TypeError, ValueError) as exc:
                if attempt == 0 and "__hjson" in str(exc):
                    self._helper_states.discard(state_id)
                    self._run_lua_command(
                        state_id, state_name, self._JSON_HELPER, command.deadline
                    )
                    self._helper_states.add(state_id)
                    continue
                raise FireTunerProtocolError("FireTuner returned invalid structured JSON") from exc
        raise FireTunerProtocolError("FireTuner could not restore its JSON helper")

    def _run_lua_command(
        self,
        state_id: int,
        state_name: str,
        source: str,
        command_deadline: float,
        collect_json: bool = False,
    ) -> Optional[List[str]]:
        if self._socket is not None:
            self._drain_ready_frames()
        if self._socket is None:
            raise FireTunerUnavailable("FireTuner is disconnected")
        if len(source.encode("utf-8")) > MAX_LUA_SOURCE_BYTES:
            raise FireTunerCommandTooLarge(
                "FireTuner Lua command exceeds the %d-byte source limit" % MAX_LUA_SOURCE_BYTES
            )
        if self._states.get(state_id) != state_name:
            raise FireTunerStateUnavailable(
                "Lua state %r (ID %d) disappeared or changed before command dispatch"
                % (state_name, state_id)
            )

        self._active_state_id = state_id
        self._active_state_name = state_name
        self._active_state_lost = False
        chunks: List[str] = []
        chunk_bytes = 0
        try:
            self._send_frame(TAG_COMMAND, "CMD:%d:%s" % (state_id, source))
            deadline = min(command_deadline, time.monotonic() + self._command_timeout)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    self._drop_connection("FireTuner command timed out")
                    raise FireTunerTimeout("Timed out waiting for FireTuner command completion")
                try:
                    frame = self._read_frame(remaining)
                except OSError as exc:
                    self._drop_connection(str(exc))
                    raise FireTunerUnavailable("FireTuner socket closed during Lua execution") from exc
                if frame is None:
                    self._drop_connection("FireTuner command timed out")
                    raise FireTunerTimeout("Timed out waiting for FireTuner command completion")

                tag, payload = frame
                if tag == TAG_OUTPUT:
                    if payload.startswith("L\x00"):
                        self._apply_state_list(_parse_state_payload(payload[2:]))
                        continue
                    text = _ordinary_output(payload)
                    if text is not None:
                        if _is_closing_message(text):
                            self._set_closing()
                        else:
                            line = _strip_context_prefix(text, state_id, self._states)
                            if collect_json and line.startswith(JSON_SENTINEL):
                                chunk = line[len(JSON_SENTINEL):]
                                chunk_bytes += len(chunk.encode("utf-8"))
                                if chunk_bytes > MAX_QUERY_RESULT_BYTES:
                                    self._drop_connection("structured result exceeded limit")
                                    raise FireTunerProtocolError(
                                        "FireTuner structured result exceeded the relay limit"
                                    )
                                chunks.append(chunk)
                            else:
                                self._record_event(text)
                    continue

                if tag == TAG_COMMAND:
                    if payload.startswith("ERR:"):
                        raise FireTunerLuaError(_bounded(payload, MAX_ERROR_CHARS))
                    if self._active_state_lost:
                        raise FireTunerStateUnavailable(
                            "Lua state %r (ID %d) disappeared while the command was running"
                            % (state_name, state_id)
                        )
                    if self._is_closing():
                        raise FireTunerStateUnavailable("Civ V is shutting down")
                    return chunks if collect_json else []

                self._dispatch_ambient(frame)
        finally:
            self._active_state_id = None
            self._active_state_name = None
            self._active_state_lost = False

    def _read_ambient_once(self) -> None:
        if self._socket is None:
            return
        try:
            frame = self._read_frame(IDLE_READ_SECONDS)
        except (OSError, FireTunerProtocolError) as exc:
            self._drop_connection(str(exc))
            return
        if frame is not None:
            self._dispatch_ambient(frame)

    def _drain_ready_frames(self) -> None:
        """Apply already-arrived async state/ambient frames before choosing a Lua state."""
        if self._socket is None:
            return
        deadline = time.monotonic() + 0.2
        for _ in range(256):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            try:
                frame = self._read_frame(min(0.01, remaining))
            except (OSError, FireTunerProtocolError) as exc:
                self._drop_connection(str(exc))
                return
            if frame is None:
                return
            self._dispatch_ambient(frame)

    def _dispatch_ambient(self, frame: Tuple[int, str]) -> None:
        tag, payload = frame
        if tag == TAG_OUTPUT and payload.startswith("L\x00"):
            self._apply_state_list(_parse_state_payload(payload[2:]))
            return
        if tag == TAG_OUTPUT:
            text = _ordinary_output(payload)
            if text is not None:
                if _is_closing_message(text):
                    self._set_closing()
                else:
                    self._record_event(text)
            return
        if tag == TAG_HANDSHAKE:
            # A late LSQ response is useful state information while the client
            # is otherwise idle; APP chatter is retained only as a diagnostic.
            if payload.startswith("L\x00"):
                self._apply_state_list(_parse_state_payload(payload[2:]))
            else:
                self._record_event("unexpected tag-4 frame")
            return
        self._record_event("unexpected tag %d frame" % tag)

    def _read_frame(self, timeout: float) -> Optional[Tuple[int, str]]:
        deadline = time.monotonic() + timeout
        while True:
            if len(self._receive_buffer) >= FRAME_HEADER.size:
                length, tag = FRAME_HEADER.unpack_from(self._receive_buffer)
                if length > MAX_FRAME_BYTES:
                    raise FireTunerProtocolError("FireTuner frame exceeded the size limit")
                end = FRAME_HEADER.size + length
                if len(self._receive_buffer) >= end:
                    payload = bytes(self._receive_buffer[FRAME_HEADER.size:end])
                    del self._receive_buffer[:end]
                    if payload.endswith(b"\x00"):
                        payload = payload[:-1]
                    return tag, payload.decode("utf-8", "replace")

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            if self._stop.is_set():
                return None
            sock = self._socket
            if sock is None:
                raise FireTunerUnavailable("FireTuner socket is not connected")
            sock.settimeout(min(remaining, IDLE_READ_SECONDS))
            try:
                block = sock.recv(65536)
            except socket.timeout:
                continue
            if not block:
                raise ConnectionError("FireTuner closed the TCP connection")
            self._receive_buffer.extend(block)

    def _send_frame(self, tag: int, payload: str) -> None:
        sock = self._socket
        if sock is None:
            raise FireTunerUnavailable("FireTuner socket is not connected")
        body = payload.encode("utf-8") + b"\x00"
        sock.sendall(FRAME_HEADER.pack(len(body), tag) + body)

    def _apply_state_list(self, states: Dict[int, str], app: Optional[str] = None) -> None:
        previous_states = dict(self._states)
        self._states = dict(states)
        self._helper_states.intersection_update(self._states)
        for state_id in self._helper_states.copy():
            if previous_states.get(state_id) != self._states.get(state_id):
                self._helper_states.discard(state_id)
        candidates = sorted(
            (state_id, name)
            for state_id, name in self._states.items()
            if name == DEFAULT_STATE_NAME
        )
        default_state = candidates[0] if len(candidates) == 1 else None
        if self._active_state_id is not None:
            if self._states.get(self._active_state_id) != self._active_state_name:
                self._active_state_lost = True
        if app is not None:
            with self._state_lock:
                self._snapshot["app"] = app
        with self._state_lock:
            self._snapshot["states"] = [
                {"id": state_id, "name": name} for state_id, name in sorted(self._states.items())
            ]
            self._snapshot["default_state_name"] = DEFAULT_STATE_NAME
            self._snapshot["default_state_available"] = bool(candidates)
            self._snapshot["default_state_count"] = len(candidates)
            self._snapshot["default_state_ambiguous"] = len(candidates) > 1
            self._snapshot["default_state_id"] = default_state[0] if default_state else None
            # Keep the old fields as aliases for the unique default context.
            self._snapshot["state_id"] = default_state[0] if default_state else None
            self._snapshot["state_name"] = default_state[1] if default_state else None
            self._snapshot["ready"] = bool(
                self._snapshot["session_ready"]
                and not self._snapshot["closing"]
                and default_state is not None
            )
        if previous_states.keys() - self._states.keys():
            self._record_event("Lua state list changed")

    def _set_connected(self) -> None:
        with self._state_lock:
            self._snapshot.update(
                connected=True,
                session_ready=False,
                ready=False,
                closing=False,
                app=None,
                last_error=None,
                last_event=None,
            )

    def _set_session_ready(self) -> None:
        with self._state_lock:
            self._snapshot["session_ready"] = bool(
                self._snapshot["connected"] and not self._snapshot["closing"]
            )
            self._snapshot["ready"] = bool(
                self._snapshot["session_ready"]
                and self._snapshot["default_state_count"] == 1
            )

    def _set_disconnected(self, error: str) -> None:
        self._states = {}
        self._helper_states.clear()
        with self._state_lock:
            self._snapshot.update(
                connected=False,
                session_ready=False,
                ready=False,
                default_state_name=DEFAULT_STATE_NAME,
                default_state_available=False,
                default_state_count=0,
                default_state_ambiguous=False,
                default_state_id=None,
                state_id=None,
                state_name=None,
                states=[],
                app=None,
                closing=False,
                last_error=_bounded(error),
            )

    def _drop_connection(self, error: str, clear_error: bool = True) -> None:
        sock, self._socket = self._socket, None
        self._receive_buffer.clear()
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        if clear_error:
            self._set_disconnected(error)
        else:
            self._set_disconnected("")
            with self._state_lock:
                self._snapshot["last_error"] = None

    def _resolve_state(
        self, state: Optional[str], state_id: Optional[int]
    ) -> Tuple[int, str]:
        if self._is_closing():
            raise FireTunerNotReady("Civ V is shutting down")

        if state_id is not None:
            name = self._states.get(state_id)
            if name is None:
                raise FireTunerStateNotFound(
                    "Lua state ID %d is not currently available" % state_id
                )
            return state_id, name

        requested_name = DEFAULT_STATE_NAME if state is None else state
        matches = sorted(
            (candidate_id, name)
            for candidate_id, name in self._states.items()
            if name == requested_name
        )
        if not matches:
            if state is None:
                raise FireTunerNotReady(
                    "No exact InGame Lua state is currently available"
                )
            raise FireTunerStateNotFound(
                "No Lua state is currently named %r" % requested_name
            )
        if len(matches) > 1:
            raise FireTunerAmbiguousState(
                "Multiple Lua states are named %r; specify state_id" % requested_name
            )
        return matches[0]

    def _is_closing(self) -> bool:
        with self._state_lock:
            return bool(self._snapshot["closing"])

    def _set_closing(self) -> None:
        with self._state_lock:
            self._snapshot["closing"] = True
            self._snapshot["session_ready"] = False
            self._snapshot["ready"] = False
        if self._active_state_id is not None:
            self._active_state_lost = True
        self._record_event("Closing")

    def _record_event(self, message: str) -> None:
        message = _bounded(message, 512)
        with self._state_lock:
            self._snapshot["last_event"] = message
            self._snapshot["unsolicited_frames"] += 1


def _parse_state_frames(payloads: List[str]) -> Dict[int, str]:
    combined = ""
    for payload in payloads:
        if combined and payload and not combined.endswith("\x00"):
            combined += "\x00"
        combined += payload
    if combined.startswith("L\x00"):
        combined = combined[2:]
    return _parse_state_payload(combined)


def _parse_state_payload(payload: str) -> Dict[int, str]:
    fields = payload.split("\x00")
    states: Dict[int, str] = {}
    for index in range(0, len(fields) - 1, 2):
        try:
            state_id = int(fields[index])
        except ValueError:
            continue
        name = fields[index + 1]
        if name:
            states[state_id] = name
    return states


def _ordinary_output(payload: str) -> Optional[str]:
    if payload.startswith("O\x00"):
        return payload[2:]
    if payload.startswith("L\x00"):
        return None
    return payload


def _is_closing_message(text: str) -> bool:
    stripped = text.strip()
    return stripped == "Closing" or stripped.endswith(": Closing")


def _strip_context_prefix(text: str, state_id: int, states: Dict[int, str]) -> str:
    name = states.get(state_id)
    prefix = name + ": " if name else None
    if prefix and text.startswith(prefix):
        return text[len(prefix):]
    return text


def _wrap_query(lua_body: str) -> str:
    chunk_loop = (
        "while __i <= __n do local __j = math.min(__i + %d - 1, __n); "
        "print('%s' .. __s:sub(__i, __j)); __i = __j + 1 end "
    ) % (JSON_CHUNK_SIZE, JSON_SENTINEL)
    return (
        "local __f = function() " + lua_body + " end; "
        "local __ok, __r = pcall(__f); "
        "if __ok then local __s = __hjson(__r); local __i = 1; local __n = #__s; "
        + chunk_loop
        + "else error(__r, 0) end"
    )


def _bounded(value: str, limit: int = MAX_ERROR_CHARS) -> str:
    value = str(value)
    return value if len(value) <= limit else value[: limit - 3] + "..."
