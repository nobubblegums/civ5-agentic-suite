local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local c=assert(p:GetCityByID(P.city),"city unavailable")
local old=c:GetDamage();c:SetDamage(0)
return {before={damage=old},observe={player=P.player,city=P.city},expected={damage=0}}
