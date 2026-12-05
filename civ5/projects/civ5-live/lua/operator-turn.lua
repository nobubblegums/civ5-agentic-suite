local id=Game.GetActivePlayer()
local p=assert(Players[id],"active player unavailable")
assert(not Game.IsNetworkMultiPlayer() and Game.GetPausePlayer()==-1,"unpaused single-player required")
assert(p:IsAlive() and p:IsHuman() and p:IsTurnActive(),"active human turn required")
