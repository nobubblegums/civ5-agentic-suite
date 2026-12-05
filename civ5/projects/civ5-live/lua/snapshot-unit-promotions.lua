-- MIT adaptation; copyright/changes/provenance: THIRD_PARTY_NOTICES.md, helper-sources.json.
local id=P.player or Game.GetActivePlayer();local p=assert(Players[id],"player unavailable")
local u=assert(p:GetUnitByID(P.unit),"unit unavailable")
local a={};for r in GameInfo.UnitPromotions() do if u:IsHasPromotion(r.ID) then a[#a+1]={id=r.ID,v=r} end end
return page(a,function(r)return {type=r.Type} end)
