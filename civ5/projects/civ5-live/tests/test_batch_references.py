"""Literal JSON references use real Runner validation/verification and mock replies."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from civ5_live import LiveError, ROOT, Runner, main

EXAMPLE = ROOT / "examples/spawn-promote-inspect.json"


def ref(*path, step=1):
    return {"$ref": {"step": step, "path": list(path)}}


def inspect_unit(value):
    return {"recipe": "scenario.unit.inspect", "params": {"player": 0, "unit": value}}


def population():
    return {"recipe": "scenario.city.population", "params": {"player": 4, "city": 80, "count": 8}}


def spawn_replies(unit=9021):
    observed = {"owner": 0, "unit_type": 11, "x": 12, "y": 13}
    return [{"before": {"units": 2}, "observe": {"player": 0, "unit": unit}, "expected": observed}, observed]


def example_replies():
    return [*spawn_replies(),
            {"observe": {"player": 0, "unit": 9021, "promotion": "PROMOTION_SHOCK_1"}, "expected": {"promotion": True}},
            {"player": 0, "unit": 9021, "promotion": True},
            {"player": 0, "unit": 9021, "type": "UNIT_WARRIOR", "promotions": {"PROMOTION_SHOCK_1": True}}]


class BatchReferenceTests(unittest.TestCase):
    def test_example_propagates_verified_spawn_id_without_changing_input_or_results(self):
        plan = json.loads(EXAMPLE.read_text())
        original = copy.deepcopy(plan)
        relay = Mock()
        replies = example_replies()
        relay.lua.side_effect = replies
        result = Runner(relay).run_batch(plan)
        self.assertTrue(result["success"])
        self.assertEqual(plan, original)
        self.assertEqual(len(result["completed"]), 3)
        self.assertEqual(result["completed"][0]["result"]["observed"], replies[1])
        for step in result["completed"][1:]:
            self.assertEqual(step["params"]["unit"], ref("action", "observe", "unit"))
            self.assertEqual(step["resolved_params"]["unit"], 9021)
        self.assertEqual(result["completed"][2]["result"], replies[4])
        sources = [c.args[0] for c in relay.lua.call_args_list]
        self.assertEqual(len(sources), 5)
        self.assertIn("InitUnit(", sources[0])
        self.assertNotIn("InitUnit(", sources[1])
        self.assertIn("SetHasPromotion(", sources[2])
        for source in sources[1:]:
            self.assertIn('["unit"]=9021', source)

    def test_nested_object_and_zero_based_array_path(self):
        relay = Mock()
        relay.lua.side_effect = [{"schema": 1, "turn": 7, "player": 0, "items": [{"id": 91}], "more": False}, {"unit": 91}]
        result = Runner(relay).run_batch([{"recipe": "snapshot.units", "params": {"player": 0}},
                                         inspect_unit(ref("items", 0, "id"))])
        self.assertTrue(result["success"])
        self.assertEqual(result["completed"][1]["resolved_params"]["unit"], 91)

    def test_zero_and_false_remain_distinct_typed_values(self):
        relay = Mock()
        relay.lua.side_effect = [{"owner": 0, "unit": 0, "promotion": False},
                                 {"observe": {"player": 0, "unit": 0, "promotion": "PROMOTION_SHOCK_1"}, "expected": {"promotion": False}},
                                 {"promotion": False}]
        plan = [inspect_unit(0), {"recipe": "scenario.unit.promotion", "params": {
            "player": ref("owner"), "unit": ref("unit"), "promotion": "PROMOTION_SHOCK_1", "present": ref("promotion")}}]
        result = Runner(relay).run_batch(plan)
        self.assertTrue(result["success"])
        values = result["completed"][1]["resolved_params"]
        self.assertIs(type(values["player"]), int)
        self.assertEqual(values["unit"], 0)
        self.assertIs(values["present"], False)
        self.assertIn('["present"]=false', relay.lua.call_args_list[1].args[0])

    def test_string_types_are_passed_without_conversion_or_interpolation(self):
        observed = {"player": 0, "resource": "RESOURCE_PAPER", "turn": 7, "total": 0, "used": 0, "available": 0}
        relay = Mock()
        relay.lua.side_effect = [observed, observed]
        result = Runner(relay).run_batch([
            {"recipe": "scenario.player.resource.inspect", "params": {"player": 0, "resource": "RESOURCE_PAPER"}},
            {"recipe": "scenario.player.resource.inspect", "params": {"player": ref("player"), "resource": ref("resource")}}])
        self.assertTrue(result["success"])
        self.assertEqual(result["completed"][1]["resolved_params"]["resource"], "RESOURCE_PAPER")

    def test_reference_syntax_and_order_fail_before_any_mutation(self):
        invalid = [ref("turn", step=0), ref("turn", step=2), ref("turn", step=3),
                   ref("turn", step=True), ref("turn", step=1.0), ref("turn", step="1"), ref(),
                   ref("items", -1), ref("items", True), ref("items", None),
                   {"$ref": None}, {"$ref": {"path": ["unit"]}}, {"$ref": {"step": 1}},
                   {"$ref": {"step": 1, "path": "action.observe.unit"}},
                   {"$ref": {"step": 1, "path": ["unit"], "default": 0}},
                   {**ref("unit"), "fallback": 0}]
        for value in invalid:
            with self.subTest(value=value):
                relay = Mock()
                result = Runner(relay).run_batch([population(), inspect_unit(value)])
                self.assertEqual(result["phase"], "validation")
                self.assertEqual(result["error"]["code"], "INVALID_BATCH_REFERENCE")
                self.assertEqual(result["error"]["details"]["reference"], value)
                self.assertEqual(result["failed_step"]["index"], 2)
                self.assertEqual(relay.mock_calls, [])

    def test_first_step_cannot_reference_itself(self):
        relay = Mock()
        result = Runner(relay).run_batch([inspect_unit(ref("unit"))])
        self.assertEqual(result["error"]["code"], "INVALID_BATCH_REFERENCE")
        self.assertEqual(relay.mock_calls, [])

    def test_invalid_static_values_and_missing_required_fields_still_fail_preflight(self):
        for params in [{"player": True, "unit": ref("unit")}, {"unit": ref("unit")},
                       {"player": 0, "unit": ref("unit"), "promotions": "true"},
                       {"player": 0, "unit": ref("unit"), "unknown": 1}]:
            with self.subTest(params=params):
                relay = Mock()
                result = Runner(relay).run_batch([population(), {"recipe": "scenario.unit.inspect", "params": params}])
                self.assertEqual(result["phase"], "validation")
                self.assertEqual(result["error"]["code"], "INVALID_PARAMETER")
                self.assertEqual(relay.mock_calls, [])

    def test_static_source_budget_checked_even_with_a_deferred_parameter(self):
        relay = Mock()
        result = Runner(relay).run_batch([population(), {"recipe": "scenario.plot.resource", "params": {
            "x": ref("x"), "y": 2, "resource": "é" * 128, "quantity": 1}}])
        self.assertEqual(result["phase"], "validation")
        self.assertEqual(result["error"]["code"], "SCRIPT_TOO_LARGE")
        self.assertEqual(relay.mock_calls, [])

    def test_successful_mutation_then_missing_reference_stops_before_target_dispatch(self):
        relay = Mock()
        action = {"observe": {"player": 4, "city": 80}, "expected": {"population": 8}}
        relay.lua.side_effect = [action, {"population": 8}]
        value = ref("action", "observe", "unit")
        result = Runner(relay).run_batch([population(), inspect_unit(value), {"recipe": "turn"}])
        self.assertEqual(len(result["completed"]), 1)
        self.assertEqual(result["completed"][0]["result"]["observed"], {"population": 8})
        self.assertEqual(result["error"]["code"], "INVALID_BATCH_REFERENCE")
        self.assertEqual(result["error"]["details"]["parameter"], "unit")
        self.assertEqual(result["error"]["details"]["reference"], value)
        self.assertEqual(result["failed_step"]["index"], 2)
        self.assertEqual(relay.lua.call_count, 2)

    def test_missing_container_mismatch_and_attribute_paths_fail_without_eval(self):
        paths = [("items", 1, "id"), ("items", "0", "id"), ("items", 0, "missing"),
                 ("items", 0, "id", "bit_length"), ("__class__",), ("items[0].id",)]
        for path in paths:
            with self.subTest(path=path):
                relay = Mock()
                relay.lua.return_value = {"items": [{"id": 91}]}
                result = Runner(relay).run_batch([{"recipe": "turn"}, inspect_unit(ref(*path))])
                self.assertEqual(result["error"]["code"], "INVALID_BATCH_REFERENCE")
                self.assertEqual(len(result["completed"]), 1)
                self.assertEqual(relay.lua.call_count, 1)

    def test_resolved_wrong_types_ranges_and_required_null_are_rejected(self):
        for value in [True, False, "91", 91.0, None, {}, [], ref("turn"), -1, 2147483648]:
            with self.subTest(value=value):
                relay = Mock()
                relay.lua.return_value = {"turn": value}
                result = Runner(relay).run_batch([{"recipe": "turn"}, inspect_unit(ref("turn"))])
                self.assertEqual(result["error"]["code"], "INVALID_BATCH_REFERENCE")
                self.assertEqual(result["error"]["details"]["cause"], "INVALID_PARAMETER")
                self.assertEqual(result["failed_step"]["index"], 2)
                self.assertEqual(relay.lua.call_count, 1)

    def test_optional_null_preserves_existing_recipe_semantics(self):
        relay = Mock()
        relay.lua.side_effect = [{"optional": None}, {"unit": 91}]
        result = Runner(relay).run_batch([{"recipe": "turn"}, {"recipe": "scenario.unit.inspect", "params": {
            "player": 0, "unit": 91, "promotion": ref("optional")}}])
        self.assertTrue(result["success"])
        self.assertIsNone(result["completed"][1]["resolved_params"]["promotion"])
        self.assertIn('["promotion"]=nil', relay.lua.call_args_list[1].args[0])

    def test_resolved_string_outside_declared_choices_never_dispatches_mutation(self):
        relay = Mock()
        relay.lua.return_value = {"choice": "total"}
        result = Runner(relay).run_batch([{"recipe": "turn"}, {"recipe": "scenario.building.set", "params": {
            "player": 0, "city": 80, "building": "BUILDING_LIBRARY", "count": 1, "kind": ref("choice")}}])
        self.assertEqual(result["error"]["code"], "INVALID_BATCH_REFERENCE")
        self.assertEqual(result["error"]["details"]["parameter"], "kind")
        self.assertEqual(result["error"]["details"]["cause"], "INVALID_PARAMETER")
        self.assertEqual(relay.lua.call_count, 1)

    def test_ui_identity_guards_can_flow_from_inspection_with_literal_authorization(self):
        before = {"kind": "friendship", "title": "Leader - Civilization", "message": "Offer", "player": 0, "turn": 107}
        target = {"kind": "ack", "title": before["title"], "player": 0, "turn": 107}
        relay = Mock(timeout=10)
        relay.states.side_effect = [{"states": [{"name": "DiscussionDialog", "id": sid}]} for sid in [247, 351, 353, 355, 357]]
        relay.lua.side_effect = [True, before, True, {"observe": {}, "expected": target}, True, {**target, "message": "Disappointed."},
                                 True, {"observe": {}, "expected": {"hidden": True}}, True, {"hidden": True}]
        params = {name: ref(name) for name in ["player", "turn", "title", "message"]}
        params.update(action="decline", authorize_decline=True)
        back = {name: ref("observed", name, step=2) for name in ["player", "turn", "title", "message"]}
        back["action"] = "back"
        result = Runner(relay).run_batch([{"recipe": "ui.discussion.inspect"}, {"recipe": "ui.discussion.resolve", "params": params},
                                         {"recipe": "ui.discussion.resolve", "params": back}])
        self.assertTrue(result["success"])
        bound = result["completed"][1]
        self.assertEqual(bound["resolved_params"]["message"], "Offer")
        self.assertEqual(bound["resolved_params"]["action"], "decline")
        self.assertIs(bound["resolved_params"]["authorize_decline"], True)
        self.assertEqual(bound["result"]["observed"]["message"], "Disappointed.")
        self.assertEqual(result["completed"][2]["resolved_params"],
                         {**{name: target[name] for name in ["player", "turn", "title"]},
                          "message": "Disappointed.", "action": "back"})
        self.assertTrue(result["completed"][2]["result"]["observed"]["hidden"])
        self.assertEqual(relay.lua.call_args_list[3].kwargs, {"state_id": 351})
        self.assertEqual(relay.lua.call_args_list[7].kwargs, {"state_id": 355})
        self.assertIn('["message"]="Disappointed."', relay.lua.call_args_list[7].args[0])
        self.assertEqual(relay.lua.call_count, 10)

    def test_dynamic_expansion_is_size_checked_before_target_dispatch(self):
        relay = Mock()
        relay.lua.return_value = {"text": "é" * 128}
        result = Runner(relay).run_batch([{"recipe": "turn"}, {"recipe": "scenario.unit.inspect", "params": {
            "player": 0, "unit": 91, "promotion": ref("text")}}])
        self.assertEqual(result["error"]["code"], "SCRIPT_TOO_LARGE")
        self.assertEqual(len(result["completed"]), 1)
        self.assertEqual(result["failed_step"]["resolved_params"]["promotion"], "é" * 128)
        self.assertEqual(relay.lua.call_count, 1)

    def test_uncertain_or_unverified_spawn_cannot_supply_a_reference(self):
        for replies, code in [([LiveError("FIRETUNER_TIMEOUT", "uncertain spawn")], "FIRETUNER_TIMEOUT"),
                              ([spawn_replies()[0], {"owner": 1}], "SCENARIO_VERIFICATION_FAILED"),
                              ([spawn_replies()[0], LiveError("FIRETUNER_TIMEOUT", "observation lost")], "SCENARIO_OBSERVATION_FAILED")]:
            with self.subTest(code=code):
                relay = Mock()
                relay.lua.side_effect = replies
                result = Runner(relay).run_batch(json.loads(EXAMPLE.read_text()))
                self.assertEqual(result["error"]["code"], code)
                self.assertEqual(result["completed"], [])
                self.assertEqual(relay.lua.call_count, len(replies))

    def test_uncertain_dependent_mutation_never_replays_or_reaches_final_inspect(self):
        relay = Mock()
        relay.lua.side_effect = [*spawn_replies(), LiveError("FIRETUNER_TIMEOUT", "promotion may have completed")]
        result = Runner(relay).run_batch(json.loads(EXAMPLE.read_text()))
        self.assertEqual(len(result["completed"]), 1)
        self.assertEqual(result["failed_step"]["resolved_params"]["unit"], 9021)
        self.assertEqual(result["error"]["code"], "FIRETUNER_TIMEOUT")
        self.assertEqual(relay.lua.call_count, 3)

    def test_malformed_spawn_acknowledgement_never_becomes_referenceable(self):
        valid = spawn_replies()[0]
        invalid = [None, [], {}, {"expected": valid["expected"]},
                   *[{**valid, "observe": value} for value in [None, []]],
                   {"observe": valid["observe"]},
                   *[{**valid, "expected": value} for value in [{}, None, [], False]]]
        for reply in invalid:
            with self.subTest(reply=reply):
                relay = Mock()
                relay.lua.return_value = reply
                result = Runner(relay).run_batch(json.loads(EXAMPLE.read_text()))
                self.assertFalse(result["success"])
                self.assertEqual(result["error"]["code"], "SCENARIO_INVALID_RESULT")
                self.assertEqual(result["error"]["details"]["action"], reply)
                self.assertEqual(result["failed_step"]["index"], 1)
                self.assertEqual(result["completed"], [])
                relay.lua.assert_called_once()

    def test_research_only_unverified_and_nonliteral_authorizations_fail_preflight(self):
        cases = [({"recipe": "frontend.return-menu", "params": {"discard": ref("flag")}}, "RESEARCH_ONLY_RECIPE"),
                 ({"recipe": "turn.end"}, "BATCH_UNVERIFIABLE_RECIPE"),
                 ({"recipe": "ui.discussion.resolve", "params": {
                     "player": 0, "turn": 107, "title": "Leader", "message": "Message", "action": "decline", "authorize_decline": ref("flag")}}, "INVALID_BATCH_REFERENCE"),
                 ({"recipe": "ui.discussion.resolve", "params": {
                     "player": 0, "turn": 107, "title": "Leader", "message": "Message", "action": ref("action"), "authorize_decline": True}}, "INVALID_BATCH_REFERENCE"),
                 ({"recipe": "scenario.player.resource.adjust", "params": {
                     "player": 0, "resource": "RESOURCE_PAPER", "turn": 107, "delta": 1,
                     "expected_total": 0, "expected_used": 0, "disposable": ref("flag")}}, "INVALID_BATCH_REFERENCE")]
        for item, code in cases:
            with self.subTest(code=code, item=item):
                relay = Mock()
                result = Runner(relay).run_batch([population(), item])
                self.assertEqual(result["phase"], "validation")
                self.assertEqual(result["error"]["code"], code)
                self.assertEqual(relay.mock_calls, [])

    def test_static_plan_result_structure_is_unchanged(self):
        relay = Mock()
        relay.lua.return_value = {"turn": 7}
        result = Runner(relay).run_batch([{"recipe": "turn"}])
        self.assertEqual(result, {"success": True, "phase": "execution", "completed": [
            {"index": 1, "recipe": "turn", "params": {}, "result": {"turn": 7}}], "failed_step": None, "error": None})


class BatchReferenceCLITests(unittest.TestCase):
    def test_example_is_a_complete_cli_json_input(self):
        relay = Mock()
        relay.lua.side_effect = example_replies()
        output = io.StringIO()
        with patch("civ5_live.Relay", return_value=relay), \
                patch.object(sys, "argv", ["civ5_live.py", "batch", str(EXAMPLE)]), contextlib.redirect_stdout(output):
            self.assertEqual(main(), 0)
        result = json.loads(output.getvalue())
        self.assertTrue(result["success"])
        self.assertEqual(result["completed"][2]["resolved_params"]["unit"], 9021)

    def test_invalid_later_static_value_in_json_never_creates_relay(self):
        plan = json.loads(EXAMPLE.read_text())
        plan[1]["params"]["present"] = "true"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text(json.dumps(plan))
            output = io.StringIO()
            with patch("civ5_live.Relay") as relay, patch.object(sys, "argv", ["civ5_live.py", "batch", str(path)]), contextlib.redirect_stdout(output):
                self.assertEqual(main(), 1)
            result = json.loads(output.getvalue())
            self.assertEqual(result["phase"], "validation")
            self.assertEqual(result["error"]["code"], "INVALID_PARAMETER")
            relay.assert_not_called()


if __name__ == "__main__":
    unittest.main()
