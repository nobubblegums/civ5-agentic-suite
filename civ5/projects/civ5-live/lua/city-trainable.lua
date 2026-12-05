-- Adapted legality filter from linux_mcp production.lua; see THIRD_PARTY_NOTICES.md.
local p=assert(Players[P.player or Game.GetActivePlayer()],"player unavailable")
local c=assert(p:GetCityByID(P.city),"owned city unavailable")
local rows={}
for v in GameInfo.Units() do
 if c:CanTrain(v.ID,0) then rows[#rows+1]={id=v.ID,v=v} end
end
local out=page(rows,function(v)return {type=v.Type}end)
out.scope="production; purchase eligibility is separate"
return out
