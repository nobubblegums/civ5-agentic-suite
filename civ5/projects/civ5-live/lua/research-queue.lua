local id=P.player or Game.GetActivePlayer()
local p=assert(Players[id],"player unavailable")
assert(not Game.IsNetworkMultiPlayer(),"single-player instrumentation only")
assert(p:IsTurnActive(),"player turn inactive")
local row=assert(GameInfo.Technologies[P.tech],"unknown technology Type")
assert(p:CanResearch(row.ID),"technology not currently researchable")
if not P.append then p:ClearResearchQueue() end
local ok=p:PushResearch(row.ID,false)
return {requested=row.Type, id=row.ID, accepted=ok, player=id}
