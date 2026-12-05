local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local w,h=Map.GetGridSize();assert(P.x<w and P.y<h,"plot out of bounds");local q=assert(Map.GetPlot(P.x,P.y),"plot unavailable")
local r=assert(GameInfo.Units[P.type],"unknown unit Type")
assert(not r.SpreadReligion and not r.FoundReligion,"religious unit setup unsupported")
assert((r.Domain=="DOMAIN_LAND" and not q:IsWater() and not q:IsMountain()) or (r.Domain=="DOMAIN_SEA" and q:IsWater()),"requires compatible land/sea plot")
assert(q:GetNumUnits()==0 and not q:IsCity(),"requires empty non-city plot")
local n=p:GetNumUnits();local u=assert(p:InitUnit(r.ID,P.x,P.y),"unit creation failed")
return {before={units=n},observe={player=P.player,unit=u:GetID()},expected={owner=P.player,unit_type=r.ID,x=P.x,y=P.y}}
