local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local c=assert(p:GetCityByID(P.city),"city unavailable")
return {player=P.player,city=c:GetID(),owner=c:GetOwner(),x=c:GetX(),y=c:GetY(),population=c:GetPopulation(),damage=c:GetDamage()}
