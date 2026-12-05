local id=P.player or Game.GetActivePlayer()
local p=assert(Players[id],"player unavailable")
local q={}
for t in GameInfo.Technologies() do
 local pos=p:GetQueuePosition(t.ID)
 if pos>0 then q[#q+1]={id=t.ID, type=t.Type, position=pos} end
end
table.sort(q,function(a,b) return a.position<b.position end)
return {player=id, turn=Game.GetGameTurn(), current=p:GetCurrentResearch(), length=p:GetLengthResearchQueue(), queue=q}
