"""Setup orchestration/parameter contracts; no Civ V or Lua VM is mocked as real execution."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from civ5_live import LiveError, Runner, catalog, render


class Replies:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def lua(self, source, **target):
        self.calls.append((source, target))
        result = self.replies.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


class ScenarioTests(unittest.TestCase):
    def test_spawn_observes_returned_sparse_unit_id_in_separate_command(self):
        action = {"before": {"units": 2}, "observe": {"player": 7, "unit": 91},
                  "expected": {"owner": 7, "unit_type": 11, "x": 3, "y": 4}}
        observed = {"owner": 7, "unit_type": 11, "x": 3, "y": 4}
        relay = Replies(action, observed)
        result = Runner(relay).run("scenario.unit.spawn", {"player": 7, "x": 3, "y": 4, "type": "UNIT_EXAMPLE"})
        self.assertEqual(result["classification"], "SCENARIO_SETUP")
        self.assertEqual(result["observed"], observed)
        self.assertIn('["unit"]=91', relay.calls[1][0])
        self.assertNotIn("InitUnit(", relay.calls[1][0])
        self.assertTrue(all(target == {"state": "InGame"} for _, target in relay.calls))
        self.assertIn("bypasses", result["warning"])

    def test_postcondition_failure_preserves_action_and_never_replays_write(self):
        action = {"observe": {"player": 4, "city": 80}, "expected": {"population": 8}}
        relay = Replies(action, {"population": 7})
        with self.assertRaises(LiveError) as caught:
            Runner(relay).run("scenario.city.population", {"player": 4, "city": 80, "count": 8})
        self.assertEqual(caught.exception.code, "SCENARIO_VERIFICATION_FAILED")
        self.assertEqual(caught.exception.details["action"], action)
        self.assertEqual(len(relay.calls), 2)
        self.assertNotIn("SetPopulation(", relay.calls[1][0])

    def test_write_timeout_has_no_automatic_observation_retry_or_rollback(self):
        relay = Replies(LiveError("FIRETUNER_TIMEOUT", "command may have run"))
        with self.assertRaises(LiveError) as caught:
            Runner(relay).run("scenario.city.heal", {"player": 4, "city": 80})
        self.assertEqual(caught.exception.code, "FIRETUNER_TIMEOUT")
        self.assertEqual(len(relay.calls), 1)

    def test_observation_failure_reports_mutation_may_have_completed(self):
        action = {"observe": {"player": 4, "unit": 123}, "expected": {"damage": 0}}
        relay = Replies(action, LiveError("FIRETUNER_STATE_UNAVAILABLE", "game unloaded"))
        with self.assertRaises(LiveError) as caught:
            Runner(relay).run("scenario.unit.heal", {"player": 4, "unit": 123})
        self.assertEqual(caught.exception.code, "SCENARIO_OBSERVATION_FAILED")
        self.assertEqual(caught.exception.details["action"], action)
        self.assertEqual(len(relay.calls), 2)

    def test_false_boolean_and_zero_count_are_real_postconditions(self):
        for expected, observed, ok in [({"present": False}, {"present": False}, True),
                                       ({"present": False}, {"present": 0}, False),
                                       ({"present": False}, {}, False)]:
            action = {"observe": {"player": 6, "tech": "TECH_EXAMPLE"}, "expected": expected}
            runner = Runner(Replies(action, observed))
            params = {"player": 6, "tech": "TECH_EXAMPLE", "present": False}
            if ok:
                self.assertFalse(runner.run("scenario.tech.set", params)["observed"]["present"])
            else:
                with self.assertRaises(LiveError):
                    runner.run("scenario.tech.set", params)
        action = {"observe": {"player": 6, "city": 34, "building": "BUILDING_EXAMPLE"}, "expected": {"free": 0}}
        relay = Replies(action, {"real": 1, "free": 0})
        result = Runner(relay).run("scenario.building.set", {"player": 6, "city": 34, "building": "BUILDING_EXAMPLE", "kind": "free", "count": 0})
        self.assertEqual(result["observed"]["free"], 0)

    def test_no_default_player_city_or_unit_and_invalid_ranges_fail_before_send(self):
        invalid = [
            ("scenario.unit.spawn", {"x": 2, "y": 3, "type": "UNIT_EXAMPLE"}),
            ("scenario.unit.heal", {"player": 4}),
            ("scenario.city.heal", {"player": 4}),
            ("scenario.city.population", {"player": 4, "city": 2, "count": 0}),
            ("scenario.unit.xp", {"player": 4, "unit": 2, "xp100": -1}),
            ("scenario.building.set", {"player": 4, "city": 2, "building": "B", "kind": "total", "count": 1}),
            ("scenario.plot.terrain", {"x": -1, "y": 2, "terrain": "TERRAIN_GRASS"}),
            ("scenario.plot.resource", {"x": 1, "y": 2, "resource": "NONE", "quantity": True}),
        ]
        for recipe, params in invalid:
            relay = Replies()
            with self.subTest(recipe=recipe, params=params), self.assertRaises(LiveError) as caught:
                Runner(relay).run(recipe, params)
            self.assertEqual(caught.exception.code, "INVALID_PARAMETER")
            self.assertEqual(relay.calls, [])

    def test_oversize_parameter_expansion_cannot_dispatch_setup(self):
        relay = Replies()
        with self.assertRaises(LiveError) as caught:
            Runner(relay).run("scenario.plot.resource", {"x": 1, "y": 2, "resource": "X" * 256, "quantity": 1})
        self.assertEqual(caught.exception.code, "SCRIPT_TOO_LARGE")
        self.assertEqual(relay.calls, [])

    def test_setup_classification_evidence_and_scope_are_explicit(self):
        recipes = {r["id"]: r for r in catalog()}
        setup = [r for r in recipes.values() if r.get("classification") == "SCENARIO_SETUP"]
        self.assertEqual(len(setup), 15)
        for recipe in setup:
            with self.subTest(recipe=recipe["id"]):
                self.assertIn(recipe["runtime"]["status"], {"NOT_TESTED", "RUNTIME_TESTED", "INTERRUPTED"})
                if recipe["runtime"]["status"] != "NOT_TESTED":
                    evidence = Path(__file__).resolve().parents[1] / recipe["runtime"]["evidence"]
                    self.assertTrue(evidence.is_file())
                self.assertTrue(recipe["bypasses"] and recipe["rollback"] and recipe["side_effects"])
                self.assertEqual(recipes[recipe["scenario_verify"]]["classification"], "STATE_OBSERVATION")
                params = {name: field["choices"][0] if field.get("choices") else
                          {"integer": 1, "string": "EXAMPLE", "boolean": True}[field["type"]]
                          for name, field in recipe["parameters"].items() if field.get("required")}
                source = render(recipe, params)
                self.assertIn("Game.IsNetworkMultiPlayer()", source)
                self.assertIn("Game.GetPausePlayer()==-1", source)
                self.assertNotIn("SetActivePlayer", source)
                self.assertNotIn("LuaEvents.IGE", source)
                self.assertNotIn("GetCapitalCity", source)
                self.assertNotIn("Game.GetActivePlayer", source)


if __name__ == "__main__":
    unittest.main()
