assert(not g_ShowCloudSaves,"local-save recipe only")
local file=assert(g_FileList[P.slot],"save slot disappeared")
assert(GetDisplayName(file)==P.name,"save listing changed; list again")
SetSelected(P.slot)
assert(not Controls.StartButton:IsDisabled(),"save incompatible or missing dependencies")
OnStartButton()
return {requested=true}
