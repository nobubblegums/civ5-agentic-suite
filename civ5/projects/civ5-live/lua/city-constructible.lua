-- Adapted legality filter from linux_mcp production.lua; see THIRD_PARTY_NOTICES.md.
local p=assert(Players[P.player or Game.GetActivePlayer()],"player unavailable")
local c=assert(p:GetCityByID(P.city),"owned city unavailable")
local rows={}
local info=P.kind=="building" and GameInfo.Buildings or GameInfo.Projects
for v in info() do
 local legal
 if P.kind=="building" then legal=c:CanConstruct(v.ID,0) else legal=c:CanCreate(v.ID,0) end
 if legal then rows[#rows+1]={id=v.ID,v=v} end
end
local out=page(rows,function(v)return {type=v.Type,kind=P.kind}end)
out.scope="production; purchase eligibility is separate"
return out
