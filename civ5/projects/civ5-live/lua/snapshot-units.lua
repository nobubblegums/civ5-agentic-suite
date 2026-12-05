-- MIT adaptation; copyright/changes/provenance: THIRD_PARTY_NOTICES.md, helper-sources.json.
local id=P.player or Game.GetActivePlayer();local p=assert(Players[id],"player unavailable")
local a={};for u in p:Units() do a[#a+1]={id=u:GetID(),v=u} end
return page(a,function(u)
 local r=GameInfo.Units[u:GetUnitType()]
 return {type_id=u:GetUnitType(),type=r and r.Type or nil,owner=u:GetOwner(),x=u:GetX(),y=u:GetY(),moves_raw=u:MovesLeft(),max_moves_raw=u:MaxMoves(),move_denominator=GameDefines.MOVE_DENOMINATOR,hp=u:GetCurrHitPoints(),max_hp=u:GetMaxHitPoints(),xp100=u:GetExperienceTimes100(),level=u:GetLevel(),promotion_ready=u:IsPromotionReady(),embarked=u:IsEmbarked(),strength=u:GetBaseCombatStrength(),ranged_strength=u:GetBaseRangedCombatStrength()}
end)
