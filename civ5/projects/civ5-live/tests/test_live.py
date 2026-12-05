import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from civ5_live import LiveError, NoRedirect, Relay, Runner, lua_literal, render, token_from_environment, windows_host


class Clock:
    def __init__(self):
        self.value = 0

    def now(self):
        return self.value

    def sleep(self, seconds):
        self.value += seconds


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class Opener:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def open(self, request, timeout):
        self.calls.append(request)
        response = self.responses.pop(0)
        return Response(json.dumps(response).encode())


class GoldModel(Runner):
    def __init__(self, balance=12300, fail_after_change=False, conflict=False):
        self.balance = balance
        self.fail_after_change = fail_after_change
        self.conflict = conflict
        self.calls = []

    def run(self, recipe, params=None):
        self.calls.append((recipe, params))
        if recipe == "player.gold":
            return {"player": 8, "turn": 42, "gold": self.balance // 100, "gold_times100": self.balance}
        if recipe == "gold.change":
            assert self.balance == params["expected"]
            self.balance += params["delta"] * 100
            if params["delta"] > 0 and self.conflict:
                self.balance += 100
            if params["delta"] > 0 and self.fail_after_change:
                raise LiveError("FIRETUNER_TIMEOUT", "reply lost after mutation")
            return {"requested": True}
        raise AssertionError(recipe)


class LiveTests(unittest.TestCase):
    def test_token_file_and_explicit_environment_override(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / ".config/vp-test").mkdir(parents=True)
            (home / ".config/vp-test/token").write_text("file-token\n")
            with patch("civ5_live.Path.home", return_value=home), patch.dict("os.environ", {}, clear=True):
                self.assertEqual(token_from_environment(), "file-token")
                with patch.dict("os.environ", {"VP_RELAY_TOKEN": "env-token"}):
                    self.assertEqual(token_from_environment(), "env-token")
                with patch.dict("os.environ", {"VP_RELAY_TOKEN": ""}):
                    with self.assertRaises(LiveError):
                        token_from_environment()

    def test_missing_token_fails_before_route_or_network_access(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict("os.environ", {}, clear=True):
            with patch("civ5_live.Path.home", return_value=Path(temp)), patch("civ5_live.windows_host") as host:
                with self.assertRaises(LiveError) as caught:
                    Relay()
                self.assertEqual(caught.exception.code, "TOKEN_MISSING")
                host.assert_not_called()

    def test_route_is_discovered_and_no_fixed_adapter_address_is_needed(self):
        with patch("civ5_live.subprocess.check_output", return_value="default via 172.27.48.1 dev eth0\n"):
            self.assertEqual(windows_host(), "172.27.48.1")

    def test_structured_error_then_success_does_not_fall_back(self):
        opener = Opener([
            {"success": False, "error": {"code": "LUA_EXECUTION_ERROR", "message": "deliberate"}},
            {"success": True, "result": {"nested": {"gold": 3}}},
        ])
        relay = Relay(host="127.0.0.1", token="test", opener=opener)
        with self.assertRaises(LiveError) as caught:
            relay.lua('error("deliberate")', state="InGame")
        self.assertEqual(caught.exception.code, "LUA_EXECUTION_ERROR")
        self.assertEqual(relay.lua("return {}", state="InGame"), {"nested": {"gold": 3}})
        self.assertTrue(all(req.full_url == "http://127.0.0.1:8765/lua" for req in opener.calls))
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, "", {}, "http://other/"))

    def test_fixed_bodyless_lifecycle_and_log_whitelist(self):
        opener = Opener([{"success": True}])
        relay = Relay(host="127.0.0.1", token="test", opener=opener)
        relay.game("restart")
        self.assertEqual(opener.calls[0].data, b"")
        self.assertEqual(opener.calls[0].full_url, "http://127.0.0.1:8765/game/restart")
        with self.assertRaises(LiveError):
            relay.game("cmd.exe")
        with self.assertRaises(LiveError):
            relay.logs("../../secret")

    def test_wrong_backend_is_rejected(self):
        relay = Relay(host="127.0.0.1", token="test", opener=Opener([{"backend": "bridge"}]))
        with self.assertRaises(LiveError) as caught:
            relay.require_firetuner()
        self.assertEqual(caught.exception.code, "WRONG_BACKEND")

    def test_lua_parameters_escape_quotes_controls_and_utf8_as_lua51_bytes(self):
        value = lua_literal('"\\\n雪')
        self.assertIn("\\034", value)
        self.assertIn("\\092", value)
        self.assertIn("\\010", value)
        self.assertNotIn("\\u", value)
        self.assertEqual(lua_literal(0), "0")
        recipe = {"parameters": {"player": {"type": "integer"}}, "template": "lua/gold.lua"}
        with self.assertRaises(LiveError):
            render(recipe, {"player": True})
        with self.assertRaises(LiveError):
            render(recipe, {"path": "C:/unknown"})

    def test_gold_roundtrip_uses_independent_reads_and_exact_restoration(self):
        runner = GoldModel()
        result = runner.gold_roundtrip(delta=17)
        self.assertEqual(result["original"]["gold_times100"], 12300)
        self.assertEqual(result["mutated"]["gold_times100"], 14000)
        self.assertEqual(result["restored"]["gold_times100"], 12300)
        self.assertEqual(sum(recipe == "gold.change" for recipe, _ in runner.calls), 2)
        self.assertGreaterEqual(sum(recipe == "player.gold" for recipe, _ in runner.calls), 4)

    def test_gold_restores_after_lost_mutation_reply(self):
        runner = GoldModel(fail_after_change=True)
        with self.assertRaises(LiveError) as caught:
            runner.gold_roundtrip()
        self.assertEqual(caught.exception.code, "FIRETUNER_TIMEOUT")
        self.assertEqual(runner.balance, 12300)

    def test_fractional_gold_is_rejected_before_mutation(self):
        runner = GoldModel(balance=12345)
        with self.assertRaises(LiveError) as caught:
            runner.gold_roundtrip()
        self.assertEqual(caught.exception.code, "FRACTIONAL_GOLD_UNSUPPORTED")
        self.assertFalse(any(recipe == "gold.change" for recipe, _ in runner.calls))

    def test_concurrent_gold_change_does_not_trigger_guessed_restoration(self):
        runner = GoldModel(conflict=True)
        with self.assertRaises(LiveError) as caught:
            runner.gold_roundtrip()
        self.assertEqual(caught.exception.code, "RESTORATION_CONFLICT")
        self.assertEqual(sum(recipe == "gold.change" for recipe, _ in runner.calls), 1)

    def test_frontend_selects_current_ids_and_rejects_ambiguity(self):
        class ContextRelay:
            ids = [17]
            calls = []
            def states(self):
                return {"states": [{"id": i, "name": "ModsMenu"} for i in self.ids]}
            def lua(self, script, **selector):
                self.calls.append(selector)
                return True
        relay = ContextRelay()
        runner = Runner(relay)
        recipe = runner.recipes["frontend.mods-single"]
        self.assertEqual(runner.frontend_state(recipe), 17)
        relay.ids = [41]
        self.assertEqual(runner.frontend_state(recipe), 41)
        relay.ids = [41, 42]
        with self.assertRaises(LiveError) as caught:
            runner.frontend_state(recipe)
        self.assertEqual(caught.exception.code, "AMBIGUOUS_CONTEXT")

    def test_queue_write_has_a_separate_postcondition_read(self):
        class QueueRelay:
            calls = []
            def lua(self, script, **selector):
                self.calls.append(script)
                if len(self.calls) == 1:
                    return {"id": 12, "player": 3, "accepted": True}
                return {"current": 12, "queue": [{"id": 12, "position": 1}]}
        relay = QueueRelay()
        result = Runner(relay).run("research.queue", {"player": 3, "tech": "TECH_EXAMPLE"})
        self.assertEqual(result["observed"]["current"], 12)
        self.assertEqual(len(relay.calls), 2)

    def test_wait_is_bounded_and_native_lua_error_is_not_retried(self):
        clock = Clock()
        runner = Runner(None, clock=clock.now, sleep=clock.sleep)
        with self.assertRaises(LiveError) as caught:
            runner.wait(lambda: {"turn": 1}, lambda s: s["turn"] > 1, 0.6, "turn")
        self.assertEqual(caught.exception.code, "WAIT_TIMEOUT")
        self.assertAlmostEqual(clock.value, 0.6)
        with self.assertRaises(LiveError) as caught:
            runner.wait(lambda: (_ for _ in ()).throw(LiveError("LUA_EXECUTION_ERROR", "bad API")), bool, 20, "bad")
        self.assertEqual(caught.exception.code, "LUA_EXECUTION_ERROR")

    def test_start_transition_timeout_does_not_replay_action(self):
        class EmptyRelay:
            def states(self):
                return {"states": []}
        class Stages(Runner):
            def __init__(self):
                super().__init__(EmptyRelay())
                self.actions = []
            def frontend_state(self, recipe):
                return 51
            def run(self, recipe, params=None, **kwargs):
                if recipe in {"frontend.selection", "frontend.active-mods", "identity"}:
                    return {"mods": [
                        {"id": "d1b6328c-ff44-4b0d-aad7-c657f83610cd", "teaser": "(5.4.8) CP"},
                        {"id": "8411a7a8-dad3-4622-a18e-fcc18324c799", "teaser": "(5.4.8) VP"},
                    ]}
                self.actions.append(recipe)
                if recipe == "frontend.mods-continue":
                    raise LiveError("FIRETUNER_STATE_UNAVAILABLE", "old context torn down")
                return True
            def wait_ingame(self, *args, **kwargs):
                return {"turn": 0, "pause_player": -1, "player": {"id": 6}}
        runner = Stages()
        self.assertEqual(runner.start_modded()["snapshot"]["turn"], 0)
        self.assertEqual(len(runner.actions), 5)
        self.assertEqual(runner.actions.count("frontend.mods-continue"), 1)
        resumed = Stages()
        resumed.start_modded(resume_from="frontend.mods-single")
        self.assertEqual(resumed.actions, ["frontend.mods-single", "frontend.mods-setup", "frontend.mods-start"])

    def test_empty_mod_selection_stops_before_activation_or_start(self):
        class Frontend:
            def states(self):
                return {"states": []}
        class NoMods(Runner):
            def __init__(self):
                super().__init__(Frontend())
                self.actions = []
            def frontend_state(self, recipe):
                return 39
            def run(self, recipe, params=None, **kwargs):
                if recipe == "frontend.selection":
                    return {"mods": []}
                self.actions.append(recipe)
                return True
        runner = NoMods()
        with self.assertRaises(LiveError) as caught:
            runner.start_modded()
        self.assertEqual(caught.exception.code, "WRONG_MOD_SELECTION")
        self.assertEqual(runner.actions, ["frontend.mods-open"])

    def test_early_ingame_observation_cannot_bypass_begin_gate(self):
        clock = Clock()
        class Loading(Runner):
            def __init__(self):
                super().__init__(None, clock=clock.now, sleep=clock.sleep)
                self.gate_probes = 0
            def run(self, recipe, params=None):
                if recipe == "frontend.complete-load":
                    self.gate_probes += 1
                    return self.gate_probes == 3
                return {"pause_player": -1, "player": {"id": 5}}
        runner = Loading()
        result = runner.wait_ingame(5, complete_loading=True)
        self.assertEqual(runner.gate_probes, 3)
        self.assertTrue(result["load_gate_completed"])
        self.assertGreater(clock.value, 0)

    def test_unverified_context_teardown_candidates_are_not_dispatched(self):
        class NoCommands:
            def lua(self, *args, **kwargs):
                raise AssertionError("A research-only recipe must not reach the relay")
        runner = Runner(NoCommands())
        for recipe, params in [
            ("frontend.return-menu", {"discard": True}),
            ("frontend.save-load", {"slot": 1, "name": "test"}),
        ]:
            with self.assertRaises(LiveError) as caught:
                runner.run(recipe, params)
            self.assertEqual(caught.exception.code, "RESEARCH_ONLY_RECIPE")


if __name__ == "__main__":
    unittest.main()
