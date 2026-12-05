local w,h=Map.GetGridSize();assert(P.x<w and P.y<h,"plot out of bounds");local q=assert(Map.GetPlot(P.x,P.y),"plot unavailable")
assert(q:GetOwner()==-1 and not q:IsCity() and q:GetNumUnits()==0 and q:GetImprovementType()==-1 and q:GetRouteType()==-1 and not q:IsNaturalWonder(),"requires empty unowned unimproved non-wonder plot")
local n=-1
if P.resource~="NONE" then
 local r=assert(GameInfo.Resources[P.resource],"unknown resource Type")
 assert(not r.OnlyMinorCivs and r.Type~="RESOURCE_ARTIFACTS" and r.Type~="RESOURCE_HIDDEN_ARTIFACTS","special resources unsupported")
 n=r.ID;assert(P.quantity>0 and (q:GetResourceType()==n or q:CanHaveResource(n,false,false)),"resource incompatible with plot")
else assert(P.quantity==0,"removal requires quantity=0") end
local old={resource=q:GetResourceType(),quantity=q:GetNumResource()}
local r=GameInfo.Resources[old.resource]
assert(not r or (not r.OnlyMinorCivs and r.Type~="RESOURCE_ARTIFACTS" and r.Type~="RESOURCE_HIDDEN_ARTIFACTS"),"existing special resource unsupported")
if n~=-1 and n==old.resource and P.quantity~=old.quantity then q:SetResourceType(-1,0) end
q:SetResourceType(n,P.quantity);if n==-1 then q:SetNumResource(0) end
return {before=old,observe={x=P.x,y=P.y},expected={resource=n,quantity=P.quantity}}
