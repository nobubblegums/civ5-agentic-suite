-- MIT adaptation; copyright/changes/provenance: THIRD_PARTY_NOTICES.md, helper-sources.json.
local id=P.player or Game.GetActivePlayer();local p=assert(Players[id],"player unavailable")
local c=assert(p:GetCityByID(P.city),"city unavailable")
local a={};for i=0,c:GetNumCityPlots()-1 do local q=c:GetCityIndexPlot(i);if q then a[#a+1]={id=i,v=q} end end
return page(a,function(q)
 local y={};for _,k in ipairs{"FOOD","PRODUCTION","GOLD","SCIENCE","CULTURE","FAITH"} do y[k]=q:CalculateYield(YieldTypes["YIELD_"..k],false) end
 return {x=q:GetX(),y=q:GetY(),owner=q:GetOwner(),worked=c:IsWorkingPlot(q),forced=c:IsForcedWorkingPlot(q),terrain=q:GetTerrainType(),feature=q:GetFeatureType(),resource=q:GetResourceType(),resource_quantity=q:GetNumResource(),improvement=q:GetImprovementType(),yields=y}
end)
