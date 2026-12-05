-- MIT adaptation; copyright/changes/provenance: THIRD_PARTY_NOTICES.md, helper-sources.json.
local id=P.player or Game.GetActivePlayer();local p=assert(Players[id],"player unavailable")
local c=assert(p:GetCityByID(P.city),"city unavailable")
local a={};for r in GameInfo.Buildings() do if c:GetNumRealBuilding(r.ID)>0 or c:GetNumFreeBuilding(r.ID)>0 then a[#a+1]={id=r.ID,v=r} end end
return page(a,function(r)return {type=r.Type,class=r.BuildingClass,real=c:GetNumRealBuilding(r.ID),free=c:GetNumFreeBuilding(r.ID)} end)
