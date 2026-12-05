-- MIT adaptation; copyright/changes/provenance: THIRD_PARTY_NOTICES.md, helper-sources.json.
local id=P.player or Game.GetActivePlayer();local p=assert(Players[id],"player unavailable")
local c=assert(p:GetCityByID(P.city),"city unavailable")
local y={};for _,k in ipairs{"FOOD","PRODUCTION","GOLD","SCIENCE","CULTURE","FAITH"} do y[k]=c:GetYieldRateTimes100(YieldTypes["YIELD_"..k],false,false) end
local t=c:GetProductionTurnsLeft()
return {schema=1,turn=Game.GetGameTurn(),player=id,city=c:GetID(),owner=c:GetOwner(),name=c:GetName(),x=c:GetX(),y=c:GetY(),population=c:GetPopulation(),hp=c:GetMaxHitPoints()-c:GetDamage(),max_hp=c:GetMaxHitPoints(),strength100=c:GetStrengthValue(),yield_rates100=y,food=c:GetFood(),growth=y.FOOD>0 and "growing" or (y.FOOD<0 and "starving" or "stagnant"),growth_turns=y.FOOD>0 and c:GetFoodTurnsLeft() or nil,specialists=c:GetTotalSpecialistCount(),production=c:GetProduction(),production_key=c:GetProductionNameKey(),production_process=c:IsProductionProcess(),production_turns=t>=0 and t<2147483647 and t or nil,queue_length=c:GetOrderQueueLength()}
