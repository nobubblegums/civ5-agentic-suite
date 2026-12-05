"""Guarded popup routing; mocks do not validate Civ V popup effects."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from civ5_live import LiveError, Runner


class TechAwardRoutingTests(unittest.TestCase):
    def test_hidden_or_ambiguous_popup_never_receives_dismissal(self):
        for ids, probes, code in [([71], [False], 'CONTEXT_NOT_READY'),
                                   ([71, 83], [True, True], 'AMBIGUOUS_CONTEXT')]:
            with self.subTest(ids=ids):
                relay = Mock(timeout=10)
                relay.states.return_value = {'states': [
                    {'id': sid, 'name': 'TechAwardPopup'} for sid in ids]}
                relay.lua.side_effect = probes
                with self.assertRaises(LiveError) as caught:
                    Runner(relay).run('ui.tech-award.dismiss')
                self.assertEqual(caught.exception.code, code)
                self.assertTrue(all('DequeuePopup' not in call.args[0]
                                    for call in relay.lua.call_args_list))

    def test_each_action_rediscovers_context_and_observation_can_see_next_notice(self):
        relay = Mock(timeout=10)
        relay.states.side_effect = [
            {'states': [{'id': 71, 'name': 'TechAwardPopup'}]},
            {'states': [{'id': 83, 'name': 'TechAwardPopup'}]}]
        relay.lua.side_effect = [True, {'hidden_after': True},
                                 True, {'hidden': False, 'name': 'Currency'}]
        runner = Runner(relay)
        self.assertEqual(runner.run('ui.tech-award.dismiss'), {'hidden_after': True})
        # A separate observation can reveal the next notice despite the ack.
        self.assertEqual(runner.run('ui.tech-award.inspect'),
                         {'hidden': False, 'name': 'Currency'})
        calls = relay.lua.call_args_list
        self.assertEqual(calls[1].kwargs, {'state_id': 71})
        self.assertEqual(calls[3].kwargs, {'state_id': 83})
        self.assertIn('and not ContextPtr:IsHidden()', calls[1].args[0])
        self.assertNotIn('not ContextPtr:IsHidden()', calls[2].args[0])
        self.assertNotIn('not ContextPtr:IsHidden()', calls[3].args[0])
        self.assertEqual(sum('DequeuePopup' in call.args[0] for call in calls), 1)

    def test_uncertain_dismissal_is_not_replayed(self):
        relay = Mock(timeout=10)
        relay.states.return_value = {'states': [{'id': 71, 'name': 'TechAwardPopup'}]}
        relay.lua.side_effect = [True, LiveError('RELAY_UNREACHABLE', 'uncertain result')]
        with self.assertRaises(LiveError):
            Runner(relay).run('ui.tech-award.dismiss')
        self.assertEqual(relay.lua.call_count, 2)
        self.assertEqual(relay.timeout, 10)


if __name__ == '__main__':
    unittest.main()
