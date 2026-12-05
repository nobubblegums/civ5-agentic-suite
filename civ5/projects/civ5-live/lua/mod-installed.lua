local mods={}
for _,m in ipairs(Modding.GetModBrowserInstalledListings()) do
 mods[#mods+1]={id=m.ModId, version=m.Version, name=m.Name or m.Title,
 teaser=m.Teaser, enabled=m.Enabled, state=m.State}
end
return {mods=mods}
