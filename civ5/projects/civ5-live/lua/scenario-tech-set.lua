local p=assert(Players[P.player],"player unavailable");assert(p:IsAlive(),"player not alive")
local r=assert(GameInfo.Technologies[P.tech],"unknown technology Type")
assert(not r.Repeat,"repeatable tech unsupported")
local t=Teams[p:GetTeam()];local old=t:IsHasTech(r.ID)
if old~=P.present then
 for v in GameInfo.Technology_PrereqTechs() do
  if P.present and v.TechType==r.Type then assert(t:IsHasTech(GameInfo.Technologies[v.PrereqTech].ID),"missing prerequisite") end
  if not P.present and v.PrereqTech==r.Type then assert(not t:IsHasTech(GameInfo.Technologies[v.TechType].ID),"known dependent tech") end
 end
 t:SetHasTech(r.ID,P.present,P.player,false,false,true)
end
return {before={present=old,team=p:GetTeam()},observe={player=P.player,tech=r.Type},expected={team=p:GetTeam(),present=P.present}}
