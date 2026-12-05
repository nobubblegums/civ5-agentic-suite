"""Operator command routing; engine legality is verified separately in Civ V."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from civ5_live import LiveError, MAX_LUA_BODY_BYTES, Relay, Runner, catalog, context_info, main, render
from validate import semantic_problem


class ContextLookupTests(unittest.TestCase):
    def test_lookup_and_aliases_need_no_token_host_or_relay(self):
        for name in ['CityView', 'ModdingGameSetupScreen']:
            with self.subTest(name=name), patch('civ5_live.Relay', side_effect=AssertionError('network access')):
                output = io.StringIO()
                with patch.object(sys, 'argv', ['civ5_live.py', 'context-info', name]), contextlib.redirect_stdout(output):
                    self.assertEqual(main(), 0)
                result = json.loads(output.getvalue())
                self.assertIn(result['context'], ['CityView', 'GameSetupScreen'])
                self.assertTrue(Path(result['sources'][0]['lua']['absolute_path']).is_file())

    def test_lookup_does_not_promote_interrupted_operation_to_runtime_success(self):
        actions = context_info('GameMenu')['actions']
        blocked = next(a for a in actions if 'frontend.return-menu' in a['recipes'])
        self.assertEqual(blocked['runtime']['frontend.return-menu']['status'], 'INTERRUPTED')
        self.assertIn('research-only', blocked['validation_note'])

    def test_unknown_context_is_explicit_and_has_no_fabricated_recipe(self):
        with self.assertRaises(LiveError) as caught:
            context_info('UnknownScreen')
        self.assertEqual(caught.exception.code, 'UNKNOWN_CONTEXT')


class HealthCLITests(unittest.TestCase):
    def invoke(self, args, response, expected_status=0):
        relay = Relay(host='127.0.0.1', token='test-token')
        output = io.StringIO()
        errors = io.StringIO()
        with patch.object(relay, '_request', return_value=response) as request, \
                patch('civ5_live.Relay', return_value=relay), \
                patch('civ5_live.catalog', side_effect=AssertionError('health command must not load recipes')):
            with patch.object(sys, 'argv', ['civ5_live.py', *args]), \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                self.assertEqual(main(), expected_status)
        request.assert_called_once_with('/health')
        return json.loads(output.getvalue() if expected_status == 0 else errors.getvalue())

    def test_compact_health_omits_inventory_and_diagnostics_without_mutating_response(self):
        response = {'relay': 'ok', 'backend': 'firetuner', 'bridge': {'reachable': True},
                    'log_directory': {'exists': True}, 'logs': {'lua': True},
                    'firetuner': {'connected': True, 'session_ready': True,
                                  'default_state_available': False, 'ready': False,
                                  'states': [{'id': 17, 'name': 'ModsBrowser'}],
                                  'app': 'Civ V diagnostic app string', 'last_error': None}}
        original = json.loads(json.dumps(response))
        result = self.invoke(['health', '--compact'], response)
        self.assertEqual(result, {'relay': 'ok', 'backend': 'firetuner',
                                  'firetuner': {'connected': True, 'session_ready': True,
                                                'ingame_available': False}})
        self.assertEqual(response, original)

    def test_compact_health_preserves_connection_session_and_ingame_facts(self):
        for connected, session_ready, ingame in [(False, False, False), (True, False, False),
                                                (True, True, False), (True, True, True)]:
            with self.subTest(connected=connected, session_ready=session_ready, ingame=ingame):
                response = {'relay': 'ok', 'backend': 'firetuner',
                            'firetuner': {'connected': connected, 'session_ready': session_ready,
                                          'default_state_available': ingame}}
                result = self.invoke(['health', '--compact'], response)
                self.assertEqual(result['firetuner'], {'connected': connected, 'session_ready': session_ready,
                                                       'ingame_available': ingame})

    def test_ordinary_health_preserves_complete_response(self):
        response = {'relay': 'ok', 'backend': 'firetuner', 'bridge': {'reachable': False},
                    'logs': {'lua': True}, 'log_directory': {'exists': True},
                    'firetuner': {'connected': True, 'session_ready': True,
                                  'states': [{'id': 42, 'name': 'InGame'}],
                                  'default_state_available': True, 'app': 'Civ V'}}
        self.assertEqual(self.invoke(['health'], response), response)

    def test_both_health_forms_require_firetuner_backend(self):
        for suffix in [[], ['--compact']]:
            with self.subTest(suffix=suffix):
                result = self.invoke(['health', *suffix], {'relay': 'ok', 'backend': 'vd'}, expected_status=1)
                self.assertEqual(result['error']['code'], 'WRONG_BACKEND')

    def test_compact_is_rejected_outside_health_before_relay_access(self):
        for args in [['run', 'turn.end'], ['logs', 'lua'], ['states'], ['list'],
                     ['start-modded'], ['game', 'start'], ['context-info', 'CityView']]:
            with self.subTest(args=args), patch('civ5_live.Relay') as relay, \
                    patch('civ5_live.catalog') as recipes, \
                    patch.object(sys, 'argv', ['civ5_live.py', *args, '--compact']):
                errors = io.StringIO()
                with contextlib.redirect_stderr(errors):
                    self.assertEqual(main(), 1)
                self.assertEqual(json.loads(errors.getvalue())['error']['code'], 'INVALID_PARAMETER')
                relay.assert_not_called()
                recipes.assert_not_called()


class LogCLITests(unittest.TestCase):
    def invoke(self, args, response):
        relay = Mock()
        relay.logs.return_value = response
        output = io.StringIO()
        with patch('civ5_live.Relay', return_value=relay), patch('civ5_live.catalog', side_effect=AssertionError('log command must not load recipes')):
            with patch.object(sys, 'argv', ['civ5_live.py', *args]), contextlib.redirect_stdout(output):
                self.assertEqual(main(), 0)
        return relay, json.loads(output.getvalue()), output.getvalue()

    def test_cursor_only_omits_log_body_and_extra_fields_with_zero_cursor(self):
        response = {'log': 'lua', 'cursor': 0, 'reset': False, 'text': 'large startup log\n' * 10000, 'extra': 'ignored'}
        relay, result, output = self.invoke(['logs', 'lua', '--cursor-only'], response)
        self.assertEqual(result, {'log': 'lua', 'cursor': 0, 'reset': False})
        self.assertNotIn('startup', output)
        relay.logs.assert_called_once_with('lua', None)
        relay.lua.assert_not_called()
        self.assertIn('text', response)  # Filtering does not mutate the relay result.

    def test_normal_and_incremental_log_output_remain_complete(self):
        response = {'log': 'lua', 'cursor': 85, 'reset': False, 'text': 'new content\n'}
        for suffix, cursor in [([], None), (['--cursor', '42'], 42)]:
            with self.subTest(cursor=cursor):
                relay, result, _ = self.invoke(['logs', 'lua', *suffix], response)
                self.assertEqual(result, response)
                relay.logs.assert_called_once_with('lua', cursor)

    def test_cursor_only_forwards_incremental_cursor_and_preserves_reset(self):
        relay, result, _ = self.invoke(['logs', 'lua', '--cursor', '42', '--cursor-only'],
                                       {'log': 'lua', 'cursor': 12, 'reset': True, 'text': 'recreated'})
        self.assertEqual(result, {'log': 'lua', 'cursor': 12, 'reset': True})
        relay.logs.assert_called_once_with('lua', 42)

    def test_cursor_only_is_rejected_outside_logs_before_relay_access(self):
        with patch('civ5_live.Relay') as relay, patch.object(sys, 'argv', ['civ5_live.py', 'run', 'turn.end', '--cursor-only']):
            output = io.StringIO()
            with contextlib.redirect_stderr(output):
                self.assertEqual(main(), 1)
            self.assertEqual(json.loads(output.getvalue())['error']['code'], 'INVALID_PARAMETER')
            relay.assert_not_called()


class UnitActionsParameterTests(unittest.TestCase):
    def test_both_response_modes_fit_with_maximum_id_parameters(self):
        recipe = next(r for r in catalog() if r['id'] == 'unit.actions')
        for detailed in [False, True]:
            with self.subTest(detailed=detailed):
                source = render(recipe, {'unit': 2147483647, 'after': 2147483647,
                                         'limit': 50, 'detailed': detailed})
                self.assertLessEqual(len(source.encode()), MAX_LUA_BODY_BYTES)

    def test_nonboolean_detail_mode_is_rejected_before_relay_access(self):
        from unittest.mock import Mock
        for value in ['true', 1, [], {}]:
            with self.subTest(value=value):
                relay = Mock()
                with self.assertRaises(LiveError) as caught:
                    Runner(relay).run('unit.actions', {'detailed': value})
                self.assertEqual(caught.exception.code, 'INVALID_PARAMETER')
                relay.lua.assert_not_called()


class HumanSemanticTests(unittest.TestCase):
    def test_research_choose_dispatches_once_and_independently_observes(self):
        action = {'player': 0, 'turn': 7, 'id': 2}
        observed = {'player': 0, 'turn': 7, 'current': 2, 'queue': [{'id': 2}]}
        relay = Mock()
        relay.lua.side_effect = [action, observed]
        result = Runner(relay).run('research.choose', {'tech': 'TECH_ANIMAL_HUSBANDRY'})
        self.assertEqual(result, {'action': action, 'observed': observed})
        sources = [c.args[0] for c in relay.lua.call_args_list]
        self.assertIn('Network.SendResearch', sources[0])
        self.assertIn('GetQueuePosition', sources[1])
        self.assertNotIn('PushResearch', ''.join(sources))
        self.assertNotIn('ClearResearchQueue', ''.join(sources))
        self.assertEqual(relay.lua.call_count, 2)

    def test_production_choose_waits_for_new_order_even_if_same_unit_already_queued(self):
        old = [{'order': 0, 'item': 83}]
        action = {'player': 0, 'city': 1032, 'turn': 7, 'id': 83, 'order': 0, 'before_queue': old}
        stale = {'turn': 7, 'queue': old}
        observed = {'turn': 7, 'queue': old + old}
        relay = Mock()
        relay.lua.side_effect = [action, stale, observed]
        ticks = [0]
        runner = Runner(relay, clock=lambda: ticks[0], sleep=lambda d: ticks.__setitem__(0, ticks[0] + d))
        result = runner.run('production.choose', {'city': 1032, 'kind': 'unit', 'type': 'UNIT_WARRIOR'})
        self.assertEqual(result['observed'], observed)
        sources = [c.args[0] for c in relay.lua.call_args_list]
        self.assertEqual(sum('Game.CityPushOrder' in s for s in sources), 1)
        self.assertNotIn(':PushOrder(', ''.join(sources))

    def test_uncertain_choice_write_is_not_replayed_or_replaced_by_instrumentation(self):
        for rid, params in [('research.choose', {'tech': 'TECH_POTTERY'}),
                            ('production.choose', {'city': 1032, 'kind': 'building', 'type': 'BUILDING_MONUMENT'}),
                            ('unit.found-city-action', {'unit': 1001})]:
            with self.subTest(recipe=rid):
                relay = Mock()
                relay.lua.side_effect = LiveError('FIRETUNER_TIMEOUT', 'uncertain write')
                with self.assertRaises(LiveError):
                    Runner(relay).run(rid, params)
                self.assertEqual(relay.lua.call_count, 1)

    def test_founding_verifies_sparse_unit_absence_and_later_city_page(self):
        action = {'player': 0, 'unit': 1001, 'turn': 7, 'x': 12, 'y': 13}
        city = {'id': 2064, 'owner': 0, 'x': 12, 'y': 13}
        def page(items, **extra):
            return {'schema': 1, 'player': 0, 'turn': 7, 'items': items, 'more': False, **extra}
        relay = Mock()
        relay.lua.side_effect = [action, page([{'id': 1002}]),
                                 page([{'id': 1032, 'owner': 0, 'x': 1, 'y': 1}], more=True, next_after=1032),
                                 page([city])]
        result = Runner(relay).run('unit.found-city-action', {'unit': 1001})
        self.assertEqual(result['observed'], {'city': city, 'unit_consumed': True})
        sources = [c.args[0] for c in relay.lua.call_args_list]
        self.assertIn('Game.HandleAction', sources[0])
        self.assertNotIn('PushMission', ''.join(sources))
        self.assertIn('["after"]=1000', sources[1])
        self.assertIn('["after"]=1032', sources[3])

    def test_semantics_are_required_for_mutations_and_separate_from_dispatch_policy(self):
        recipes = {r['id']: r for r in catalog()}
        for rid in ['research.choose', 'production.choose', 'unit.found-city-action', 'research.queue']:
            recipe = dict(recipes[rid])
            self.assertIsNone(semantic_problem(recipe))
            recipe.pop('action_semantics')
            self.assertIsNotNone(semantic_problem(recipe))
        recipe = dict(recipes['frontend.return-menu'])
        self.assertEqual(recipe['execution_policy'], 'research-only')
        self.assertIsNone(semantic_problem(recipe))
        recipe['action_semantics'] = 'normal'
        self.assertIsNotNone(semantic_problem(recipe))

    def test_operator_and_instrumentation_classifications_remain_distinct(self):
        recipes = {r['id']: r for r in catalog()}
        expected = {'research.queue': 'TEST_INSTRUMENTATION', 'production.queue': 'TEST_INSTRUMENTATION',
                    'unit.found-city': 'DIRECT_GAMEPLAY_API', 'turn.end': 'HUMAN_SEMANTIC',
                    'city.exit': 'HUMAN_SEMANTIC', 'turn.units-skip': 'HUMAN_SEMANTIC',
                    'research.choose': 'HUMAN_SEMANTIC', 'production.choose': 'HUMAN_SEMANTIC',
                    'unit.found-city-action': 'HUMAN_SEMANTIC'}
        for rid, semantics in expected.items():
            with self.subTest(recipe=rid):
                self.assertEqual(recipes[rid]['action_semantics'], semantics)


if __name__ == '__main__':
    unittest.main()
