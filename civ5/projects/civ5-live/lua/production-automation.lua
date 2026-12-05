local c=assert(p:GetCityByID(P.city),"owned city unavailable")
assert(not c:IsPuppet(),"puppet production is not a normal selection")
assert(Network.SendDoTask and TaskTypes.TASK_SET_AUTOMATED_PRODUCTION,"production automation task unavailable")
local before={}
for i=0,c:GetOrderQueueLength()-1 do
 local o,v,d,s,r=c:GetOrderFromQueue(i)
 before[#before+1]={index=i,order=o,item=v,data=d,save=s,rush=r}
end
local automated=c:IsProductionAutomated()
assert(not (P.enabled and automated and #before==0),"automation already enabled without production; inspect before changing state")
Network.SendDoTask(c:GetID(),TaskTypes.TASK_SET_AUTOMATED_PRODUCTION,-1,-1,P.enabled,false,false,false)
return {player=id,city=c:GetID(),turn=Game.GetGameTurn(),enabled=P.enabled,before_enabled=automated,before_queue=before}
