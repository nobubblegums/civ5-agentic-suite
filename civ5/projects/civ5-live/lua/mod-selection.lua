local mods={}
for _,m in ipairs(Modding.GetEnabledModsByActivationOrder()) do
 mods[#mods+1]={id=m.ModID, version=m.Version,
 name=Modding.GetModProperty(m.ModID,m.Version,"Name"),
 teaser=Modding.GetModProperty(m.ModID,m.Version,"Teaser")}
end
return {mods=mods}
