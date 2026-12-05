local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local u=assert(p:GetUnitByID(P.unit),"unit unavailable");assert(not u:IsDead() and not u:IsDelayedDeath(),"unit dying")
assert(u:IsCombatUnit() and u:MovesLeft()>0,"requires combat unit with movement; restore movement separately")
local old=u:IsOutOfAttacks();u:SetMadeAttack(false)
return {before={out_of_attacks=old},observe={player=P.player,unit=P.unit},expected={out_of_attacks=false}}
