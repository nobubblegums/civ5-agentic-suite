assert(P.disposable,"disposable fixture acknowledgement required")
local p=assert(Players[P.player],"player unavailable")
assert(p:IsAlive() and not p:IsMinorCiv() and not p:IsBarbarian(),"living major player required")
local r=assert(GameInfo.Resources[P.resource],"unknown resource Type")
assert(r.Type==P.resource and r.ID>=0 and not r.Type:find("ARTIFACTS"),"normal full resource Type required")
local total=p:GetNumResourceTotal(r.ID,true);local used=p:GetNumResourceUsed(r.ID)
assert(Game.GetGameTurn()==P.turn and total==P.expected_total and used==P.expected_used,"stale resource state")
local target=total+P.delta
assert(P.delta~=0 and math.abs(target)<=1000000,"invalid resource target")
p:ChangeNumResourceTotal(r.ID,P.delta,false,true)
return {before={total=total,used=used},observe={player=P.player,resource=r.Type},expected={player=P.player,turn=P.turn,resource=r.Type,resource_id=r.ID,total=target,used=used,available=target-used}}
