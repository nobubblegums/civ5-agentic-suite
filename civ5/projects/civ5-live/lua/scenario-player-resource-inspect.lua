local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local r=assert(GameInfo.Resources[P.resource],"unknown resource Type")
assert(r.Type==P.resource and r.ID>=0,"full resource Type required")
return {player=P.player,turn=Game.GetGameTurn(),resource=r.Type,resource_id=r.ID,total=p:GetNumResourceTotal(r.ID,true),used=p:GetNumResourceUsed(r.ID),available=p:GetNumResourceAvailable(r.ID,true)}
