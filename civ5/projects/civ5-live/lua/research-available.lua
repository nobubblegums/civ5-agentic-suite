-- Adapted legality filter from linux_mcp research.lua; see THIRD_PARTY_NOTICES.md.
local p=assert(Players[P.player or Game.GetActivePlayer()],"player unavailable")
local rows={}
for t in GameInfo.Technologies() do
 if p:CanResearch(t.ID) then rows[#rows+1]={id=t.ID,v=t} end
end
return page(rows,function(t)return {type=t.Type,current=p:GetCurrentResearch()==t.ID}end)
