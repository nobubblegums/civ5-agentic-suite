"""Batch contracts use the real Runner with mocked relay replies; no live game."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from civ5_live import LiveError, Runner, main


def population(count=8):
    return {"recipe": "scenario.city.population", "params": {"player": 4, "city": 80, "count": count}}


def population_action(count=8):
    return {"observe": {"player": 4, "city": 80}, "expected": {"population": count}}


class BatchTests(unittest.TestCase):
    def test_order_and_existing_independent_verification_are_preserved(self):
        relay = Mock()
        action, observation = population_action(), {"population": 8}
        relay.lua.side_effect = [action, observation, {"turn": 7}]
        result = Runner(relay).run_batch([population(), {"recipe": "turn"}])
        self.assertTrue(result["success"])
        self.assertIsNone(result["failed_step"])
        self.assertIsNone(result["error"])
        self.assertEqual([s["index"] for s in result["completed"]], [1, 2])
        first = result["completed"][0]["result"]
        self.assertEqual(first["action"], action)
        self.assertEqual(first["observed"], observation)
        sources = [c.args[0] for c in relay.lua.call_args_list]
        self.assertIn("SetPopulation(", sources[0])
        self.assertIn("GetPopulation(", sources[1])
        self.assertNotIn("SetPopulation(", sources[1])
        self.assertIn('single-player setup only', sources[0])
        self.assertTrue(all(c.kwargs == {"state": "InGame"} for c in relay.lua.call_args_list))

    def test_partial_failure_after_verified_mutation_stops_without_retry_or_rollback(self):
        for code in ["LUA_EXECUTION_ERROR", "FIRETUNER_TIMEOUT", "RELAY_UNREACHABLE"]:
            with self.subTest(code=code):
                relay = Mock()
                relay.lua.side_effect = [population_action(), {"population": 8},
                                         LiveError(code, "second write may have run", {"reason": "test"})]
                plan = [population(), population(9), {"recipe": "turn"}]
                result = Runner(relay).run_batch(plan)
                self.assertFalse(result["success"])
                self.assertEqual(result["phase"], "execution")
                self.assertEqual(len(result["completed"]), 1)
                self.assertEqual(result["failed_step"], {"index": 2, **population(9)})
                self.assertEqual(result["error"], {"code": code, "message": "second write may have run", "details": {"reason": "test"}})
                self.assertEqual(relay.lua.call_count, 3)

    def test_failed_or_missing_scenario_observation_retains_action_and_available_evidence(self):
        for observation, code in [({"population": 7}, "SCENARIO_VERIFICATION_FAILED"),
                                  (LiveError("FIRETUNER_TIMEOUT", "read lost"), "SCENARIO_OBSERVATION_FAILED")]:
            with self.subTest(code=code):
                relay = Mock()
                action = population_action()
                relay.lua.side_effect = [action, observation]
                result = Runner(relay).run_batch([population(), {"recipe": "turn"}])
                self.assertEqual(result["completed"], [])
                self.assertEqual(result["error"]["code"], code)
                self.assertEqual(result["error"]["details"]["action"], action)
                if isinstance(observation, dict):
                    self.assertEqual(result["error"]["details"]["observed"], observation)
                self.assertEqual(relay.lua.call_count, 2)

    def test_existing_queue_verification_polls_only_observations(self):
        relay = Mock()
        action = {"player": 0, "turn": 7, "id": 2}
        stale = {"turn": 7, "current": 1, "queue": [{"id": 1}]}
        observed = {"turn": 7, "current": 2, "queue": [{"id": 2}]}
        relay.lua.side_effect = [action, stale, observed]
        ticks = [0]
        runner = Runner(relay, clock=lambda: ticks[0], sleep=lambda d: ticks.__setitem__(0, ticks[0] + d))
        result = runner.run_batch([{"recipe": "research.choose", "params": {"tech": "TECH_POTTERY"}}])
        self.assertTrue(result["success"])
        self.assertEqual(result["completed"][0]["result"]["observed"], observed)
        self.assertEqual(sum("Network.SendResearch" in c.args[0] for c in relay.lua.call_args_list), 1)
        self.assertEqual(relay.lua.call_count, 3)

    def test_verification_timeout_stops_with_last_observation(self):
        relay = Mock()
        action = {"player": 0, "turn": 7, "id": 2}
        stale = {"turn": 7, "current": 1, "queue": [{"id": 1}]}
        replies = iter([action])
        relay.lua.side_effect = lambda *a, **kw: next(replies, stale)
        ticks = [0]
        runner = Runner(relay, clock=lambda: ticks[0], sleep=lambda d: ticks.__setitem__(0, ticks[0] + d))
        result = runner.run_batch([{"recipe": "research.choose", "params": {"tech": "TECH_POTTERY"}}, {"recipe": "turn"}])
        self.assertEqual(result["error"]["code"], "WAIT_TIMEOUT")
        self.assertEqual(result["error"]["details"], stale)
        self.assertEqual(result["completed"], [])
        self.assertEqual(sum("Network.SendResearch" in c.args[0] for c in relay.lua.call_args_list), 1)

    def test_invalid_later_steps_reject_entire_plan_without_relay_access(self):
        invalid = [
            (None, "INVALID_BATCH_PLAN"),
            ({}, "INVALID_BATCH_PLAN"),
            ({"recipe": []}, "INVALID_BATCH_PLAN"),
            ({"recipe": "turn", "params": None}, "INVALID_BATCH_PLAN"),
            ({"recipe": "turn", "params": []}, "INVALID_BATCH_PLAN"),
            ({"recipe": "turn", "retry": 3}, "INVALID_BATCH_PLAN"),
            ({"recipe": "missing"}, "UNKNOWN_RECIPE"),
            ({"recipe": "game.stop"}, "WORKFLOW_RECIPE"),
            ({"recipe": "frontend.return-menu", "params": {"discard": True}}, "RESEARCH_ONLY_RECIPE"),
            ({"recipe": "turn.end"}, "BATCH_UNVERIFIABLE_RECIPE"),
            (population(0), "INVALID_PARAMETER"),
            (population(True), "INVALID_PARAMETER"),
            ({"recipe": "turn", "params": {"lua": "arbitrary"}}, "INVALID_PARAMETER"),
            ({"recipe": "scenario.plot.resource", "params": {"x": 1, "y": 2, "resource": "X" * 256, "quantity": 1}}, "SCRIPT_TOO_LARGE"),
        ]
        for item, code in invalid:
            with self.subTest(item=item):
                relay = Mock()
                result = Runner(relay).run_batch([population(), item])
                self.assertFalse(result["success"])
                self.assertEqual(result["phase"], "validation")
                self.assertEqual(result["error"]["code"], code)
                self.assertEqual(result["failed_step"]["index"], 2)
                self.assertEqual(result["completed"], [])
                self.assertEqual(relay.mock_calls, [])

    def test_invalid_top_level_plans(self):
        for plan in [None, {}, "turn", [], 1]:
            with self.subTest(plan=plan):
                relay = Mock()
                result = Runner(relay).run_batch(plan)
                self.assertEqual(result["error"]["code"], "INVALID_BATCH_PLAN")
                self.assertIsNone(result["failed_step"])
                self.assertEqual(relay.mock_calls, [])

    def test_unknown_execution_policy_and_guarded_source_budget_fail_preflight(self):
        for change, code in [({"execution_policy": "future-policy"}, "BATCH_POLICY_BLOCKED"),
                             ({"capability": "x" * 1500}, "SCRIPT_TOO_LARGE")]:
            with self.subTest(code=code):
                relay = Mock()
                runner = Runner(relay)
                runner.recipes["frontend.selection"] = {**runner.recipes["frontend.selection"], **change}
                result = runner.run_batch([population(), {"recipe": "frontend.selection"}])
                self.assertEqual(result["error"]["code"], code)
                self.assertEqual(relay.mock_calls, [])

    def test_runtime_context_is_discovered_for_each_step(self):
        relay = Mock(timeout=10)
        relay.states.side_effect = [{"states": [{"id": sid, "name": "ModsBrowser"}]} for sid in [17, 41]]
        relay.lua.side_effect = [True, {"mods": []}, True, {"mods": []}]
        result = Runner(relay).run_batch([{"recipe": "frontend.selection"}] * 2)
        self.assertTrue(result["success"])
        self.assertEqual([c.kwargs["state_id"] for c in relay.lua.call_args_list], [17, 17, 41, 41])
        self.assertIn("context changed", relay.lua.call_args_list[1].args[0])

    def test_failed_ui_read_retains_current_step_trace(self):
        relay = Mock(timeout=10)
        relay.states.return_value = {"states": [{"id": 17, "name": "ModsBrowser"}]}
        relay.lua.side_effect = [True, LiveError("FIRETUNER_TIMEOUT", "context changed")]
        result = Runner(relay).run_batch([{"recipe": "frontend.selection"}, {"recipe": "turn"}])
        self.assertEqual(result["completed"], [])
        self.assertEqual(result["failed_step"]["trace"], [
            {"recipe": "frontend.selection", "state_id": 17, "status": "error", "error": "FIRETUNER_TIMEOUT"}])
        self.assertEqual(relay.lua.call_count, 2)
        self.assertEqual(relay.timeout, 10)

    def test_existing_snapshot_validation_still_stops_batch(self):
        relay = Mock()
        relay.lua.side_effect = [population_action(), {"population": 8}, {"schema": 1, "items": []}]
        result = Runner(relay).run_batch([population(), {"recipe": "snapshot.units"}, {"recipe": "turn"}])
        self.assertEqual(result["error"]["code"], "INVALID_SNAPSHOT")
        self.assertEqual(result["failed_step"]["index"], 2)
        self.assertEqual(len(result["completed"]), 1)
        self.assertEqual(relay.lua.call_count, 3)

    def test_malformed_result_or_local_interruption_retains_progress(self):
        for reply, code in [(None, "BATCH_INVALID_RESULT"), (False, "BATCH_INVALID_RESULT"),
                             ({"success": False}, "BATCH_INVALID_RESULT"),
                             (KeyError("missing"), "BATCH_EXECUTION_ERROR"),
                             (KeyboardInterrupt(), "BATCH_INTERRUPTED")]:
            with self.subTest(code=code, reply=reply):
                relay = Mock()
                relay.lua.side_effect = [population_action(), {"population": 8}, reply]
                result = Runner(relay).run_batch([population(), {"recipe": "turn"}, {"recipe": "turn"}])
                self.assertEqual(len(result["completed"]), 1)
                self.assertEqual(result["error"]["code"], code)
                self.assertEqual(result["failed_step"]["index"], 2)
                self.assertEqual(relay.lua.call_count, 3)


class BatchCLITests(unittest.TestCase):
    def invoke(self, args, relay):
        output = io.StringIO()
        with patch("civ5_live.Relay", return_value=relay) as factory, \
                patch.object(sys, "argv", ["civ5_live.py", "batch", *args]), \
                contextlib.redirect_stdout(output):
            status = main()
        return status, json.loads(output.getvalue()), factory

    def test_cli_json_file_success_and_execution_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text(json.dumps([population(), {"recipe": "turn"}]))
            for last, expected in [({"turn": 7}, 0), (LiveError("LUA_EXECUTION_ERROR", "guard failed"), 1)]:
                with self.subTest(status=expected):
                    relay = Mock()
                    relay.lua.side_effect = [population_action(), {"population": 8}, last]
                    status, result, factory = self.invoke([str(path)], relay)
                    self.assertEqual(status, expected)
                    self.assertEqual(result["success"], expected == 0)
                    self.assertEqual(len(result["completed"]), 2 if expected == 0 else 1)
                    factory.assert_called_once()
                    relay.require_firetuner.assert_called_once_with()

    def test_bad_file_json_or_plan_and_param_flags_fail_before_relay_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text("broken JSON")
            for args in [[], [str(path)], [str(path) + ".missing"], [str(path), "--param", "player=0"]]:
                status, result, factory = self.invoke(args, Mock())
                self.assertEqual(status, 1)
                self.assertEqual(result["phase"], "validation")
                factory.assert_not_called()
            path.write_text(json.dumps([population(), {"recipe": "missing"}]))
            status, result, factory = self.invoke([str(path)], Mock())
            self.assertEqual(status, 1)
            self.assertEqual(result["failed_step"]["index"], 2)
            factory.assert_not_called()

    def test_connection_failure_has_no_completed_or_failed_operation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text('[{"recipe":"turn"}]')
            relay = Mock()
            relay.require_firetuner.side_effect = LiveError("FIRETUNER_NOT_READY", "not ready")
            status, result, _ = self.invoke([str(path)], relay)
            self.assertEqual(status, 1)
            self.assertEqual(result["phase"], "connection")
            self.assertEqual(result["completed"], [])
            self.assertIsNone(result["failed_step"])
            relay.lua.assert_not_called()


if __name__ == "__main__":
    unittest.main()
