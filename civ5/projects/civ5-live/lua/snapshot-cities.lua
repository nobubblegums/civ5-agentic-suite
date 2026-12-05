-- MIT adaptation; copyright/changes/provenance: THIRD_PARTY_NOTICES.md, helper-sources.json.
local id=P.player or Game.GetActivePlayer();local p=assert(Players[id],"player unavailable")
local a={};for c in p:Cities() do a[#a+1]={id=c:GetID(),v=c} end
return page(a,function(c)
 local turns=c:GetProductionTurnsLeft()
 return {name=c:GetName(),owner=c:GetOwner(),x=c:GetX(),y=c:GetY(),population=c:GetPopulation(),capital=c:IsCapital(),puppet=c:IsPuppet(),occupied=c:IsOccupied(),damage=c:GetDamage(),max_hp=c:GetMaxHitPoints(),production_key=c:GetProductionNameKey(),production_process=c:IsProductionProcess(),production_turns=turns>=0 and turns<2147483647 and turns or nil,queue_length=c:GetOrderQueueLength()}
end)
