local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local u=assert(p:GetUnitByID(P.unit),"unit unavailable");assert(not u:IsDead() and not u:IsDelayedDeath(),"unit dying")
local r=assert(GameInfo.UnitPromotions[P.promotion],"unknown promotion Type")
assert((r.PromotionDuration or 0)==0 and (r.PlagueID or -1)==-1,"timed/plague promotions unsupported")
local old=u:IsHasPromotion(r.ID)
if P.present and not old then assert(u:CanAcquirePromotion(r.ID),"promotion not currently acquirable") end
u:SetHasPromotion(r.ID,P.present)
return {before={promotion=old},observe={player=P.player,unit=P.unit,promotion=r.Type},expected={promotion=P.present}}
