"""Fixed-scope Windows lifecycle control for the configured Civ V install."""

from __future__ import annotations

import ctypes
import logging
import ntpath
import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Protocol


STEAM_CIV5_URI = "steam://run/8930"
PROCESS_NAMES = frozenset(("civilizationv.exe", "civilizationv_dx11.exe"))
GRACEFUL_STOP_SECONDS = 25.0
EXIT_CONFIRM_PRE_CONFIRM_SECONDS = 2.0
EXIT_CONFIRM_POLL_INTERVAL_SECONDS = 0.15
FORCED_STOP_SECONDS = 5.0
START_PENDING_SECONDS = 90.0
MAX_ERROR_CHARS = 512


class GameControlError(RuntimeError):
    def __init__(self, code: str, message: str, http_status: int = 503) -> None:
        super().__init__(message)
        self.code = code
        self.http_status = http_status


@dataclass
class ProcessRef:
    """Internal process identity. PID/path/handle are never returned over HTTP."""

    pid: int
    image_path: str
    handle: object


class ProcessAdapter(Protocol):
    def find(self) -> List[ProcessRef]: ...
    def launch(self) -> None: ...
    def request_close(self, processes: Iterable[ProcessRef]) -> None: ...
    def wait(self, processes: Iterable[ProcessRef], timeout: float) -> bool: ...
    def terminate(self, processes: Iterable[ProcessRef]) -> None: ...
    def close(self, processes: Iterable[ProcessRef]) -> None: ...


class WindowsCiv5ProcessAdapter:
    """Find and stop only known Civ V executables below the configured install."""

    def __init__(self, install_dir: Optional[Path]) -> None:
        self.install_dir = Path(install_dir).resolve() if install_dir is not None else None

    def find(self) -> List[ProcessRef]:
        if os.name != "nt":
            raise GameControlError("WINDOWS_ONLY", "Civ V lifecycle control is available on Windows only")
        if self.install_dir is None:
            raise GameControlError("GAME_NOT_CONFIGURED", "The local Civ V installation is not configured")

        from ctypes import wintypes

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        kernel32.Process32FirstW.restype = wintypes.BOOL
        kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        kernel32.Process32NextW.restype = wintypes.BOOL
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD),
        ]
        kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        snapshot = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)
        invalid_handle = ctypes.c_void_p(-1).value
        if snapshot == invalid_handle:
            raise GameControlError("PROCESS_QUERY_FAILED", "Could not inspect the configured Civ V process")

        processes: List[ProcessRef] = []
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            if not kernel32.Process32FirstW(snapshot, ctypes.byref(entry)):
                return processes
            while True:
                if entry.szExeFile.lower() in PROCESS_NAMES:
                    process_handle = kernel32.OpenProcess(0x00100000 | 0x00001000, False, entry.th32ProcessID)
                    if process_handle:
                        image_path = _query_image_path(kernel32, process_handle)
                        if image_path and _is_configured_civ5_image(image_path, self.install_dir):
                            processes.append(ProcessRef(int(entry.th32ProcessID), image_path, process_handle))
                        else:
                            kernel32.CloseHandle(process_handle)
                if not kernel32.Process32NextW(snapshot, ctypes.byref(entry)):
                    break
        finally:
            kernel32.CloseHandle(snapshot)
        return processes

    def launch(self) -> None:
        if os.name != "nt":
            raise GameControlError("WINDOWS_ONLY", "Civ V lifecycle control is available on Windows only")
        if self.install_dir is None:
            raise GameControlError("GAME_NOT_CONFIGURED", "The local Civ V installation is not configured")
        # Fixed Steam App ID; no caller-controlled URI, executable, arguments, or shell.
        try:
            os.startfile(STEAM_CIV5_URI)  # type: ignore[attr-defined]
        except OSError as exc:
            raise GameControlError("GAME_LAUNCH_FAILED", "Steam could not launch Civilization V") from exc

    def request_close(self, processes: Iterable[ProcessRef]) -> None:
        if os.name != "nt":
            return
        from ctypes import wintypes

        pids = {process.pid for process in processes}
        if not pids:
            return
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        user32.SendMessageTimeoutW.argtypes = [
            wintypes.HWND,
            wintypes.UINT,
            wintypes.WPARAM,
            wintypes.LPARAM,
            wintypes.UINT,
            wintypes.UINT,
            ctypes.POINTER(ctypes.c_size_t),
        ]
        user32.SendMessageTimeoutW.restype = ctypes.c_size_t
        user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
        user32.EnumWindows.restype = wintypes.BOOL

        def visit_window(hwnd: int, _lparam: int) -> bool:
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in pids:
                result = ctypes.c_size_t()
                user32.SendMessageTimeoutW(hwnd, 0x0010, 0, 0, 0x0002, 2000, ctypes.byref(result))
            return True

        callback = callback_type(visit_window)
        user32.EnumWindows(callback, 0)

    def wait(self, processes: Iterable[ProcessRef], timeout: float) -> bool:
        if os.name != "nt":
            return True
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        from ctypes import wintypes
        kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        deadline = time.monotonic() + timeout
        process_list = list(processes)
        while True:
            if all(kernel32.WaitForSingleObject(process.handle, 0) == 0 for process in process_list):
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.1)

    def terminate(self, processes: Iterable[ProcessRef]) -> None:
        if os.name != "nt":
            return
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        from ctypes import wintypes
        kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        kernel32.TerminateProcess.restype = wintypes.BOOL
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD),
        ]
        kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        for process in processes:
            # Reopen with terminate rights only after the graceful wait, then
            # verify that the PID still refers to the same configured image.
            if kernel32.WaitForSingleObject(process.handle, 0) != 0:
                terminate_handle = kernel32.OpenProcess(
                    0x0001 | 0x00100000 | 0x00001000, False, process.pid
                )
                if not terminate_handle:
                    raise GameControlError(
                        "PROCESS_CONTROL_DENIED",
                        "Could not open the verified Civ V process for the bounded shutdown fallback",
                        500,
                    )
                try:
                    current_path = _query_image_path(kernel32, terminate_handle)
                    same_path = (
                        current_path is not None
                        and ntpath.normcase(ntpath.normpath(current_path))
                        == ntpath.normcase(ntpath.normpath(process.image_path))
                        and self.install_dir is not None
                        and _is_configured_civ5_image(current_path, self.install_dir)
                    )
                    if not same_path:
                        raise GameControlError(
                            "PROCESS_IDENTITY_CHANGED",
                            "The Civ V process identity changed before shutdown fallback",
                            409,
                        )
                    if not kernel32.TerminateProcess(terminate_handle, 1):
                        raise GameControlError(
                            "PROCESS_CONTROL_FAILED",
                            "Windows rejected the bounded Civ V shutdown fallback",
                            500,
                        )
                finally:
                    kernel32.CloseHandle(terminate_handle)

    def close(self, processes: Iterable[ProcessRef]) -> None:
        if os.name != "nt":
            return
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        from ctypes import wintypes
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        for process in processes:
            if process.handle:
                kernel32.CloseHandle(process.handle)


def _query_image_path(kernel32: object, process_handle: object) -> Optional[str]:
    from ctypes import wintypes

    buffer = ctypes.create_unicode_buffer(32768)
    length = wintypes.DWORD(len(buffer))
    if not kernel32.QueryFullProcessImageNameW(process_handle, 0, buffer, ctypes.byref(length)):
        return None
    return buffer.value


def _is_below(image_path: str, install_dir: Path) -> bool:
    root = ntpath.normcase(ntpath.normpath(str(install_dir)))
    image = ntpath.normcase(ntpath.normpath(image_path))
    try:
        return ntpath.commonpath((root, image)) == root and image != root
    except ValueError:
        return False


def _is_configured_civ5_image(image_path: str, install_dir: Path) -> bool:
    return (
        ntpath.basename(image_path).lower() in PROCESS_NAMES
        and _is_below(image_path, install_dir)
    )


class Civ5LifecycleController:
    """Serialize fixed Civ V start/stop/restart operations."""

    def __init__(
        self,
        install_dir: Optional[Path],
        adapter: Optional[ProcessAdapter] = None,
        on_start: Optional[Callable[[], None]] = None,
        on_exit_confirm: Optional[Callable[[], bool]] = None,
        exit_confirm_window_seconds: float = EXIT_CONFIRM_PRE_CONFIRM_SECONDS,
        exit_confirm_poll_interval_seconds: float = EXIT_CONFIRM_POLL_INTERVAL_SECONDS,
        graceful_timeout: float = GRACEFUL_STOP_SECONDS,
        forced_timeout: float = FORCED_STOP_SECONDS,
    ) -> None:
        self.install_dir = Path(install_dir).resolve() if install_dir is not None else None
        self._adapter = adapter or WindowsCiv5ProcessAdapter(self.install_dir)
        self._configured = self.install_dir is not None and (os.name == "nt" or adapter is not None)
        self._on_start = on_start
        self._on_exit_confirm = on_exit_confirm
        self._exit_confirm_window = exit_confirm_window_seconds
        self._exit_confirm_poll_interval = exit_confirm_poll_interval_seconds
        self._graceful_timeout = graceful_timeout
        self._forced_timeout = forced_timeout
        self._operation_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._operation = "idle"
        self._last_error: Optional[str] = None
        self._launch_requested_at: Optional[float] = None

    def status(self, firetuner: Optional[dict] = None) -> dict:
        running = False
        query_error: Optional[str] = None
        if self._configured:
            processes: List[ProcessRef] = []
            try:
                processes = self._adapter.find()
                running = bool(processes)
            except GameControlError as exc:
                query_error = exc.code
            except Exception:
                query_error = "PROCESS_QUERY_FAILED"
            finally:
                self._adapter.close(processes)

        now = time.monotonic()
        with self._state_lock:
            if running:
                self._launch_requested_at = None
            elif self._launch_requested_at is not None and now - self._launch_requested_at > START_PENDING_SECONDS:
                self._launch_requested_at = None
            starting = not running and self._launch_requested_at is not None
            operation = self._operation
            last_error = self._last_error

        snapshot = firetuner or {}
        states = snapshot.get("states", [])
        ingame = any(isinstance(state, dict) and state.get("name") == "InGame" for state in states)
        return {
            "game": "civilization-v",
            "configured": self._configured,
            "running": running,
            "starting": starting,
            "operation": operation,
            "last_error": query_error or last_error,
            "firetuner": {
                "connected": bool(snapshot.get("connected", False)),
                "ready": bool(snapshot.get("session_ready", False)),
                "ingame_available": ingame,
            },
        }

    def start(self) -> dict:
        with self._operation_lock:
            self._require_configured()
            with self._state_lock:
                self._operation = "starting"
                self._last_error = None
            try:
                if self._is_running():
                    return self._result("start", "already_running")
                with self._state_lock:
                    if self._launch_requested_at is not None and time.monotonic() - self._launch_requested_at <= START_PENDING_SECONDS:
                        return self._result("start", "already_requested")
                self._adapter.launch()
                with self._state_lock:
                    self._launch_requested_at = time.monotonic()
                if self._on_start is not None:
                    self._on_start()
                return self._result("start", "launch_requested")
            except GameControlError as exc:
                self._remember_error(str(exc))
                raise
            except Exception as exc:
                self._remember_error("Game start failed")
                raise GameControlError("GAME_LAUNCH_FAILED", "Steam could not launch Civilization V") from exc
            finally:
                self._set_operation_idle()

    def stop(self) -> dict:
        with self._operation_lock:
            self._require_configured()
            with self._state_lock:
                self._operation = "stopping"
                self._last_error = None
            try:
                stopped = self._stop_locked()
                return self._result("stop", "stopped" if stopped else "already_stopped")
            except GameControlError as exc:
                self._remember_error(str(exc))
                raise
            finally:
                self._set_operation_idle()

    def restart(self) -> dict:
        with self._operation_lock:
            self._require_configured()
            with self._state_lock:
                self._operation = "restarting"
                self._last_error = None
            try:
                self._stop_locked()
                self._adapter.launch()
                with self._state_lock:
                    self._launch_requested_at = time.monotonic()
                if self._on_start is not None:
                    self._on_start()
                return self._result("restart", "launch_requested")
            except GameControlError as exc:
                self._remember_error(str(exc))
                raise
            except Exception as exc:
                self._remember_error("Game restart failed")
                raise GameControlError("GAME_LAUNCH_FAILED", "Steam could not relaunch Civilization V") from exc
            finally:
                self._set_operation_idle()

    def _stop_locked(self) -> bool:
        try:
            processes = self._adapter.find()
        except GameControlError:
            raise
        except Exception as exc:
            raise GameControlError(
                "PROCESS_QUERY_FAILED", "Could not inspect the configured Civ V process", 500
            ) from exc
        if not processes:
            with self._state_lock:
                pending = (
                    self._launch_requested_at is not None
                    and time.monotonic() - self._launch_requested_at <= START_PENDING_SECONDS
                )
            if pending:
                raise GameControlError(
                    "GAME_START_PENDING",
                    "Steam has a Civ V launch request in progress; retry after it settles",
                    409,
                )
            with self._state_lock:
                self._launch_requested_at = None
            return False
        try:
            self._adapter.request_close(processes)
            pre_confirm_deadline = time.monotonic() + self._exit_confirm_window
            stopped = False
            confirmation_invoked = False
            while not stopped:
                # Check the verified process handle on every poll. A normal
                # close can complete before the confirmation context appears.
                stopped = self._adapter.wait(processes, 0.0)
                if stopped:
                    break
                if time.monotonic() >= pre_confirm_deadline:
                    break
                if self._on_exit_confirm is not None:
                    try:
                        confirmation_invoked = self._on_exit_confirm()
                    except Exception as exc:
                        logging.getLogger(__name__).warning(
                            "FireTuner exit confirmation failed: %s",
                            str(exc)[:MAX_ERROR_CHARS],
                        )
                    if confirmation_invoked:
                        break
                remaining = pre_confirm_deadline - time.monotonic()
                if remaining <= 0.0:
                    break
                stopped = self._adapter.wait(
                    processes,
                    min(self._exit_confirm_poll_interval, remaining),
                )
            if confirmation_invoked:
                # The longer graceful period starts after Civ V's own Yes
                # callback has been invoked, not after WM_CLOSE.
                stopped = self._adapter.wait(processes, self._graceful_timeout)
            elif not stopped:
                # Give an exit at the edge of the pre-confirm window one last
                # handle check before using the bounded termination fallback.
                stopped = self._adapter.wait(processes, 0.0)
            if not stopped:
                self._adapter.terminate(processes)
                if not self._adapter.wait(processes, self._forced_timeout):
                    raise GameControlError(
                        "GAME_STOP_TIMEOUT",
                        "Civilization V did not exit after the bounded shutdown fallback",
                        504,
                    )
            with self._state_lock:
                self._launch_requested_at = None
            return True
        except GameControlError:
            raise
        except Exception as exc:
            raise GameControlError("GAME_STOP_FAILED", "Could not stop the configured Civ V instance", 500) from exc
        finally:
            self._adapter.close(processes)

    def _is_running(self) -> bool:
        processes = self._adapter.find()
        try:
            return bool(processes)
        finally:
            self._adapter.close(processes)

    def _require_configured(self) -> None:
        if not self._configured:
            raise GameControlError(
                "GAME_NOT_CONFIGURED",
                "Civ V lifecycle control is not configured on this Windows relay",
                503,
            )

    def _result(self, action: str, status: str) -> dict:
        return {"success": True, "game": "civilization-v", "action": action, "status": status}

    def _remember_error(self, message: str) -> None:
        with self._state_lock:
            self._last_error = message[:MAX_ERROR_CHARS]

    def _set_operation_idle(self) -> None:
        with self._state_lock:
            self._operation = "idle"

