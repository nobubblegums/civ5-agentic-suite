local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local u=assert(p:GetUnitByID(P.unit),"unit unavailable");assert(not u:IsDead() and not u:IsDelayedDeath(),"unit dying")
local r=P.promotion and assert(GameInfo.UnitPromotions[P.promotion],"unknown promotion Type")
local o={player=P.player,unit=u:GetID(),owner=u:GetOwner(),unit_type=u:GetUnitType(),x=u:GetX(),y=u:GetY(),damage=u:GetDamage(),moves=u:MovesLeft(),max_moves=u:MaxMoves(),xp100=u:GetExperienceTimes100(),level=u:GetLevel(),ready=u:IsPromotionReady(),out_of_attacks=u:IsOutOfAttacks(),promotion=r and u:IsHasPromotion(r.ID) or false}
if P.promotions then
 o.type=assert(GameInfo.Units[o.unit_type],"unknown unit Type").Type
 assert(#o.type<=256,"unit Type too long")
 o.turn=Game.GetGameTurn();o.move_denominator=GameDefines.MOVE_DENOMINATOR
 local a,n={},0
 for v in GameInfo.UnitPromotions() do if u:IsHasPromotion(v.ID) then
  n=n+1;assert(n<=2048 and #v.Type<=256,"promotion response bound exceeded")
  a[v.Type]=true
 end end
 o.promotions=a
end
return o
