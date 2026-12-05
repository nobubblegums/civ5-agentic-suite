if not Game or not Players then return {ready=false} end
local id=P.player or Game.GetActivePlayer()
local p=Players[id]
if not p then return {ready=false, turn=Game.GetGameTurn()} end
local c=p:GetCapitalCity()
return {ready=true, turn=Game.GetGameTurn(), active_player=Game.GetActivePlayer(),
 pause_player=Game.GetPausePlayer(), vp_gold_api=type(p.GetGoldTimes100)=="function",
 player={id=id, gold=p:GetGold(), gold_times100=p.GetGoldTimes100 and p:GetGoldTimes100() or nil,
 alive=p:IsAlive(), human=p:IsHuman(), turn_active=p:IsTurnActive(), cities=p:GetNumCities(),
 capital=c and {id=c:GetID(), name=c:GetName()} or nil}}
