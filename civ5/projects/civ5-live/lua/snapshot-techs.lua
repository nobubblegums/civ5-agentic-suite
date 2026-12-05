-- MIT adaptation; copyright/changes/provenance: THIRD_PARTY_NOTICES.md, helper-sources.json.
local id=P.player or Game.GetActivePlayer();local p=assert(Players[id],"player unavailable")
local t=Teams[p:GetTeam()];local a={}
for r in GameInfo.Technologies() do if t:IsHasTech(r.ID) then a[#a+1]={id=r.ID,v=r} end end
return page(a,function(r)return {type=r.Type,team=p:GetTeam()} end)
