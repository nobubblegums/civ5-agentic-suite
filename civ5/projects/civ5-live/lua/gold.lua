local id=P.player or Game.GetActivePlayer()
local p=assert(Players[id],"player unavailable")
return {player=id, turn=Game.GetGameTurn(), gold=p:GetGold(), gold_times100=p:GetGoldTimes100()}
