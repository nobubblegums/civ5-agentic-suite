local w,h=Map.GetGridSize();assert(P.x<w and P.y<h,"plot out of bounds");local q=assert(Map.GetPlot(P.x,P.y),"plot unavailable")
assert(q:GetOwner()==-1 and not q:IsCity() and q:GetNumUnits()==0 and q:GetImprovementType()==-1 and q:GetRouteType()==-1 and not q:IsNaturalWonder(),"requires empty unowned unimproved non-wonder plot")
local r=assert(GameInfo.Terrains[P.terrain],"unknown terrain Type")
assert(q:GetFeatureType()==-1 and q:GetResourceType()==-1,"requires feature/resource-free plot")
assert((r.Water==true or r.Water==1)==q:IsWater(),"land/water conversion unsupported")
local old={terrain=q:GetTerrainType(),plot_type=q:GetPlotType()};q:SetTerrainType(r.ID,true,true)
return {before=old,observe={x=P.x,y=P.y},expected={terrain=r.ID,plot_type=old.plot_type}}
