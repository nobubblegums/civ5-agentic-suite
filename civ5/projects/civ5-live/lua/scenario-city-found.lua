local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local w,h=Map.GetGridSize();assert(P.x<w and P.y<h,"plot out of bounds");local q=assert(Map.GetPlot(P.x,P.y),"plot unavailable")
assert(q:GetNumUnits()==0 and not q:IsCity(),"requires empty non-city plot")
assert(p:CanFound(P.x,P.y),"site cannot be founded")
local n=p:GetNumCities();local c=assert(p:InitCity(P.x,P.y,true,true),"city creation failed")
return {before={cities=n},observe={player=P.player,city=c:GetID()},expected={owner=P.player,x=P.x,y=P.y}}
