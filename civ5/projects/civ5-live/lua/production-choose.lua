local c=assert(p:GetCityByID(P.city),"owned city unavailable")
assert(not c:IsPuppet(),"puppet production is not a normal selection")
local info=P.kind=="building" and GameInfo.Buildings or GameInfo.Units
local row=assert(info[P.type],"unknown production Type")
local order=P.kind=="building" and OrderTypes.ORDER_CONSTRUCT or OrderTypes.ORDER_TRAIN
assert(row.Type==P.type,"full production Type required")
if P.kind=="building" then assert(c:CanConstruct(row.ID,0),"building not currently legal")
else assert(c:CanTrain(row.ID,0),"unit not currently legal") end
local before={}
for i=0,c:GetOrderQueueLength()-1 do
 local o,v=c:GetOrderFromQueue(i)
 assert(P.kind~="building" or o~=order or v~=row.ID,"building already queued")
 before[#before+1]={order=o,item=v}
end
Game.CityPushOrder(c,order,row.ID,false,false,true)
return {requested=row.Type,id=row.ID,order=order,player=id,city=c:GetID(),turn=Game.GetGameTurn(),before_queue=before}
