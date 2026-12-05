local id=P.player or Game.GetActivePlayer()
local p=assert(Players[id],"player unavailable")
local c
if P.city~=nil then
 c=assert(p:GetCityByID(P.city),"requested owned city unavailable")
else
 c=assert(p:GetCapitalCity(),"capital unavailable")
end
local q={}
for i=0,c:GetOrderQueueLength()-1 do
 local order,item,data,save,rush=c:GetOrderFromQueue(i)
 q[#q+1]={index=i, order=order, item=item, data=data, save=save, rush=rush}
end
return {player=id, city=c:GetID(), turn=Game.GetGameTurn(), building=c:GetProductionBuilding(), queue=q}
