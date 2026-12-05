local id=P.player or Game.GetActivePlayer()
assert(id==Game.GetActivePlayer(),"active player observation required")
local p=assert(Players[id],"player unavailable")
local c=assert(p:GetCityByID(P.city),"requested owned city unavailable")
local q={}
for i=0,c:GetOrderQueueLength()-1 do
 local o,v,d,s,r=c:GetOrderFromQueue(i)
 q[#q+1]={index=i,order=o,item=v,data=d,save=s,rush=r}
end
local b=p:GetEndTurnBlockingType()
local name="UNKNOWN_ENDTURN_BLOCKING_TYPE"
for k,v in pairs(EndTurnBlockingTypes) do if v==b and k~="NUM_ENDTURN_BLOCKING_TYPES" then name=k;break end end
return {player=id,city=c:GetID(),turn=Game.GetGameTurn(),enabled=c:IsProductionAutomated(),is_production=c:IsProduction(),queue=q,blocking_type=b,blocking_name=name,notification_index=p:GetEndTurnBlockingNotificationIndex(),can_end=Game.CanDoControl(GameInfoTypes.CONTROL_ENDTURN),ui_can_end=UI.CanEndTurn()}
