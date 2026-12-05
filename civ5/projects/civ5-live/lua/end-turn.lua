assert(not Game.IsNetworkMultiPlayer(),"single-player instrumentation only")
local p=assert(Players[Game.GetActivePlayer()],"no active player")
assert(p:IsTurnActive(),"turn inactive")
local control=assert(GameInfoTypes.CONTROL_ENDTURN,"end-turn control unavailable")
assert(Game.CanDoControl(control),"engine cannot end turn")
local before=Game.GetGameTurn()
Game.DoControl(control)
return {requested=true, before=before, blocking=p:GetEndTurnBlockingType()}
