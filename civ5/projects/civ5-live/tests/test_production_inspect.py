"""Execute the rendered production read against small owned-city Lua fixtures."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from civ5_live import catalog, render


LUA = shutil.which('lua5.1') or shutil.which('lua')


@unittest.skipUnless(LUA, 'Lua interpreter unavailable; these tests execute the real template')
class ProductionInspectTests(unittest.TestCase):
    def inspect(self, params, *, capital=True):
        recipe = next(r for r in catalog() if r['id'] == 'production.inspect')
        # Both city 0 and a sparse non-capital ID are owned; ID 42 is the capital.
        fixture = '''
local function city(id, building)
 return {
  GetID=function() return id end,
  GetProductionBuilding=function() return building end,
  GetOrderQueueLength=function() return 1 end,
  GetOrderFromQueue=function(_, index)
   assert(index==0, "queue indices must remain zero-based")
   return 1,building,-1,false,false
  end
 }
end
local owned={[0]=city(0,25),[91]=city(91,26)}
local capital=CAPITAL
Game={GetActivePlayer=function() return 7 end, GetGameTurn=function() return 13 end}
Players={[7]={
 GetCityByID=function(_, id) return owned[id] end,
 GetCapitalCity=function()
  assert(ALLOW_DEFAULT, "unexpected capital fallback")
  return capital
 end
}}
'''.replace('CAPITAL', 'city(42,27)' if capital else 'nil').replace(
            'ALLOW_DEFAULT', 'true' if params.get('city') is None else 'false')
        output = '''
local q=result.queue[1]
print(string.format(
 '{"player":%d,"city":%d,"turn":%d,"building":%d,"queue":[{"index":%d,"order":%d,"item":%d,"data":%d,"save":%s,"rush":%s}]}',
 result.player,result.city,result.turn,result.building,q.index,q.order,q.item,q.data,
 tostring(q.save),tostring(q.rush)))
'''
        return subprocess.run([LUA, '-'], input=fixture + '\nlocal result=(function()\n' +
                              render(recipe, params) + '\nend)()\n' + output,
                              text=True, capture_output=True, timeout=5)

    def test_omitted_city_uses_capital(self):
        result = self.inspect({})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['city'], 42)

    def test_explicit_city_uses_exact_owned_city_including_zero(self):
        for city in [0, 91]:
            with self.subTest(city=city):
                result = self.inspect({'player': 7, 'city': city})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)['city'], city)

    def test_unavailable_explicit_city_fails_without_calling_capital(self):
        # A capital exists, so the old fallback would conceal this stale/foreign ID.
        result = self.inspect({'city': 999})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('requested owned city unavailable', result.stderr)
        self.assertNotIn('unexpected capital fallback', result.stderr)
        self.assertEqual(result.stdout, '')

    def test_result_retains_player_city_turn_and_queue_identity(self):
        result = self.inspect({'player': 7, 'city': 91})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            'player': 7, 'city': 91, 'turn': 13, 'building': 26,
            'queue': [{'index': 0, 'order': 1, 'item': 26,
                       'data': -1, 'save': False, 'rush': False}]})

    def test_omitted_city_without_capital_fails_clearly(self):
        result = self.inspect({}, capital=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('capital unavailable', result.stderr)


if __name__ == '__main__':
    unittest.main()
