"""Bounded diplomacy callbacks: real Lua templates and mocked relay orchestration."""
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from civ5_live import LiveError, MAX_LUA_BODY_BYTES, Runner, lua_literal

LUA = shutil.which("lua5.1") or shutil.which("lua")
GUARDS = {"player": 0, "turn": 107, "title": "Leader - Civilization", "message": "Fantastic."}
RENEWAL = "Our people have grown close over the years. It would be a shame to see this relationship decay. Shall we renew our Declaration of Friendship?"


def states(name="DiscussionDialog", ids=(247,)):
    return {"states": [{"id": sid, "name": name} for sid in ids]}


class InterruptionRunnerTests(unittest.TestCase):
    def test_fresh_context_and_independent_read_after_back(self):
        relay = Mock(timeout=10)
        relay.states.side_effect = [states(), states(ids=(351,))]
        action = {"observe": {}, "expected": {"hidden": True}}
        observed = {"hidden": True, "kind": "none"}
        relay.lua.side_effect = [True, action, True, observed]
        result = Runner(relay).run("ui.discussion.resolve", {**GUARDS, "action": "back"})
        self.assertEqual(result, {"action": action, "observed": observed})
        self.assertEqual([c.kwargs["state_id"] for c in relay.lua.call_args_list], [247, 247, 351, 351])
        self.assertIn("not ContextPtr:IsHidden()", relay.lua.call_args_list[1].args[0])
        self.assertIn("OnBack()", relay.lua.call_args_list[1].args[0])
        self.assertNotIn("OnBack()", relay.lua.call_args_list[3].args[0])
        self.assertEqual(relay.timeout, 10)

    def test_decline_verifies_acknowledgement_for_same_identity(self):
        target = {"kind": "ack", "title": GUARDS["title"], "turn": 107, "player": 0}
        relay = Mock(timeout=10)
        relay.states.return_value = states()
        relay.lua.side_effect = [True, {"observe": {}, "expected": target}, True, target]
        result = Runner(relay).run("ui.discussion.resolve", {**GUARDS, "action": "decline", "authorize_decline": True})
        self.assertEqual(result["observed"], target)
        self.assertIn("OnButton2()", relay.lua.call_args_list[1].args[0])
        self.assertNotIn("OnButton1()", relay.lua.call_args_list[1].args[0])

    def test_authorization_and_unknown_actions_fail_before_context_access(self):
        for params, code in [({**GUARDS, "action": "decline"}, "UI_AUTHORIZATION_REQUIRED"),
                              ({**GUARDS, "action": "decline", "authorize_decline": False}, "UI_AUTHORIZATION_REQUIRED"),
                              ({**GUARDS, "action": "decline", "authorize_decline": 1}, "INVALID_PARAMETER"),
                              ({**GUARDS, "action": "accept", "authorize_decline": True}, "INVALID_PARAMETER"),
                              ({**GUARDS, "action": "OnButton1"}, "INVALID_PARAMETER"),
                              ({**GUARDS, "action": "back", "force": True}, "INVALID_PARAMETER")]:
            with self.subTest(params=params):
                relay = Mock()
                with self.assertRaises(LiveError) as caught:
                    Runner(relay).run("ui.discussion.resolve", params)
                self.assertEqual(caught.exception.code, code)
                self.assertEqual(relay.mock_calls, [])

    def test_absent_hidden_and_ambiguous_contexts_never_dispatch(self):
        for context_list, probes, code in [(states(ids=()), [], "CONTEXT_NOT_READY"),
                                           (states(), [False], "CONTEXT_NOT_READY"),
                                           (states(ids=(247, 351)), [True, True], "AMBIGUOUS_CONTEXT")]:
            with self.subTest(code=code):
                relay = Mock(timeout=10)
                relay.states.return_value = context_list
                relay.lua.side_effect = probes
                with self.assertRaises(LiveError) as caught:
                    Runner(relay).run("ui.discussion.resolve", {**GUARDS, "action": "back"})
                self.assertEqual(caught.exception.code, code)
                self.assertFalse(any("OnBack()" in c.args[0] for c in relay.lua.call_args_list))

    def test_disappearance_after_probe_and_uncertain_dispatch_never_replay(self):
        for code in ["LUA_EXECUTION_ERROR", "FIRETUNER_STATE_NOT_FOUND", "FIRETUNER_TIMEOUT", "RELAY_UNREACHABLE"]:
            with self.subTest(code=code):
                relay = Mock(timeout=10)
                relay.states.return_value = states()
                relay.lua.side_effect = [True, LiveError(code, "context changed or reply lost")]
                runner = Runner(relay)
                with self.assertRaises(LiveError) as caught:
                    runner.run("ui.discussion.resolve", {**GUARDS, "action": "back"})
                self.assertEqual(caught.exception.code, code)
                self.assertEqual(relay.lua.call_count, 2)
                self.assertEqual(relay.states.call_count, 1)
                self.assertEqual(runner.trace[-1]["status"], "error")

    def test_failed_or_unavailable_postcondition_preserves_acknowledgement(self):
        for reply, code in [({"hidden": False, "kind": "friendship"}, "UI_VERIFICATION_FAILED"),
                             ({"hidden": 1}, "UI_VERIFICATION_FAILED"),
                             (None, "UI_VERIFICATION_FAILED"),
                             (LiveError("FIRETUNER_TIMEOUT", "read lost"), "UI_OBSERVATION_FAILED")]:
            with self.subTest(code=code, reply=reply):
                action = {"observe": {}, "expected": {"hidden": True}}
                relay = Mock(timeout=10)
                relay.states.return_value = states()
                relay.lua.side_effect = [True, action, True, reply]
                runner = Runner(relay)
                with self.assertRaises(LiveError) as caught:
                    runner.run("ui.discussion.resolve", {**GUARDS, "action": "back"})
                self.assertEqual(caught.exception.code, code)
                self.assertEqual(caught.exception.details["action"], action)
                self.assertEqual(runner.trace[0]["status"], "acknowledged")
                self.assertEqual(sum("OnBack()" in c.args[0] for c in relay.lua.call_args_list), 1)

    def test_unverifiable_acknowledgement_stops_without_followup_or_replay(self):
        for reply in [None, {}, {"observe": {}, "expected": {}}]:
            with self.subTest(reply=reply):
                relay = Mock(timeout=10)
                relay.states.return_value = states()
                relay.lua.side_effect = [True, reply]
                with self.assertRaises(LiveError) as caught:
                    Runner(relay).run("ui.discussion.resolve", {**GUARDS, "action": "back"})
                self.assertEqual(caught.exception.code, "UI_INVALID_RESULT")
                self.assertEqual(caught.exception.details["action"], reply)
                self.assertEqual(relay.lua.call_count, 2)

    def test_leader_close_verifies_both_hidden_and_root_flag(self):
        action = {"observe": {}, "expected": {"hidden": True, "root_up": False}}
        for root_up in [False, True]:
            with self.subTest(root_up=root_up):
                relay = Mock(timeout=10)
                relay.states.return_value = states("LeaderHeadRoot")
                relay.lua.side_effect = [True, action, True, {"hidden": True, "root_up": root_up}]
                runner = Runner(relay)
                if root_up:
                    with self.assertRaises(LiveError) as caught:
                        runner.run("ui.leader.close", GUARDS)
                    self.assertEqual(caught.exception.code, "UI_VERIFICATION_FAILED")
                else:
                    self.assertFalse(runner.run("ui.leader.close", GUARDS)["observed"]["root_up"])

    def test_batch_accepts_verified_handlers_and_stops_after_unverifiable_action(self):
        relay = Mock(timeout=10)
        relay.states.return_value = states()
        relay.lua.side_effect = [True, {"observe": {}, "expected": {"hidden": True}}, True, {"hidden": False}]
        result = Runner(relay).run_batch([{"recipe": "ui.discussion.resolve", "params": {**GUARDS, "action": "back"}},
                                         {"recipe": "turn"}])
        self.assertEqual(result["phase"], "execution")
        self.assertEqual(result["completed"], [])
        self.assertEqual(result["failed_step"]["index"], 1)
        self.assertEqual(result["error"]["code"], "UI_VERIFICATION_FAILED")
        self.assertEqual(relay.lua.call_count, 4)

    def test_batch_rejects_later_unauthorized_decline_before_any_dispatch(self):
        relay = Mock()
        result = Runner(relay).run_batch([{"recipe": "ui.leader.close", "params": GUARDS},
                                         {"recipe": "ui.discussion.resolve", "params": {**GUARDS, "action": "decline"}}])
        self.assertEqual(result["error"]["code"], "UI_AUTHORIZATION_REQUIRED")
        self.assertEqual(result["failed_step"]["index"], 2)
        self.assertEqual(relay.mock_calls, [])

    def test_batch_completes_ui_actions_and_reads_turn_without_replaying_end_turn(self):
        relay = Mock(timeout=10)
        relay.states.side_effect = [states(), states(ids=(351,)), states("LeaderHeadRoot"), states("LeaderHeadRoot", (353,))]
        relay.lua.side_effect = [True, {"observe": {}, "expected": {"hidden": True}}, True, {"hidden": True},
                                 True, {"observe": {}, "expected": {"hidden": True, "root_up": False}},
                                 True, {"hidden": True, "root_up": False}, {"turn": 108}]
        result = Runner(relay).run_batch([
            {"recipe": "ui.discussion.resolve", "params": {**GUARDS, "action": "back"}},
            {"recipe": "ui.leader.close", "params": GUARDS}, {"recipe": "turn"}])
        self.assertTrue(result["success"])
        self.assertEqual(len(result["completed"]), 3)
        self.assertEqual(result["completed"][2]["result"], {"turn": 108})
        self.assertEqual(relay.lua.call_count, 9)

    def test_long_guard_text_fails_before_relay_and_observed_renewal_fits(self):
        runner = Runner(Mock())
        params = {**GUARDS, "message": RENEWAL, "action": "decline", "authorize_decline": True}
        self.assertLessEqual(len(runner.prepare("ui.discussion.resolve", params)[1].encode()), MAX_LUA_BODY_BYTES)
        with self.assertRaises(LiveError) as caught:
            runner.run("ui.discussion.resolve", {**params, "title": "X" * 256, "message": "Y" * 256})
        self.assertEqual(caught.exception.code, "SCRIPT_TOO_LARGE")
        self.assertEqual(runner.relay.mock_calls, [])


@unittest.skipUnless(LUA, "Lua 5.1 interpreter unavailable")
class InterruptionLuaTests(unittest.TestCase):
    def execute(self, recipe, params=None, checks="", *, dialog="DiscussionDialog", mode="friendship", **changes):
        cfg = {"context": dialog, "mode": mode, "hidden": False, "title": GUARDS["title"],
               "message": GUARDS["message"], "turn": 107, "player": 0, "network": False,
               "war": False, "denounce": False, "panel": False, "disabled": False,
               "wrong_label": False, "extra": False, "root_up": True, "options_hidden": False,
               "discussion_visible": False, "trade_visible": False, "missing_child": False, **changes}
        fixture = "local S={" + ",".join(k + "=" + lua_literal(v) for k, v in cfg.items()) + "}\n" + '''
local calls={}
local function control(hidden,disabled,text)
 return {IsHidden=function() return hidden end,IsDisabled=function() return disabled or false end,
 GetText=function() return text end}
end
Game={GetGameTurn=function() return S.turn end,GetActivePlayer=function() return S.player end,
 IsNetworkMultiPlayer=function() return S.network end}
UI={GetLeaderHeadRootUp=function() return S.root_up end}
ContextPtr={GetID=function() return S.context end,IsHidden=function() return S.hidden end,
 LookUpControl=function(_,path)
  if S.missing_child then return nil end
  if path=="/LeaderHeadRoot/DiscussionDialog" then return control(not S.discussion_visible) end
  if path=="/LeaderHeadRoot/DiploTrade" then return control(not S.trade_visible) end
  error("unrecognized child path")
 end}
local yes="TXT_KEY_DIPLO_DISCUSS_YES_WORK_TOGETHER"
local no="TXT_KEY_DIPLO_DISCUSS_NO_GO_IT_ALONE"
Locale={ConvertTextKey=function(key) if key==yes then return "Oui" elseif key==no then return "Non" end;error("wrong localization key") end}
Controls={BackButton=control(S.mode=="friendship",S.disabled),
 TitleText=control(false,false,S.title),LeaderSpeech=control(false,false,S.message),
 WarConfirm=control(not S.war),DenounceConfirm=control(not S.denounce),LeaderPanel=control(not S.panel),
 RootOptions=control(S.options_hidden)}
for i=1,11 do
 local visible=(S.mode=="friendship" and i<=2) or (S.extra and i==11) or (S.mode=="unknown" and i==1)
 Controls["Button"..i]=control(not visible,S.disabled)
 Controls["Button"..i.."Label"]=control(false,false,i==1 and (S.wrong_label and "Other" or "Oui") or "Non")
end
function OnButton1() error("accept must never be selected") end
function OnButton2() calls[#calls+1]="decline" end
function OnBack(force) assert(force==nil,"forced Back forbidden");calls[#calls+1]="back" end
function OnReturn() calls[#calls+1]="goodbye" end
'''
        source = Runner(None).prepare(recipe, params or {})[1]
        program = fixture + "\nlocal ok,r=pcall(function()\n" + source + "\nend)\n" + '''
if not ok then assert(#calls==0,"refused after mutation");error(r) end
''' + checks + '\nprint("ok")\n'
        return subprocess.run([LUA, "-"], input=program, text=True, capture_output=True, timeout=5)

    def assert_ok(self, *args, **kwargs):
        result = self.execute(*args, **kwargs)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "ok")

    def assert_refused(self, *args, **kwargs):
        result = self.execute(*args, **kwargs)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("refused after mutation", result.stderr)
        self.assertNotIn("accept must never", result.stderr)

    def test_recognition_uses_localized_choices_and_lists_only_authorized_decline(self):
        self.assert_ok("ui.discussion.inspect", checks='''
assert(r.kind=="friendship" and #r.choices==2)
assert(r.choices[1].text=="Oui" and r.choices[2].text=="Non")
assert(r.actions.decline.callback=="OnButton2" and r.actions.decline.requires_authorization)
assert(r.actions.back==nil and r.actions.accept==nil and #calls==0)
''')

    def test_unknown_hidden_disabled_and_overlay_cases_advertise_no_actions(self):
        for cfg in [{"mode": "unknown"}, {"wrong_label": True}, {"extra": True},
                    {"disabled": True}, {"war": True}, {"denounce": True}, {"panel": True}]:
            with self.subTest(cfg=cfg):
                self.assert_ok("ui.discussion.inspect", checks='assert(r.kind=="unsupported" and next(r.actions)==nil and #calls==0)', **cfg)
        self.assert_ok("ui.discussion.inspect", hidden=True, checks='assert(r.kind=="none" and next(r.actions)==nil)')

    def test_decline_calls_only_button2_and_requests_independent_acknowledgement(self):
        params = {**GUARDS, "action": "decline", "authorize_decline": True}
        self.assert_ok("ui.discussion.resolve", params, checks='''
assert(#calls==1 and calls[1]=="decline")
assert(r.expected.kind=="ack" and r.expected.title==S.title and r.expected.turn==107 and r.expected.player==0)
''')

    def test_back_is_only_for_button_free_acknowledgement_and_never_forced(self):
        params = {**GUARDS, "action": "back"}
        self.assert_ok("ui.discussion.inspect", mode="ack", checks='assert(r.kind=="ack" and r.actions.back.callback=="OnBack")')
        self.assert_ok("ui.discussion.resolve", params, mode="ack", checks='assert(#calls==1 and calls[1]=="back" and r.expected.hidden)')
        self.assert_refused("ui.discussion.resolve", params, mode="friendship")
        self.assert_refused("ui.discussion.resolve", params, mode="unknown")

    def test_changed_identity_choices_or_visibility_refuse_despite_previous_inspection(self):
        params = {**GUARDS, "action": "decline", "authorize_decline": True}
        for cfg in [{"context": "OtherDialog"}, {"hidden": True}, {"title": "Other leader"},
                    {"message": "A different question"}, {"turn": 108}, {"player": 1},
                    {"network": True}, {"wrong_label": True}, {"extra": True},
                    {"disabled": True}, {"war": True}, {"denounce": True}, {"panel": True}]:
            with self.subTest(cfg=cfg):
                self.assert_refused("ui.discussion.resolve", params, **cfg)

    def test_root_goodbye_uses_normal_callback_and_observes_root_flag(self):
        self.assert_ok("ui.leader.inspect", dialog="LeaderHeadRoot", mode="ack", checks='assert(r.kind=="leader-root" and r.actions.goodbye.callback=="OnReturn")')
        self.assert_ok("ui.leader.close", GUARDS, dialog="LeaderHeadRoot", mode="ack", checks='assert(#calls==1 and calls[1]=="goodbye" and r.expected.hidden and r.expected.root_up==false)')

    def test_root_does_not_bypass_discussion_trade_confirmation_or_stale_identity(self):
        for cfg in [{"discussion_visible": True}, {"trade_visible": True}, {"war": True},
                    {"options_hidden": True}, {"disabled": True}, {"root_up": False},
                    {"hidden": True}, {"missing_child": True}, {"title": "Other leader"},
                    {"message": "Changed"}, {"player": 1}, {"turn": 108}, {"network": True}]:
            with self.subTest(cfg=cfg):
                self.assert_refused("ui.leader.close", GUARDS, dialog="LeaderHeadRoot", mode="ack", **cfg)


if __name__ == "__main__":
    unittest.main()
