assert(not g_ShowCloudSaves,"local-save recipe only")
local saves={}
for i,file in ipairs(g_FileList) do saves[#saves+1]={slot=i,name=GetDisplayName(file)} end
return {saves=saves, selected=g_iSelected, autosaves=g_ShowAutoSaves}
