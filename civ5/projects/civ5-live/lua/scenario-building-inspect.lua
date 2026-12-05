local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local c=assert(p:GetCityByID(P.city),"city unavailable")
local r=assert(GameInfo.Buildings[P.building],"unknown building Type")
return {player=P.player,city=c:GetID(),building=r.Type,real=c:GetNumRealBuilding(r.ID),free=c:GetNumFreeBuilding(r.ID)}
