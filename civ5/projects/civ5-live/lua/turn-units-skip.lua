local id=Game.GetActivePlayer()
local p=assert(Players[id],"active player unavailable")
assert(not Game.IsNetworkMultiPlayer(),"single-player only")
assert(p:IsAlive() and p:IsHuman() and p:IsTurnActive(),"active human turn required")
local units={}
for u in p:Units() do
 if not u:IsDead() and not u:IsDelayedDeath() and u:MovesLeft()>0 then
  local row=assert(GameInfo.Units[u:GetUnitType()],"unknown unit Type")
  table.insert(units,{id=u:GetID(),type=row.Type,moves=u:MovesLeft()})
 end
end
assert(#units>0,"no ready units")
p:EndTurnsForReadyUnits(false)
return {player=id,turn=Game.GetGameTurn(),units=units,mission="MISSION_SKIP",linked_only=false}
