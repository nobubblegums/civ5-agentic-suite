-- MIT adaptation; copyright/changes/provenance: THIRD_PARTY_NOTICES.md, helper-sources.json.
local id=P.player or Game.GetActivePlayer();local p=assert(Players[id],"player unavailable")
local a={};for r in GameInfo.Resources() do if not r.Type:find("ARTIFACTS") then a[#a+1]={id=r.ID,v=r} end end
return page(a,function(r)return {type=r.Type,class=r.ResourceClassType,available=p:GetNumResourceAvailable(r.ID,true),total_including_imports=p:GetNumResourceTotal(r.ID,true),used=p:GetNumResourceUsed(r.ID),imported=p:GetResourceImport(r.ID),exported=p:GetResourceExport(r.ID)} end)
