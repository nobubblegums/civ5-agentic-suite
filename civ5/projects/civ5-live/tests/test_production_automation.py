"""Governor task safety and separate verification; no Civ V runtime claims."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from civ5_live import LiveError, Runner, catalog, render


LUA = shutil.which('lua5.1') or shutil.which('lua')
RECIPES = {r['id']: r for r in catalog()}
ORDER = {'index': 0, 'order': 1, 'item': 137, 'data': -1,
         'save': False, 'rush': False}


class AutomationVerificationTests(unittest.TestCase):
    def runner(self, relay):
        ticks = [0]
        return Runner(relay, clock=lambda: ticks[0],
                      sleep=lambda d: ticks.__setitem__(0, ticks[0] + d))

    def action(self, queue=None, enabled=True):
        return {'player': 0, 'city': 1161, 'turn': 115, 'enabled': enabled,
                'before_enabled': not enabled, 'before_queue': queue or []}

    def observed(self, **extra):
        return {'player': 0, 'city': 1161, 'turn': 115, 'enabled': True,
                'is_production': True, 'queue': [ORDER],
                'blocking_name': 'ENDTURN_BLOCKING_PRODUCTION', 'can_end': False,
                **extra}

    def test_async_task_is_sent_once_and_queue_and_flag_are_independently_read(self):
        action = self.action()
        stale = self.observed(enabled=False, queue={}, is_production=False)
        observed = self.observed()
        relay = Mock()
        relay.lua.side_effect = [action, stale, observed]
        result = self.runner(relay).run('production.automation',
                                       {'city': 1161, 'enabled': True})
        self.assertEqual(result, {'action': action, 'observed': observed})
        sources = [call.args[0] for call in relay.lua.call_args_list]
        self.assertEqual(sum('Network.SendDoTask(' in s for s in sources), 1)
        self.assertIn('c:IsProductionAutomated()', sources[-1])
        self.assertEqual(result['observed']['blocking_name'], 'ENDTURN_BLOCKING_PRODUCTION')

    def test_changed_existing_queue_or_wrong_target_or_empty_production_is_not_success(self):
        cases = [self.observed(queue=[{**ORDER, 'item': 25}]),
                 self.observed(city=1043), self.observed(player=1),
                 self.observed(turn=116), self.observed(enabled=False),
                 self.observed(queue={}), self.observed(is_production=False)]
        for observed in cases:
            with self.subTest(observed=observed):
                action = self.action([ORDER])
                relay = Mock()
                relay.lua.side_effect = lambda source, **_: (
                    action if 'Network.SendDoTask(' in source else dict(observed))
                with self.assertRaises(LiveError) as caught:
                    self.runner(relay).run('production.automation',
                                           {'city': 1161, 'enabled': True})
                self.assertEqual(caught.exception.code, 'WAIT_TIMEOUT')
                self.assertEqual(sum('Network.SendDoTask(' in c.args[0]
                                     for c in relay.lua.call_args_list), 1)

    def test_disabling_preserves_queue_without_claiming_to_undo_governor_choice(self):
        action = self.action([ORDER], enabled=False)
        observed = self.observed(enabled=False)
        relay = Mock()
        relay.lua.side_effect = [action, observed]
        self.assertEqual(self.runner(relay).run('production.automation',
                         {'city': 1161, 'enabled': False})['observed'], observed)

    def test_uncertain_write_is_not_replayed(self):
        relay = Mock()
        relay.lua.side_effect = LiveError('FIRETUNER_TIMEOUT', 'uncertain write')
        with self.assertRaises(LiveError):
            self.runner(relay).run('production.automation',
                                   {'city': 1161, 'enabled': True})
        self.assertEqual(relay.lua.call_count, 1)

    def test_parameters_are_explicit_and_boolean_before_relay_access(self):
        for params in [{}, {'city': 1161}, {'enabled': True},
                       {'city': 1161, 'enabled': 1},
                       {'city': 1161, 'enabled': 'true'}]:
            with self.subTest(params=params):
                relay = Mock()
                with self.assertRaises(LiveError) as caught:
                    self.runner(relay).run('production.automation', params)
                self.assertEqual(caught.exception.code, 'INVALID_PARAMETER')
                relay.lua.assert_not_called()


@unittest.skipUnless(LUA, 'Lua interpreter unavailable')
class AutomationLuaTests(unittest.TestCase):
    def execute(self, *, owned=True, puppet=False, automated=False, empty=False,
                active=True, paused=False, network=False):
        fixture = '''
local sent=0
local c={GetID=function() return 1161 end,
 IsPuppet=function() return {{PUPPET}} end,
 IsProductionAutomated=function() return {{AUTOMATED}} end,
 GetOrderQueueLength=function() return {{LENGTH}} end,
 GetOrderFromQueue=function() return 1,137,-1,false,false end}
Game={GetActivePlayer=function() return 0 end,GetGameTurn=function() return 115 end,
 IsNetworkMultiPlayer=function() return {{NETWORK}} end,GetPausePlayer=function() return {{PAUSE}} end}
Players={[0]={GetCityByID=function(_,id) assert(id==1161); return {{OWNED}} and c or nil end,
 IsAlive=function() return true end,IsHuman=function() return true end,
 IsTurnActive=function() return {{ACTIVE}} end}}
TaskTypes={TASK_SET_AUTOMATED_PRODUCTION=9}
Network={SendDoTask=function(city,task,d1,d2,enabled,alt,shift,ctrl)
 assert(city==1161 and task==9 and d1==-1 and d2==-1 and enabled==true)
 assert(alt==false and shift==false and ctrl==false, "queue-clearing modifier set")
 sent=sent+1
end}
'''
        replacements = {'PUPPET': puppet, 'AUTOMATED': automated, 'OWNED': owned,
                        'ACTIVE': active, 'NETWORK': network}
        for key, value in replacements.items():
            fixture = fixture.replace('{{' + key + '}}', str(value).lower())
        fixture = fixture.replace('{{LENGTH}}', '0' if empty else '1').replace(
            '{{PAUSE}}', '0' if paused else '-1')
        source = render(RECIPES['production.automation'],
                        {'city': 1161, 'enabled': True})
        trailer = '''
local ok,result=pcall(function()
SOURCE
end)
if not ok then assert(sent==0, "rejected operation dispatched"); error(result) end
assert(sent==1 and result.city==1161)
print("ok")
'''.replace('SOURCE', source)
        return subprocess.run([LUA, '-'], input=fixture+trailer, text=True,
                              capture_output=True, timeout=5)

    def test_task_targets_exact_city_without_clearing_existing_queue(self):
        result = self.execute()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'ok')

    def test_unsafe_targets_and_inactive_game_are_refused_before_dispatch(self):
        for params, message in [({'owned': False}, 'owned city unavailable'),
                                ({'puppet': True}, 'puppet'),
                                ({'active': False}, 'active human turn'),
                                ({'paused': True}, 'unpaused single-player'),
                                ({'network': True}, 'unpaused single-player'),
                                ({'automated': True, 'empty': True}, 'already enabled')]:
            with self.subTest(params=params):
                result = self.execute(**params)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertNotIn('rejected operation dispatched', result.stderr)


if __name__ == '__main__':
    unittest.main()
