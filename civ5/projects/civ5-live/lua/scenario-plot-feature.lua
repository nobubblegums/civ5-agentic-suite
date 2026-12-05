local w,h=Map.GetGridSize();assert(P.x<w and P.y<h,"plot out of bounds");local q=assert(Map.GetPlot(P.x,P.y),"plot unavailable")
assert(q:GetOwner()==-1 and not q:IsCity() and q:GetNumUnits()==0 and q:GetImprovementType()==-1 and q:GetRouteType()==-1 and not q:IsNaturalWonder(),"requires empty unowned unimproved non-wonder plot")
local n=-1
if P.feature~="NONE" then
 local r=assert(GameInfo.Features[P.feature],"unknown feature Type")
 assert(not r.NaturalWonder and not r.PseudoNaturalWonder,"natural wonders unsupported")
 n=r.ID;assert(q:GetFeatureType()==n or q:CanHaveFeature(n),"feature incompatible with plot")
end
assert(q:GetResourceType()==-1,"requires resource-free plot")
local r=GameInfo.Features[q:GetFeatureType()];assert(not r or not r.PseudoNaturalWonder,"existing pseudo-wonder unsupported")
assert(n~=-1 or not (q:IsRiver() and q:GetTerrainType()==GameInfo.Terrains.TERRAIN_DESERT.ID),"river desert forces flood plains")
local old=q:GetFeatureType();q:SetFeatureType(n)
return {before={feature=old},observe={x=P.x,y=P.y},expected={feature=n}}
