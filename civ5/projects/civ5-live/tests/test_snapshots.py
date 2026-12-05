"""Snapshot wire/orchestration contracts; these tests do not execute Civ V Lua."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from civ5_live import LiveError, Runner, catalog, render


class Snapshots:
    def __init__(self, values, contexts=None):
        self.values = list(values)
        self.contexts = list(contexts or [[245], [245]])
        self.commands = []
        self.state_reads = 0

    def lua(self, source, **target):
        self.commands.append((source, target))
        result = self.values.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def states(self):
        self.state_reads += 1
        return {"backend": "firetuner", "states": [{"id": i, "name": "InGame"} for i in self.contexts.pop(0)]}


def sample(turn=12, **extra):
    return {"schema": 1, "turn": turn, "player": 7, **extra}


def collection(turn=12, **extra):
    return sample(turn, **{"items": {}, "more": False, **extra})


class SnapshotTests(unittest.TestCase):
    def test_empty_array_normalization_preserves_objects_false_and_zero(self):
        relay = Snapshots([collection(details={}, zero=0, flag=False)])
        result = Runner(relay).run("snapshot.units", {"player": 7})
        self.assertEqual(result["items"], [])
        self.assertEqual(result["details"], {})
        self.assertIs(result["flag"], False)
        self.assertEqual(result["zero"], 0)

    def test_sparse_ids_and_page_cursor_are_preserved(self):
        expected = collection(items=[{"id": 9}, {"id": 430}], more=True, next_after=430)
        relay = Snapshots([expected])
        result = Runner(relay).run("snapshot.cities", {"player": 7, "after": 8, "limit": 2})
        self.assertEqual(result, expected)
        self.assertIn('["after"]=8', relay.commands[0][0])
        self.assertIn('["limit"]=2', relay.commands[0][0])
        self.assertEqual(relay.commands[0][1], {"state": "InGame"})

    def test_bad_list_or_missing_identity_is_an_error_not_silent_empty_data(self):
        for value in [[], None, sample(), collection(items={"wrong": 1}), {"schema": 1, "player": 7, "items": []}]:
            with self.subTest(value=value), self.assertRaises(LiveError) as caught:
                Runner(Snapshots([value])).run("snapshot.units", {"player": 7})
            self.assertEqual(caught.exception.code, "INVALID_SNAPSHOT")

    def test_native_error_does_not_create_fake_zero_snapshot_or_retry(self):
        relay = Snapshots([LiveError("LUA_EXECUTION_ERROR", "missing getter")])
        with self.assertRaises(LiveError) as caught:
            Runner(relay).run("snapshot.resources", {"player": 7})
        self.assertEqual(caught.exception.code, "LUA_EXECUTION_ERROR")
        self.assertEqual(len(relay.commands), 1)

    def test_bounded_capture_reads_six_components_and_contexts_without_pausing(self):
        head = sample(team=2, active_player=7, gold100=12345)
        relay = Snapshots([head, collection(), collection(items=[{"id": 91}]), collection(), collection(), head])
        result = Runner(relay).capture_snapshot(limit=3)
        self.assertTrue(result["same_turn_and_context"])
        self.assertFalse(result["atomic"])
        self.assertEqual(result["summary_before"]["gold100"], 12345)
        self.assertEqual(result["units"]["items"], [{"id": 91}])
        self.assertEqual(len(relay.commands), 6)
        self.assertEqual(relay.state_reads, 2)
        for source, target in relay.commands:
            self.assertEqual(target, {"state": "InGame"})
            self.assertNotIn("SetPause", source)
            self.assertNotIn("SetActivePlayer", source)
        for source, _ in relay.commands[1:5]:
            self.assertIn('["player"]=7', source)
            self.assertIn('["limit"]=3', source)

    def test_capture_flags_turn_context_or_active_player_changes_without_retry(self):
        head = sample(team=2, active_player=7)
        cases = [
            (sample(13, team=2, active_player=7), [[245], [245]]),
            (head, [[245], [269]]),
            (head, [[245], []]),
            (sample(team=2, active_player=4), [[245], [245]]),
        ]
        for tail, contexts in cases:
            relay = Snapshots([head, collection(), collection(), collection(), collection(), tail], contexts)
            result = Runner(relay).capture_snapshot(7)
            self.assertFalse(result["same_turn_and_context"])
            self.assertEqual(len(relay.commands), 6)

    def test_capture_catches_intermediate_turn_change_even_if_tail_matches(self):
        head = sample(team=2, active_player=7)
        relay = Snapshots([head, collection(13), collection(), collection(), collection(), head])
        self.assertFalse(Runner(relay).capture_snapshot(7)["same_turn_and_context"])

    def test_capture_refuses_missing_ambiguous_context_and_bad_limits(self):
        for contexts in [[[]], [[245, 269]]]:
            relay = Snapshots([], contexts)
            with self.assertRaises(LiveError):
                Runner(relay).capture_snapshot()
            self.assertEqual(relay.commands, [])
        for limit in [0, 51, True]:
            relay = Snapshots([])
            with self.assertRaises(LiveError):
                Runner(relay).capture_snapshot(limit=limit)
            self.assertEqual(relay.state_reads, 0)

    def test_pagination_parameter_bounds_and_owned_detail_targets(self):
        recipes = {r["id"]: r for r in catalog()}
        for params in [{"limit": 0}, {"limit": 51}, {"after": -2}, {"player": -1}]:
            with self.assertRaises(LiveError):
                render(recipes["snapshot.units"], params)
        for name in ["snapshot.city", "snapshot.city.plots", "snapshot.city.buildings", "snapshot.unit.promotions"]:
            with self.assertRaises(LiveError):
                render(recipes[name], {})


if __name__ == "__main__":
    unittest.main()
