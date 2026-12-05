local p=assert(Players[P.player],"player unavailable")
assert(not Game.IsNetworkMultiPlayer(),"single-player instrumentation only")
assert(Game.GetGameTurn()==P.turn and p:GetGoldTimes100()==P.expected,"stale gold state")
assert(P.expected%100==0,"fractional balance cannot be restored with exposed SetGold")
assert(p:GetGold()+P.delta>=0,"negative gold target")
p:SetGold(p:GetGold()+P.delta)
return {requested=true}
