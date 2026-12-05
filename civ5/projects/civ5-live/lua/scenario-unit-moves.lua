local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local u=assert(p:GetUnitByID(P.unit),"unit unavailable");assert(not u:IsDead() and not u:IsDelayedDeath(),"unit dying")
local old=u:MovesLeft();local n=u:MaxMoves();u:SetMoves(n)
return {before={moves=old},observe={player=P.player,unit=P.unit},expected={moves=n}}
