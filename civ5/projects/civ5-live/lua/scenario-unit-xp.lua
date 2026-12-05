local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local u=assert(p:GetUnitByID(P.unit),"unit unavailable");assert(not u:IsDead() and not u:IsDelayedDeath(),"unit dying")
local old={xp100=u:GetExperienceTimes100(),ready=u:IsPromotionReady()};u:SetExperienceTimes100(P.xp100)
local ready=old.ready;if P.ready~=nil then ready=P.ready;u:SetPromotionReady(ready) end
return {before=old,observe={player=P.player,unit=P.unit},expected={xp100=P.xp100,ready=ready}}
