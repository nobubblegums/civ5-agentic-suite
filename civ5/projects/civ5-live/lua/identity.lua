local mods={}
for _,m in pairs(Modding.GetActivatedMods()) do
 mods[#mods+1]={id=m.ID, version=m.Version,
 name=Modding.GetModProperty(m.ID,m.Version,"Name"),
 teaser=Modding.GetModProperty(m.ID,m.Version,"Teaser")}
end
return {engine=UI.GetVersionInfo(), mods=mods, dll_guid=Game.GetDllGuid and Game.GetDllGuid() or nil}
