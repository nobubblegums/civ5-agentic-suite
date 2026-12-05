"""Fixture contracts: mock relay orchestration and optional real-template Lua tests."""
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from civ5_live import LiveError, MAX_LUA_BODY_BYTES, Runner, catalog, lua_literal, render

LUA = shutil.which("lua5.1") or shutil.which("lua")
RECIPES = {r["id"]: r for r in catalog()}
ADJUST = "scenario.player.resource.adjust"
INSPECT = "scenario.player.resource.inspect"
PARAMS = {"player": 0, "resource": "RESOURCE_PAPER", "delta": 3, "turn": 7,
          "expected_total": 8, "expected_used": 2, "disposable": True}


def expected():
    return {"player": 0, "turn": 7, "resource": "RESOURCE_PAPER", "resource_id": 19,
            "total": 11, "used": 2, "available": 9}


def action():
    return {"before": {"total": 8, "used": 2},
            "observe": {"player": 0, "resource": "RESOURCE_PAPER"}, "expected": expected()}


class FixtureObservationTests(unittest.TestCase):
    def test_adjustment_uses_resolved_type_then_one_separate_exact_observation(self):
        relay = Mock()
        relay.lua.side_effect = [action(), expected()]
        result = Runner(relay).run(ADJUST, PARAMS)
        self.assertEqual(result["action"], action())
        self.assertEqual(result["observed"], expected())
        self.assertEqual(relay.lua.call_count, 2)
        write, read = [c.args[0] for c in relay.lua.call_args_list]
        self.assertIn("GameInfo.Resources[P.resource]", write)
        self.assertIn("ChangeNumResourceTotal(r.ID,P.delta,false,true)", write)
        self.assertIn("GetNumResourceTotal(r.ID,true)", read)
        self.assertNotIn("ChangeNumResourceTotal", read)
        self.assertNotIn("SetResourceType", write)

    def test_identity_turn_accounting_and_missing_fields_are_verified(self):
        for field, value in [("player", 1), ("turn", 8), ("resource", "RESOURCE_IRON"),
                             ("resource_id", 0), ("total", 8), ("used", 3),
                             ("available", 8), ("used", True), ("resource", None)]:
            with self.subTest(field=field, value=value):
                observed = {**expected(), field: value}
                if value is None:
                    observed.pop(field)
                relay = Mock()
                relay.lua.side_effect = [action(), observed]
                with self.assertRaises(LiveError) as caught:
                    Runner(relay).run(ADJUST, PARAMS)
                self.assertEqual(caught.exception.code, "SCENARIO_VERIFICATION_FAILED")
                self.assertEqual(caught.exception.details["observed"], observed)
                self.assertEqual(relay.lua.call_count, 2)

    def test_uncertain_write_and_failed_read_are_never_replayed_or_reversed(self):
        for replies, code in [([LiveError("FIRETUNER_TIMEOUT", "write lost")], "FIRETUNER_TIMEOUT"),
                              ([action(), LiveError("FIRETUNER_TIMEOUT", "read lost")], "SCENARIO_OBSERVATION_FAILED")]:
            with self.subTest(code=code):
                relay = Mock()
                relay.lua.side_effect = replies
                with self.assertRaises(LiveError) as caught:
                    Runner(relay).run(ADJUST, PARAMS)
                self.assertEqual(caught.exception.code, code)
                self.assertEqual(relay.lua.call_count, len(replies))
                self.assertEqual(sum("ChangeNumResourceTotal" in c.args[0] for c in relay.lua.call_args_list), 1)

    def test_all_adjustment_guards_are_explicit_and_typed_before_dispatch(self):
        invalid = [{k: v for k, v in PARAMS.items() if k != key} for key in PARAMS]
        invalid += [{**PARAMS, key: value} for key, value in [
            ("player", -1), ("resource", 19), ("delta", True), ("delta", 1001),
            ("delta", -1001), ("turn", -1), ("expected_total", -1000001),
            ("expected_used", -1), ("disposable", False), ("disposable", 1)]]
        for params in invalid:
            with self.subTest(params=params):
                relay = Mock()
                with self.assertRaises(LiveError) as caught:
                    Runner(relay).run(ADJUST, params)
                self.assertEqual(caught.exception.code, "INVALID_PARAMETER")
                relay.lua.assert_not_called()

    def test_resource_and_combined_unit_operations_work_in_batch_without_runner_changes(self):
        unit = {"player": 0, "unit": 1001, "owner": 0, "unit_type": 13, "type": "UNIT_TEST",
                "turn": 7, "moves": 60, "max_moves": 120, "move_denominator": 60,
                "x": 4, "y": 5, "promotions": {"PROMOTION_TEST": True}}
        relay = Mock()
        relay.lua.side_effect = [action(), expected(), unit]
        result = Runner(relay).run_batch([{"recipe": ADJUST, "params": PARAMS},
                                         {"recipe": "scenario.unit.inspect", "params": {"player": 0, "unit": 1001, "promotions": True}}])
        self.assertTrue(result["success"])
        self.assertEqual(result["completed"][1]["result"], unit)
        self.assertEqual(relay.lua.call_count, 3)

    def test_new_guard_invalidates_whole_batch_before_any_mutation(self):
        relay = Mock()
        result = Runner(relay).run_batch([{"recipe": ADJUST, "params": PARAMS},
                                         {"recipe": ADJUST, "params": {**PARAMS, "disposable": False}}])
        self.assertEqual(result["phase"], "validation")
        self.assertEqual(result["failed_step"]["index"], 2)
        relay.lua.assert_not_called()

    def test_invalid_literal_adjustments_fail_whole_plan_even_with_other_references(self):
        for values in [{"delta": 0}, {"expected_total": 1000000, "delta": 1},
                       {"expected_total": -1000000, "delta": -1}]:
            for dynamic_player in [False, True]:
                with self.subTest(values=values, dynamic_player=dynamic_player):
                    params = {**PARAMS, **values}
                    if dynamic_player:
                        params["player"] = {"$ref": {"step": 1, "path": ["observed", "player"]}}
                    relay = Mock()
                    result = Runner(relay).run_batch([{"recipe": ADJUST, "params": PARAMS},
                                                     {"recipe": ADJUST, "params": params}])
                    self.assertEqual(result["phase"], "validation")
                    self.assertEqual(result["error"]["code"], "INVALID_PARAMETER")
                    self.assertEqual(result["failed_step"]["index"], 2)
                    self.assertEqual(result["completed"], [])
                    self.assertEqual(relay.mock_calls, [])

    def test_resolved_resource_values_are_checked_before_adjustment_dispatch(self):
        for total, delta, code in [(8, 0, "INVALID_BATCH_REFERENCE"),
                                   (1000000, 1, "INVALID_PARAMETER"),
                                   (-1000000, -1, "INVALID_PARAMETER")]:
            with self.subTest(total=total, delta=delta):
                relay = Mock()
                relay.lua.return_value = {"total": total, "delta": delta}
                params = {**PARAMS, **{name: {"$ref": {"step": 1, "path": [field]}}
                          for name, field in [("expected_total", "total"), ("delta", "delta")]}}
                result = Runner(relay).run_batch([{"recipe": INSPECT, "params": {"player": 0, "resource": "RESOURCE_PAPER"}},
                                                 {"recipe": ADJUST, "params": params}])
                self.assertEqual(result["phase"], "execution")
                self.assertEqual(result["error"]["code"], code)
                self.assertEqual(result["failed_step"]["index"], 2)
                self.assertEqual(len(result["completed"]), 1)
                relay.lua.assert_called_once()
                self.assertNotIn("ChangeNumResourceTotal", relay.lua.call_args.args[0])

    def test_resource_inspection_supplies_adjustment_guards_and_verifies_result(self):
        before = {**expected(), "total": 8, "available": 6}
        params = {**PARAMS, **{name: {"$ref": {"step": 1, "path": [field]}}
                  for name, field in [("player", "player"), ("resource", "resource"), ("turn", "turn"),
                                      ("expected_total", "total"), ("expected_used", "used")]}}
        relay = Mock()
        relay.lua.side_effect = [before, action(), expected()]
        result = Runner(relay).run_batch([{"recipe": INSPECT, "params": {"player": 0, "resource": "RESOURCE_PAPER"}},
                                         {"recipe": ADJUST, "params": params}])
        self.assertTrue(result["success"])
        self.assertEqual(result["completed"][1]["resolved_params"], PARAMS)
        self.assertEqual(result["completed"][1]["result"]["observed"], expected())
        sources = [call.args[0] for call in relay.lua.call_args_list]
        self.assertEqual(len(sources), 3)
        for name in ["turn", "expected_total", "expected_used"]:
            self.assertIn('["%s"]=%s' % (name, PARAMS[name]), sources[1])
        self.assertEqual(sum("ChangeNumResourceTotal" in source for source in sources), 1)

    def test_compact_unit_is_one_read_preserves_empty_membership_and_checks_boolean(self):
        relay = Mock()
        relay.lua.return_value = {"unit": 1001, "promotions": {}}
        self.assertEqual(Runner(relay).run("scenario.unit.inspect", {"player": 0, "unit": 1001, "promotions": True}), relay.lua.return_value)
        relay.lua.assert_called_once()
        for value in [1, "true", []]:
            with self.subTest(value=value), self.assertRaises(LiveError):
                Runner(Mock()).run("scenario.unit.inspect", {"player": 0, "unit": 1001, "promotions": value})

    def test_source_budgets_and_catalog_evidence_scope(self):
        params = {**PARAMS, "player": 2147483647, "resource": "R" * 256, "turn": 2147483647,
                  "delta": -1000, "expected_total": -999000, "expected_used": 1000000}
        for name, values in [(ADJUST, params), (INSPECT, {"player": 2147483647, "resource": "R" * 256}),
                             ("scenario.unit.inspect", {"player": 2147483647, "unit": 2147483647, "promotion": "P" * 256, "promotions": True})]:
            self.assertLessEqual(len(render(RECIPES[name], values).encode()), MAX_LUA_BODY_BYTES)
        self.assertEqual(RECIPES[ADJUST]["scenario_verify"], INSPECT)
        self.assertEqual(RECIPES[INSPECT]["classification"], "STATE_OBSERVATION")
        self.assertFalse(any(e["root"] == "ige" for e in RECIPES[ADJUST]["evidence"]))
        for runtime in [RECIPES[ADJUST]["runtime"], RECIPES["scenario.unit.inspect"]["runtime"]["branches"]["promotions=true"]]:
            self.assertIn(runtime["status"], {"NOT_TESTED", "RUNTIME_TESTED", "INTERRUPTED"})
            if runtime["status"] == "RUNTIME_TESTED":
                self.assertTrue((Path(__file__).resolve().parents[1] / runtime["evidence"]).is_file())
                self.assertTrue(runtime["scope"])


@unittest.skipUnless(LUA, "Lua interpreter unavailable; real-template fixture checks")
class ResourceLuaTests(unittest.TestCase):
    def execute(self, params=None, **overrides):
        settings = {"turn": 7, "total": 8, "used": 2, "network": False, "pause": -1,
                    "alive": True, "minor": False, "barbarian": False, "exists": True,
                    "rtype": "RESOURCE_PAPER", "rid": 19, **overrides}
        fixture = "local S={" + ",".join(k + "=" + lua_literal(v) for k, v in settings.items()) + "}\n" + '''
local writes=0
Game={GetGameTurn=function() return S.turn end,GetPausePlayer=function() return S.pause end,
 IsNetworkMultiPlayer=function() return S.network end}
local p={IsAlive=function() return S.alive end,IsMinorCiv=function() return S.minor end,
 IsBarbarian=function() return S.barbarian end,
 GetNumResourceTotal=function(_,id,imports) assert(id==S.rid and imports);return S.total end,
 GetNumResourceUsed=function(_,id) assert(id==S.rid);return S.used end,
 GetNumResourceAvailable=function(_,id,imports) assert(id==S.rid and imports);return S.total-S.used end,
 ChangeNumResourceTotal=function(_,id,delta,building,event)
  assert(id==S.rid and building==false and event==true,"wrong native mutation")
  writes=writes+1;S.total=S.total+delta
 end}
Players={[0]=S.exists and p or nil}
GameInfo={Resources={RESOURCE_PAPER={ID=S.rid,Type=S.rtype},
 RESOURCE_IRON={ID=991,Type="RESOURCE_IRON"},RESOURCE_ARTIFACTS={ID=992,Type="RESOURCE_ARTIFACTS"}}}
'''
        # Exercise the final Lua guards even for inputs rejected by Python.
        source = render(RECIPES[ADJUST], PARAMS)
        prefix = "local P={" + ",".join('["%s"]=%s' % (k, lua_literal(v)) for k, v in (params or PARAMS).items()) + "};\n"
        source = prefix + source.split("\n", 1)[1]
        trailer = '''
local ok,r=pcall(function()
SOURCE
end)
if not ok then assert(writes==0,"refusal mutated state");error(r) end
assert(writes==1 and r.expected.resource_id==S.rid)
assert(r.expected.total==S.total and r.expected.available==S.total-S.used)
print("ok")
'''.replace("SOURCE", source)
        return subprocess.run([LUA, "-"], input=fixture+trailer, text=True, capture_output=True, timeout=5)

    def test_resolves_runtime_id_and_uses_signed_event_bucket(self):
        for params, options in [(PARAMS, {"rid": 145}),
                                ({**PARAMS, "delta": -10}, {}),
                                ({**PARAMS, "expected_total": -2, "delta": 1}, {"total": -2})]:
            with self.subTest(params=params):
                result = self.execute(params, **options)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_stale_state_unsafe_players_and_wrong_types_refuse_before_mutation(self):
        cases = [({}, {"turn": 8}), ({}, {"total": 9}), ({}, {"used": 3}),
                 ({}, {"network": True}), ({}, {"pause": 0}), ({}, {"alive": False}),
                 ({}, {"minor": True}), ({}, {"barbarian": True}), ({}, {"exists": False}),
                 ({}, {"rtype": "RESOURCE_IRON"}),
                 ({"resource": "MISSING"}, {}), ({"resource": "19"}, {}),
                 ({"resource": "RESOURCE_ARTIFACTS"}, {}), ({"delta": 0}, {}),
                 ({"expected_total": 1000000}, {"total": 1000000})]
        for values, settings in cases:
            with self.subTest(values=values, settings=settings):
                result = self.execute({**PARAMS, **values}, **settings)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("refusal mutated state", result.stderr)
                self.assertNotIn("wrong native mutation", result.stderr)


@unittest.skipUnless(LUA, "Lua interpreter unavailable; real-template fixture checks")
class UnitObservationLuaTests(unittest.TestCase):
    def execute(self, *, count=75, full=True, dead=False, missing=False, type_length=0):
        fixture = '''
local scans=0
local u={GetID=function() return 1001 end,GetOwner=function() return 0 end,
 IsDead=function() return DEAD end,IsDelayedDeath=function() return false end,
 GetUnitType=function() return 13 end,GetX=function() return 4 end,GetY=function() return 5 end,
 GetDamage=function() return 0 end,MovesLeft=function() return 60 end,MaxMoves=function() return 120 end,
 GetExperienceTimes100=function() return 0 end,GetLevel=function() return 1 end,
 IsPromotionReady=function() return false end,IsOutOfAttacks=function() return false end,
 IsHasPromotion=function(_,id) return id%2==1 end}
Players={[0]={IsAlive=function() return true end,GetUnitByID=function(_,id)
 assert(id==1001);if MISSING then return nil end;return u end}}
Game={GetGameTurn=function() return 7 end};GameDefines={MOVE_DENOMINATOR=60}
local promotions=setmetatable({PROMOTION_ONE={ID=1,Type="PROMOTION_1"}}, {__call=function()
 scans=scans+1;local i=-1
 return function() i=i+2;if i<COUNT*2 then return {ID=i,Type=LENGTH>0 and string.rep("X",LENGTH) or "PROMOTION_"..i} end end
end})
GameInfo={Units={[13]={Type="UNIT_TEST"}},UnitPromotions=promotions}
'''.replace("DEAD", lua_literal(dead)).replace("MISSING", lua_literal(missing)).replace("COUNT", str(count)).replace("LENGTH", str(type_length))
        source = render(RECIPES["scenario.unit.inspect"], {"player": 0, "unit": 1001, "promotion": "PROMOTION_ONE", "promotions": full})
        checks = '''
assert(r.unit_type==13 and r.owner==0 and r.x==4 and r.y==5 and r.moves==60 and r.max_moves==120)
assert(r.promotion==true)
if FULL then
 assert(r.type=="UNIT_TEST" and r.turn==7 and r.move_denominator==60 and scans==1)
 local n=0;for k,v in pairs(r.promotions) do assert(v==true);n=n+1 end
 assert(n==COUNT,"membership incomplete")
 if COUNT>0 then assert(r.promotions["PROMOTION_"..(COUNT*2-1)]) end
else assert(r.promotions==nil and r.type==nil and scans==0) end
'''.replace("FULL", lua_literal(full)).replace("COUNT", str(count))
        program = fixture + "\nlocal r=(function()\n" + source + "\nend)()\n" + checks
        return subprocess.run([LUA, "-"], input=program, text=True, capture_output=True, timeout=5)

    def test_full_membership_exceeds_one_page_and_empty_membership_is_an_object(self):
        for count in [0, 75]:
            with self.subTest(count=count):
                result = self.execute(count=count)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_default_path_preserves_singular_promotion_and_skips_catalog_scan(self):
        result = self.execute(full=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unavailable_unit_or_oversized_membership_fails_without_truncation(self):
        for args, message in [({"dead": True}, "unit dying"), ({"missing": True}, "unit unavailable"),
                              ({"count": 2049}, "promotion response bound exceeded"),
                              ({"count": 1, "type_length": 257}, "promotion response bound exceeded")]:
            with self.subTest(args=args):
                result = self.execute(**args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)


if __name__ == "__main__":
    unittest.main()
