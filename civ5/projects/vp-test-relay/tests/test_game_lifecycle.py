import threading
import time
import unittest
from pathlib import Path

from game_lifecycle import (
    Civ5LifecycleController,
    EXIT_CONFIRM_POLL_INTERVAL_SECONDS,
    EXIT_CONFIRM_PRE_CONFIRM_SECONDS,
    GRACEFUL_STOP_SECONDS,
    GameControlError,
    STEAM_CIV5_URI,
    _is_configured_civ5_image,
)


class FakeProcessAdapter:
    def __init__(self, running=False, close_immediately=True, exit_after_wait_call=None):
        self.running = running
        self.close_immediately = close_immediately
        self.exit_after_wait_call = exit_after_wait_call
        self.events = []
        self.wait_timeouts = []
        self.wait_timeouts_before_terminate = []
        self.close_requested_at = None
        self.launch_calls = 0
        self.close_requests = 0
        self.terminate_calls = 0
        self.launch_entered = threading.Event()
        self.allow_launch = threading.Event()
        self.block_launch = False

    def find(self):
        return [object()] if self.running else []

    def launch(self):
        if self.running:
            raise AssertionError("Civ V launch requested before the old process exited")
        self.launch_calls += 1
        self.events.append("launch")
        self.launch_entered.set()
        if self.block_launch:
            self.allow_launch.wait(1)
        self.running = True

    def request_close(self, processes):
        self.close_requests += 1
        self.events.append("wm_close")
        self.close_requested_at = time.monotonic()
        if self.close_immediately:
            self.running = False
            self.events.append("old_process_exited")

    def wait(self, processes, timeout):
        self.wait_timeouts.append(timeout)
        if not self.running:
            return True
        if timeout > 0:
            time.sleep(min(timeout, 0.001))
        if self.exit_after_wait_call == len(self.wait_timeouts):
            self.running = False
            self.events.append("old_process_exited")
        return not self.running

    def terminate(self, processes):
        self.terminate_calls += 1
        self.events.append("terminate")
        self.wait_timeouts_before_terminate = list(self.wait_timeouts)
        self.running = False
        self.events.append("old_process_exited")

    def close(self, processes):
        pass


class LifecycleTests(unittest.TestCase):
    def controller(self, adapter=None, **kwargs):
        return Civ5LifecycleController(Path("C:/trusted/civ5"), adapter=adapter or FakeProcessAdapter(), **kwargs)

    def test_shutdown_timing_uses_short_preconfirm_poll_and_postconfirm_grace(self):
        self.assertEqual(EXIT_CONFIRM_PRE_CONFIRM_SECONDS, 2.0)
        self.assertEqual(EXIT_CONFIRM_POLL_INTERVAL_SECONDS, 0.15)
        self.assertEqual(GRACEFUL_STOP_SECONDS, 25.0)

    def test_status_is_bounded_and_includes_firetuner_state(self):
        controller = self.controller(FakeProcessAdapter(running=True))
        result = controller.status(
            {
                "connected": True,
                "session_ready": True,
                "states": [{"id": 245, "name": "InGame"}],
            }
        )
        self.assertEqual(
            result,
            {
                "game": "civilization-v",
                "configured": True,
                "running": True,
                "starting": False,
                "operation": "idle",
                "last_error": None,
                "firetuner": {"connected": True, "ready": True, "ingame_available": True},
            },
        )
        self.assertNotIn("pid", result)
        self.assertNotIn("path", result)

    def test_start_when_stopped_and_idempotent_start(self):
        adapter = FakeProcessAdapter()
        calls = []
        controller = self.controller(adapter, on_start=lambda: calls.append("reconnect"))
        result = controller.start()
        self.assertEqual(result["status"], "launch_requested")
        self.assertEqual(adapter.launch_calls, 1)
        self.assertEqual(calls, ["reconnect"])
        self.assertEqual(controller.start()["status"], "already_running")
        self.assertEqual(adapter.launch_calls, 1)

    def test_start_when_already_running_does_not_relaunch(self):
        adapter = FakeProcessAdapter(running=True)
        controller = self.controller(adapter)
        self.assertEqual(controller.start()["status"], "already_running")
        self.assertEqual(adapter.launch_calls, 0)

    def test_stop_requests_graceful_close_and_uses_bounded_fallback(self):
        adapter = FakeProcessAdapter(running=True)
        confirmations = []
        controller = self.controller(
            adapter,
            on_exit_confirm=lambda: confirmations.append(True) or True,
            exit_confirm_window_seconds=0.01,
            exit_confirm_poll_interval_seconds=0.002,
            graceful_timeout=0.02,
            forced_timeout=0.02,
        )
        result = controller.stop()
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(adapter.close_requests, 1)
        self.assertEqual(adapter.terminate_calls, 0)
        self.assertFalse(adapter.running)
        self.assertEqual(confirmations, [])

        fallback = FakeProcessAdapter(running=True, close_immediately=False)
        controller = self.controller(
            fallback,
            exit_confirm_window_seconds=0.01,
            exit_confirm_poll_interval_seconds=0.002,
            graceful_timeout=0.01,
            forced_timeout=0.01,
        )
        self.assertEqual(controller.stop()["status"], "stopped")
        self.assertEqual(fallback.terminate_calls, 1)

    def test_exitconfirm_callback_completes_graceful_shutdown(self):
        adapter = FakeProcessAdapter(running=True, close_immediately=False)

        def confirm_exit():
            adapter.events.append("exit_confirm")
            adapter.running = False
            adapter.events.append("old_process_exited")
            return True

        controller = self.controller(
            adapter,
            on_exit_confirm=confirm_exit,
            exit_confirm_window_seconds=0.1,
            exit_confirm_poll_interval_seconds=0.01,
            graceful_timeout=0.1,
            forced_timeout=0.02,
        )
        self.assertEqual(controller.stop()["status"], "stopped")
        self.assertEqual(adapter.terminate_calls, 0)
        self.assertLess(adapter.events.index("wm_close"), adapter.events.index("exit_confirm"))
        self.assertLess(adapter.events.index("exit_confirm"), adapter.events.index("old_process_exited"))
        self.assertEqual(adapter.wait_timeouts, [0.0, 0.1])

    def test_confirmation_is_polled_before_preconfirm_window_expires(self):
        adapter = FakeProcessAdapter(running=True, close_immediately=False)
        confirmation_attempts = []

        def poll_exitconfirm():
            confirmation_attempts.append(time.monotonic())
            if len(confirmation_attempts) == 3:
                adapter.events.append("exit_confirm")
                adapter.running = False
                adapter.events.append("old_process_exited")
                return True
            return False

        controller = self.controller(
            adapter,
            on_exit_confirm=poll_exitconfirm,
            exit_confirm_window_seconds=0.5,
            exit_confirm_poll_interval_seconds=0.01,
            graceful_timeout=0.4,
        )
        self.assertEqual(controller.stop()["status"], "stopped")
        self.assertEqual(len(confirmation_attempts), 3)
        self.assertLess(confirmation_attempts[2] - adapter.close_requested_at, 0.2)
        self.assertIn(0.4, adapter.wait_timeouts)
        self.assertNotIn(0.5, adapter.wait_timeouts)

    def test_process_exit_is_detected_during_preconfirm_polling(self):
        adapter = FakeProcessAdapter(
            running=True,
            close_immediately=False,
            exit_after_wait_call=2,
        )
        confirmation_calls = []
        controller = self.controller(
            adapter,
            on_exit_confirm=lambda: confirmation_calls.append(True) or False,
            exit_confirm_window_seconds=0.5,
            exit_confirm_poll_interval_seconds=0.01,
        )
        self.assertEqual(controller.stop()["status"], "stopped")
        self.assertEqual(confirmation_calls, [True])
        self.assertEqual(adapter.terminate_calls, 0)

    def test_unavailable_firetuner_uses_bounded_verified_process_fallback(self):
        adapter = FakeProcessAdapter(running=True, close_immediately=False)
        confirmation_calls = []
        controller = self.controller(
            adapter,
            on_exit_confirm=lambda: confirmation_calls.append("unavailable") or False,
            exit_confirm_window_seconds=0.03,
            exit_confirm_poll_interval_seconds=0.005,
            graceful_timeout=25.0,
            forced_timeout=0.02,
        )
        self.assertEqual(controller.stop()["status"], "stopped")
        self.assertGreater(len(confirmation_calls), 1)
        self.assertEqual(adapter.terminate_calls, 1)
        self.assertFalse(adapter.running)
        self.assertNotIn(25.0, adapter.wait_timeouts)
        self.assertTrue(
            all(
                timeout <= 0.005
                for timeout in adapter.wait_timeouts_before_terminate
                if timeout > 0
            )
        )

    def test_failed_exit_confirmation_uses_bounded_fallback(self):
        adapter = FakeProcessAdapter(running=True, close_immediately=False)

        def fail_confirmation():
            adapter.events.append("exit_confirm_failed")
            raise RuntimeError("mock FireTuner failure")

        controller = self.controller(
            adapter,
            on_exit_confirm=fail_confirmation,
            exit_confirm_window_seconds=0.02,
            exit_confirm_poll_interval_seconds=0.005,
            graceful_timeout=0.02,
            forced_timeout=0.02,
        )
        with self.assertLogs("game_lifecycle", level="WARNING"):
            self.assertEqual(controller.stop()["status"], "stopped")
        self.assertEqual(adapter.terminate_calls, 1)
        self.assertLess(adapter.events.index("exit_confirm_failed"), adapter.events.index("terminate"))

    def test_stop_when_already_stopped_is_idempotent(self):
        adapter = FakeProcessAdapter()
        controller = self.controller(adapter)
        self.assertEqual(controller.stop()["status"], "already_stopped")
        self.assertEqual(adapter.close_requests, 0)

    def test_restart_stops_then_starts_and_requests_firetuner_reconnect(self):
        adapter = FakeProcessAdapter(running=True, close_immediately=False)
        reconnects = []

        def confirm_exit():
            adapter.events.append("exit_confirm")
            adapter.running = False
            adapter.events.append("old_process_exited")
            return True

        controller = self.controller(
            adapter,
            on_start=lambda: reconnects.append(True),
            on_exit_confirm=confirm_exit,
            exit_confirm_window_seconds=0.1,
            exit_confirm_poll_interval_seconds=0.01,
            graceful_timeout=0.1,
        )
        result = controller.restart()
        self.assertEqual(result["status"], "launch_requested")
        self.assertEqual(adapter.close_requests, 1)
        self.assertEqual(adapter.launch_calls, 1)
        self.assertTrue(adapter.running)
        self.assertEqual(reconnects, [True])
        self.assertLess(adapter.events.index("old_process_exited"), adapter.events.index("launch"))

    def test_concurrent_lifecycle_requests_are_serialized(self):
        adapter = FakeProcessAdapter()
        adapter.block_launch = True
        controller = self.controller(adapter)
        results = []

        first = threading.Thread(target=lambda: results.append(controller.start()))
        second = threading.Thread(target=lambda: results.append(controller.start()))
        first.start()
        self.assertTrue(adapter.launch_entered.wait(1))
        second.start()
        adapter.allow_launch.set()
        first.join(1)
        second.join(1)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(adapter.launch_calls, 1)
        self.assertEqual(sorted(result["status"] for result in results), ["already_running", "launch_requested"])

    def test_launch_mechanism_is_fixed_steam_app_uri(self):
        self.assertEqual(STEAM_CIV5_URI, "steam://run/8930")

    def test_process_filter_requires_known_executable_under_configured_install(self):
        root = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Sid Meier's Civilization V")
        self.assertTrue(
            _is_configured_civ5_image(
                r"C:\Program Files (x86)\Steam\steamapps\common\Sid Meier's Civilization V\Debug\CivilizationV_DX11.exe",
                root,
            )
        )
        self.assertFalse(
            _is_configured_civ5_image(
                r"C:\Program Files (x86)\Steam\steamapps\common\Sid Meier's Civilization V\Debug\cmd.exe",
                root,
            )
        )
        self.assertFalse(
            _is_configured_civ5_image(
                r"C:\Program Files (x86)\Steam\steamapps\common\Sid Meier's Civilization V Copy\CivilizationV.exe",
                root,
            )
        )

    def test_unconfigured_controller_rejects_process_operations(self):
        controller = Civ5LifecycleController(None)
        self.assertFalse(controller.status()["configured"])
        with self.assertRaises(GameControlError) as caught:
            controller.start()
        self.assertEqual(caught.exception.code, "GAME_NOT_CONFIGURED")


if __name__ == "__main__":
    unittest.main()
