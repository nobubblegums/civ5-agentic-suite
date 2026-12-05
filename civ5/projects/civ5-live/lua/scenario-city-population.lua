local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local c=assert(p:GetCityByID(P.city),"city unavailable")
local old=c:GetPopulation();c:SetPopulation(P.count,true)
return {before={population=old},observe={player=P.player,city=P.city},expected={population=P.count}}
