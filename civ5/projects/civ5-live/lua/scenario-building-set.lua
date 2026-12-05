local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local c=assert(p:GetCityByID(P.city),"city unavailable")
local r=assert(GameInfo.Buildings[P.building],"unknown building Type")
local old={real=c:GetNumRealBuilding(r.ID),free=c:GetNumFreeBuilding(r.ID)}
if P.kind=="real" then c:SetNumRealBuilding(r.ID,P.count,true) else c:SetNumFreeBuilding(r.ID,P.count,false,false) end
return {before=old,observe={player=P.player,city=P.city,building=r.Type},expected={[P.kind]=P.count}}
